"""R7 · Citations by id and selector; evidence lines with corrects/redacts; drift classification.

Evidence line (PKF 0.7 §15, proposed):
  - YYYY-MM-DD · [[slug#Heading]] · what it shows [· "exact quote"] · id:<target id> · sel:<16 hex> [· corrects:^<id>] ^<id>
  - YYYY-MM-DD · redacts:^<id> · reason ^<id>

Three ways to name the target: the wikilink (readable, rewritten on rename), the target's id (survives
what the wikilink does not), and the selector (own-text hash of the fragment, optional exact quote).

Merge (append-only section): union of lines keyed by ^id. A line whose ^id is named by any `redacts:`
line in the union is DROPPED from the merged section (the redaction line is its tombstone, so the
result is order-independent). A `corrects:` line leaves its target in the file; display shows the
newest correction in place of the target (a chain is followed to its end).
"""
import hashlib
import os
import re
import unicodedata

import owntext

DATE = r"\d{4}-\d{2}-\d{2}"
LINE_ID = re.compile(r" \^([a-z0-9]{6})$")
LINK = re.compile(r"^\[\[([^\]#|]+)(?:#([^\]|]+))?(?:\|([^\]]*))?\]\]$")
TARGET = re.compile(r"^id:([A-Za-z0-9_]+)$")
SEL = re.compile(r"^sel:([0-9a-f]{16})$")
REF = re.compile(r"^(corrects|redacts):\^([a-z0-9]{6})$")
QUOTE = re.compile(r'^"(.+)"$')

_B36 = "0123456789abcdefghijklmnopqrstuvwxyz"


def new_id(rng=None):
    n = int.from_bytes(rng.randbytes(8) if rng else os.urandom(8), "big")
    s = ""
    for _ in range(6):
        n, r = divmod(n, 36)
        s += _B36[r]
    return s


# ---- grammar ------------------------------------------------------------------------------------
def parse_line(line):
    """dict with kind 'cite' | 'redact', or None for a line that is not evidence."""
    if not line.startswith("- "):
        return None
    s = line[2:].rstrip()
    m = LINE_ID.search(s)
    if not m:
        return None
    lid, s = m.group(1), s[: m.start()]
    parts = s.split(" · ")
    if not re.fullmatch(DATE, parts[0]):
        return None
    if len(parts) >= 2 and REF.match(parts[1]) and REF.match(parts[1]).group(1) == "redacts":
        return {"kind": "redact", "date": parts[0], "target": REF.match(parts[1]).group(2),
                "reason": " · ".join(parts[2:]), "id": lid}
    if len(parts) < 5:
        return None
    lm = LINK.match(parts[1])
    if not lm:
        return None
    rest = parts[2:]
    ref = None
    if REF.match(rest[-1]):
        kind, tgt = REF.match(rest.pop()).groups()
        if kind != "corrects":
            return None
        ref = tgt
    if len(rest) < 3 or not SEL.match(rest[-1]) or not TARGET.match(rest[-2]):
        return None
    sel = SEL.match(rest.pop()).group(1)
    tid = TARGET.match(rest.pop()).group(1)
    quote = None
    if len(rest) > 1 and QUOTE.match(rest[-1]):
        quote = QUOTE.match(rest.pop()).group(1)
    text = " · ".join(rest)
    if not text:
        return None
    return {"kind": "cite", "date": parts[0], "slug": lm.group(1), "frag": lm.group(2) or "", "text": text,
            "quote": quote, "target_id": tid, "sel": sel, "corrects": ref, "id": lid}


def make_line(date, target, frag, text, quote=None, corrects=None, lid=None):
    """target: Record. Computes the selector from the target's current own text; refuses a quote that is
    not in the cited text."""
    own = owntext.own_text(target.body, frag)
    if own is None:
        raise ValueError(f"no such fragment {frag!r} in {target.slug}")
    if quote and squash(quote) not in squash(own):
        raise ValueError("quote not in the cited text")
    s = f"- {date} · [[{target.slug}" + (f"#{frag}" if frag else "") + f"]] · {text}"
    if quote:
        s += f' · "{quote}"'
    s += f" · id:{target.id} · sel:{owntext.sel(own)}"
    if corrects:
        s += f" · corrects:^{corrects}"
    return s + f" ^{lid or new_id()}"


def make_redaction(date, target_line_id, reason, lid=None):
    return f"- {date} · redacts:^{target_line_id} · {reason} ^{lid or new_id()}"


# ---- merge --------------------------------------------------------------------------------------
def order_key(line):
    m = re.match(r"^- (" + DATE + ")", line)
    mi = LINE_ID.search(line.rstrip())
    return (m.group(1) if m else "", mi.group(1) if mi else "", line)


def merge(*versions):
    """Union by ^id, redaction tombstones applied. Returns (lines, conflicts). Same id + different text
    = conflict: both kept, reported. Lines without an id are keyed by their text."""
    byid, conflicts = {}, []
    for v in versions:
        for ln in v:
            ln = ln.rstrip()
            if not ln.strip():
                continue
            mi = LINE_ID.search(ln)
            ident = ("id", mi.group(1)) if mi else ("text", ln)
            if ident in byid and byid[ident] != ln:
                conflicts.append((ident, byid[ident], ln))
                byid[(ident, ln)] = ln
            else:
                byid[ident] = ln
    redacted = set()
    for ln in byid.values():
        p = parse_line(ln)
        if p and p["kind"] == "redact":
            redacted.add(p["target"])
    kept = []
    for ln in byid.values():
        p = parse_line(ln)
        mi = LINE_ID.search(ln)
        if mi and mi.group(1) in redacted and not (p and p["kind"] == "redact"):
            continue  # a redaction can not redact a redaction (that would resurrect dropped bytes)
        kept.append(ln)
    return sorted(kept, key=order_key), conflicts


def view(lines):
    """Display rules. Returns [(line_id, state, parsed)] where state is 'shown', 'superseded-by:<id>',
    'redaction' (shown as '[redacted <date>: reason]'), or 'correction-conflict' (several corrections of
    one line; all shown)."""
    parsed = {}
    for ln in lines:
        p = parse_line(ln)
        if p:
            parsed[p["id"]] = p
    corrected_by = {}
    for lid, p in parsed.items():
        if p["kind"] == "cite" and p["corrects"] and p["corrects"] in parsed:
            corrected_by.setdefault(p["corrects"], []).append(lid)
    out = []
    for lid, p in sorted(parsed.items(), key=lambda kv: (kv[1]["date"], kv[0])):
        if p["kind"] == "redact":
            out.append((lid, "redaction", p))
            continue
        succ = corrected_by.get(lid, [])
        if len(succ) == 1:
            out.append((lid, "superseded-by:" + succ[0], p))
        elif len(succ) > 1:
            out.append((lid, "correction-conflict", p))  # several concurrent corrections: all shown
        else:
            out.append((lid, "shown", p))
    return out


def live_citations(lines):
    """The citations a checker evaluates: shown lines and lines in a correction conflict."""
    return [p for lid, st, p in view(lines) if p["kind"] == "cite" and (st == "shown" or st == "correction-conflict")]


# ---- the vault the checker reads ----------------------------------------------------------------
class Record:
    def __init__(self, rid, slug, header, body):
        self.id, self.slug, self.header, self.body = rid, slug, dict(header), body


class Vault:
    def __init__(self):
        self.by_id = {}
        self.tombstones = {}

    def put(self, rec):
        self.by_id[rec.id] = rec

    def delete(self, rid):
        self.tombstones[rid] = self.by_id.pop(rid).slug

    def by_slug(self, slug):
        k = slug.casefold()
        return [r for r in self.by_id.values() if r.slug.casefold() == k
                or k in [a.casefold() for a in r.header.get("aliases", [])]]


def squash(s):
    return " ".join(unicodedata.normalize("NFC", s).split())


def sections_of(body):
    d = owntext.Doc(body)
    out = [("", d.own_text(None))]
    for k, (_, _, t) in enumerate(d.headings):
        path = "#".join(d.headings[a][2] for a in d.ancestors(k))
        out.append(((path + "#" if path else "") + t, d.own_text(k)))
    for a, sp in d.anchors().items():
        if sp is not None:
            out.append(("^" + a, d.norm(sp[0], sp[1] + 1)))
    return out


DRIFT = {"text-changed", "section-gone", "target-deleted", "target-missing"}


def classify(c, vault):
    """c: parsed citation. Returns (code, flags). Drift codes are in DRIFT; the others need no review."""
    flags = []
    rec = vault.by_id.get(c["target_id"])
    if rec is None:
        others = vault.by_slug(c["slug"])
        if others:
            flags.append("link-reused:" + ",".join(r.id for r in others))
        return ("target-deleted" if c["target_id"] in vault.tombstones else "target-missing"), flags
    if rec.slug.casefold() != c["slug"].casefold():
        flags.append("relink:" + rec.slug)  # the wikilink is stale; the id still reaches the target
    d = owntext.Doc(rec.body)
    if c["frag"].startswith("^"):
        cands = [d.block_text(c["frag"][1:])]
        cands = [t for t in cands if t is not None]
    elif c["frag"]:
        cands = [d.own_text(k) for k in d.find(c["frag"])]
    else:
        cands = [d.own_text(None)]
    if any(owntext.sel(t) == c["sel"] for t in cands):
        if len(cands) > 1:
            flags.append("duplicate-heading-resolved-by-selector")
        return "ok", flags
    allsecs = sections_of(rec.body)
    moved = [name for name, t in allsecs if owntext.sel(t) == c["sel"]]
    blk = c["frag"].startswith("^")
    moved.sort(key=lambda name: name.startswith("^") != blk)  # re-anchor to the same kind of fragment first
    if moved:
        flags.append("re-anchor:" + moved[0])
        if len(moved) > 1:
            flags.append("selector-ambiguous")
        return "moved", flags
    q = c.get("quote")
    if not q:
        flags.append("no-quote")
    elif any(squash(q) in squash(t) for t in cands):
        flags.append("quote-present")
    else:
        where = [name for name, t in allsecs if squash(q) in squash(t)]
        flags.append(("quote-moved:" + where[0]) if where else "quote-gone")
    return ("text-changed" if cands else "section-gone"), flags


def check_note(lines, vault):
    """Evaluate every live citation of an Evidence section. Returns [(line_id, code, flags)]."""
    return [(c["id"],) + classify(c, vault) for c in live_citations(lines)]
