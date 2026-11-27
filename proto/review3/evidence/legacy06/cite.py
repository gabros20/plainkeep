"""D9: pinned citations, drift, verified_rev, append-only line identities."""
import hashlib
import os
import re
import unicodedata

from fences import fenced_lines

HEAD = re.compile(r"^(#{1,6}) +(.*?)(?: +#+)? *$")


def norm_heading(h):
    return re.sub(r"\s+", " ", h.strip()).casefold()


def normalise(text):
    """Pin normalisation: NFC; CRLF/CR -> LF; trailing spaces/tabs removed from every line; leading and trailing
    blank lines removed; interior blank runs and indentation are KEPT; no final newline."""
    t = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip(" \t") for ln in t.split("\n")]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def pin_of(text):
    return hashlib.sha256(normalise(text).encode("utf-8")).hexdigest()[:16]


def sections(body):
    """List of (level, heading, start_line_idx, end_line_idx) over non-fenced headings; end = next heading of level <= own."""
    body = body.replace("\r\n", "\n")
    lines = body.split("\n")
    heads = []
    for i, (ln, fenced) in enumerate(fenced_lines(body)):
        if not fenced:
            m = HEAD.match(ln)
            if m:
                heads.append((len(m.group(1)), m.group(2), i))
    out = []
    for k, (lvl, h, i) in enumerate(heads):
        end = len(lines)
        for lvl2, _, j in heads[k + 1:]:
            if lvl2 <= lvl:
                end = j
                break
        out.append((lvl, h, i, end))
    return lines, out


def section_text(body, heading):
    """Text below the heading (heading line excluded) up to the next heading of the same or higher level.
    Returns (text, n_matches). Fence-aware: '#' lines inside fences are not headings."""
    lines, secs = sections(body)
    want = norm_heading(heading)
    hits = [s for s in secs if norm_heading(s[1]) == want]
    if not hits:
        return None, 0
    _, _, i, end = hits[0]
    return "\n".join(lines[i + 1:end]), len(hits)


def block_text(body, block_id):
    """The paragraph (contiguous non-blank lines) whose last line ends with ' ^id'."""
    lines = body.replace("\r\n", "\n").split("\n")
    fl = [f for _, f in fenced_lines("\n".join(lines))]
    for i, ln in enumerate(lines):
        if not fl[i] and re.search(r"\s\^" + re.escape(block_id) + r"\s*$", ln):
            a = i
            while a > 0 and lines[a - 1].strip():
                a -= 1
            return "\n".join(lines[a:i + 1])
    return None


def cited_text(body, frag):
    if frag.startswith("^"):
        return block_text(body, frag[1:]), 1
    return section_text(body, frag)


# ---- evidence grammar -----------------------------------------------------------------------------
ID_RE = re.compile(r" \^([a-z0-9]{6})$")
LINK_RE = re.compile(r"^\[\[([^\]#|]+)(?:#([^\]|]+))?(?:\|[^\]]*)?\]\]$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_evidence(line):
    """`- YYYY-MM-DD · [[slug#Heading]] · text [· "quote"] [· pin:<16hex>] [ ^id]`. Returns dict or None."""
    if not line.startswith("- "):
        return None
    s = line[2:].rstrip()
    eid = None
    m = ID_RE.search(s)
    if m:
        eid, s = m.group(1), s[: m.start()]
    parts = s.split(" · ")
    if len(parts) < 3 or not DATE_RE.match(parts[0]):
        return None
    lm = LINK_RE.match(parts[1])
    if not lm:
        return None
    pin = quote = None
    rest = parts[2:]
    if len(rest) > 1 and re.fullmatch(r"pin:[0-9a-f]{16}", rest[-1]):
        pin = rest.pop()[4:]
    if len(rest) > 1 and re.fullmatch(r'"[^"]+"', rest[-1]):
        quote = rest.pop()[1:-1]
    text = " · ".join(rest)
    if not text:
        return None
    return {"date": parts[0], "slug": lm.group(1), "frag": lm.group(2), "text": text, "quote": quote, "pin": pin, "id": eid}


def make_evidence(date, slug, frag, text, body_of_target, quote=None, eid=None):
    t, n = cited_text(body_of_target, frag) if frag else (body_of_target, 1)
    if t is None:
        raise ValueError("cited section does not exist")
    if quote and normalise(quote) not in normalise(t):
        raise ValueError("quote not in section")
    s = f"- {date} · [[{slug}" + (f"#{frag}" if frag else "") + f"]] · {text}"
    if quote:
        s += f' · "{quote}"'
    s += f" · pin:{pin_of(t)}"
    return s + (f" ^{eid or new_id()}")


def check_evidence(note_body, lookup):
    """lookup(slug) -> body or None. Returns findings [(code, line)]."""
    out = []
    lines, secs = sections(note_body)
    ev = [s for s in secs if norm_heading(s[1]) == "evidence"]
    if not ev:
        return out
    _, _, i, end = ev[0]
    for ln in lines[i + 1:end]:
        if not ln.strip():
            continue
        e = parse_evidence(ln)
        if e is None:
            out.append(("bad-evidence-line", ln))
            continue
        body = lookup(e["slug"])
        if body is None:
            out.append(("broken-link", ln))
            continue
        if e["frag"] is None:
            out.append(("no-heading", ln))
            continue
        t, n = cited_text(body, e["frag"])
        if t is None:
            out.append(("broken-heading", ln))
            continue
        if n > 1:
            out.append(("ambiguous-heading", ln))
        if e["pin"] is None:
            out.append(("unpinned", ln))
        elif e["pin"] != pin_of(t):
            hint = "quote-still-present" if e["quote"] and normalise(e["quote"]) in normalise(t) else "quote-gone" if e["quote"] else "no-quote"
            out.append(("citation-drift:" + hint, ln))
        elif e["quote"] and normalise(e["quote"]) not in normalise(t):
            out.append(("quote-missing", ln))
    return out


# ---- verified_rev ---------------------------------------------------------------------------------
def revision(body, append_only=()):
    """Content revision a human verified: hash of the normalised body with append-only sections removed
    (so appending evidence/log lines does not unverify a note)."""
    lines, secs = sections(body)
    drop = set()
    for lvl, h, i, end in secs:
        if norm_heading(h) in {norm_heading(a) for a in append_only}:
            drop.update(range(i, end))
    kept = [ln for k, ln in enumerate(lines) if k not in drop]
    return hashlib.sha256(normalise("\n".join(kept)).encode()).hexdigest()[:16]


def verification_status(fm, current_rev):
    if not fm.get("verified_by"):
        return "unverified"
    if not any(v.startswith("human:") for v in fm["verified_by"]):
        return "machine-checked"
    vr = fm.get("verified_rev")
    if vr is None:
        return "human-reviewed-unbound"  # legacy: no revision recorded
    return "human-reviewed" if vr == current_rev else "verified-earlier-revision"


# ---- append-only identities and merge ---------------------------------------------------------------
_B36 = "0123456789abcdefghijklmnopqrstuvwxyz"


def new_id():
    n = int.from_bytes(os.urandom(8), "big")
    s = ""
    for _ in range(6):
        n, r = divmod(n, 36)
        s += _B36[r]
    return s


LEAD = re.compile(r"^- (?:(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?|(\d{2}:\d{2}))\b")


def order_key(line):
    m = LEAD.match(line)
    lead = ""
    if m:
        lead = (m.group(1) or "") + "T" + (m.group(2) or m.group(3) or "00:00")
    mi = ID_RE.search(line.rstrip())
    return (lead, mi.group(1) if mi else "", line)


def line_identity(line):
    mi = ID_RE.search(line.rstrip())
    return ("id", mi.group(1)) if mi else ("text", line.rstrip())


def naive_set_merge(*versions):
    return sorted({ln for v in versions for ln in v if ln.strip()}, key=order_key)


def merge_lines(*versions):
    """Union by identity. Same id + different text = conflict, both kept and reported."""
    byid, conflicts = {}, []
    for v in versions:
        for ln in v:
            if not ln.strip():
                continue
            ident = line_identity(ln.rstrip())
            if ident in byid and byid[ident] != ln.rstrip():
                conflicts.append((ident, byid[ident], ln.rstrip()))
                byid[(ident, ln.rstrip())] = ln.rstrip()
            else:
                byid[ident] = ln.rstrip()
    return sorted(byid.values(), key=order_key), conflicts


def place_section(winning_body, name, lines, level=2):
    """Replace the section's lines in the winning body, or append the section at the end if absent."""
    blines, secs = sections(winning_body)
    want = norm_heading(name)
    hit = [s for s in secs if norm_heading(s[1]) == want]
    block = list(lines)
    if hit:
        _, _, i, end = hit[0]
        tail = blines[end:]
        new = blines[: i + 1] + block + ([""] if tail else [])
        return "\n".join(new + tail).rstrip("\n") + "\n"
    return winning_body.rstrip("\n") + "\n\n" + "#" * level + " " + name + "\n" + "\n".join(block) + "\n"
