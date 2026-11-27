"""R7 · Verification projection v1 and review attestations.

VERIFICATION PROJECTION v1 (proposed PKF 0.7 §12, exact):
  vp1(record) = first 16 hex of SHA-256( canonical_form(header', body') )      (PKF §7 canonical form)
  header' = header without the keys VP1_KEYS
  body'   = body (CR LF and lone CR as LF) without every level-2 section whose heading text is one of
            VP1_SECTIONS (compared as in own-text heading matching: NFC, spaces collapsed, case-folded),
            each removed from its heading line up to the next heading of level 1 or 2; headings are
            found by the own-text grammar (owntext.py), so a '## Reviews' line inside a fence is text.
  The exclusions are FIXED by the version, never read from a type contract: a contract edit can not
  change a digest or hide a content edit (tested). A type with other append-only sections gets no
  exclusion for them in v1: appending there makes the review stale (the safe direction).

ATTESTATION (a line in '## Reviews', append-only, merged like evidence):
  - YYYY-MM-DD · <actor> · reviewed|checked|disputed · vp1:<16 hex> [· ev1:<16 hex>] ^<id>
  ev1 (amendment, see RESULTS.txt) = digest of the evidence the reviewer saw: for every live citation,
  '<line id>=<sel of the target's CURRENT own text, by id>' sorted, joined by LF. It does not affect
  'reviewed'; it adds 'evidence changed since review' when the cited sources drift or lines are added.
"""
import hashlib
import re

import cite
import codec
import owntext

VP1_SECTIONS = ("evidence", "log", "reviews")
VP1_KEYS = ("verified_rev", "verified_by", "verified_at", "checked", "updated")
ATT = re.compile(r"^- (\d{4}-\d{2}-\d{2}) · ((?:human|agent|process):[^ ]+) · (reviewed|checked|disputed) · "
                 r"vp1:([0-9a-f]{16})(?: · ev1:([0-9a-f]{16}))? \^([a-z0-9]{6})$")


def _lines(body):
    return body.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def projected_body(body):
    d = owntext.Doc(body)
    raw = _lines(body)
    drop = set()
    for k, (i, lvl, txt) in enumerate(d.headings):
        if lvl == 2 and owntext.heading_key(txt) in VP1_SECTIONS:
            end = len(raw)
            for j, l2, _ in d.headings[k + 1:]:
                if l2 <= 2:
                    end = j
                    break
            drop.update(range(i, end))
    return "\n".join(ln for n, ln in enumerate(raw) if n not in drop)


def vp1(header, body):
    h = {k: v for k, v in header.items() if k not in VP1_KEYS}
    return hashlib.sha256(codec.canonical(h, projected_body(body)).encode("utf-8")).hexdigest()[:16]


def section_lines(body, name):
    d = owntext.Doc(body)
    raw = _lines(body)
    for k, (i, lvl, txt) in enumerate(d.headings):
        if owntext.heading_key(txt) == name.casefold():
            end = d.headings[k + 1][0] if k + 1 < len(d.headings) else len(raw)
            return [ln for ln in raw[i + 1:end] if ln.strip()]
    return []


def ev1(body, vault):
    rows = []
    for c in cite.live_citations(section_lines(body, "Evidence")):
        rec = vault.by_id.get(c["target_id"]) if vault else None
        cur = "missing"
        if rec is not None:
            t = owntext.own_text(rec.body, c["frag"])
            cur = owntext.sel(t) if t is not None else "missing"
        rows.append(f"{c['id']}={cur}")
    return hashlib.sha256("\n".join(sorted(rows)).encode()).hexdigest()[:16]


def attest(date, actor, verdict, header, body, vault=None, lid=None):
    s = f"- {date} · {actor} · {verdict} · vp1:{vp1(header, body)}"
    if vault is not None:
        s += f" · ev1:{ev1(body, vault)}"
    return s + f" ^{lid or cite.new_id()}"


def add_line(body, section, line):
    """Append a line to a section (creating it at the end)."""
    raw = _lines(body.rstrip("\n"))
    d = owntext.Doc(body.rstrip("\n"))
    for k, (i, lvl, txt) in enumerate(d.headings):
        if owntext.heading_key(txt) == section.casefold():
            end = d.headings[k + 1][0] if k + 1 < len(d.headings) else len(raw)
            while end > i + 1 and not raw[end - 1].strip():
                end -= 1
            raw.insert(end, line)
            return "\n".join(raw) + "\n"
    return "\n".join(raw) + f"\n\n## {section}\n{line}\n"


def status(header, body, vault=None):
    """('unverified' | 'machine-checked' | 'human-reviewed' | 'disputed' | 'reviewed-earlier-version', qualifiers)"""
    lines, _ = cite.merge(section_lines(body, "Reviews"))
    atts = [m.groups() for m in (ATT.match(ln) for ln in lines) if m]
    if not atts:
        return "unverified", []
    cur = vp1(header, body)
    match = [a for a in atts if a[3] == cur]
    if not match:
        return "reviewed-earlier-version", []
    human = [a for a in match if a[1].startswith("human:") and a[2] == "reviewed"]
    disputes = [a for a in match if a[2] == "disputed"]
    quals = []
    basis = max(human or match, key=lambda a: (a[0], a[5]))
    if basis[4] and vault is not None and basis[4] != ev1(body, vault):
        quals.append("evidence-changed-since-review")
    if disputes and (not human or max(d[0] for d in disputes) >= max(h[0] for h in human)):
        return "disputed", quals
    if human:
        return "human-reviewed", quals
    return "machine-checked", quals
