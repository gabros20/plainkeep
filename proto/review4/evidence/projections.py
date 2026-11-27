"""R22 · Three projections, each named and defined once, over ONE heading grammar and ONE normalisation.

All three use owntext.Doc (PKF 0.7 §11: NFC, LF, CommonMark fences, ATX headings only) to find headings
and fences. They differ only in WHICH LINES they take:

OWN TEXT (citations)  own(body, frag)
    The lines after a heading up to the next heading of ANY level, normalised by §11 rule 5 (anchors
    removed, trailing blanks removed, empty-line runs collapsed, trimmed). Unchanged from 0.7.

REVIEW (`vp2`)  vp2(header, body)
    canonical(header minus REVIEW_KEYS, review_body(body)), SHA-256, 16 hex. review_body is the body
    (NFC, LF) with these lines removed, and nothing else:
      for each LEVEL-2 heading whose key is in APPEND_ONLY (evidence, log, reviews), within its SUBTREE
      (through the next heading of level <= 2):
        - an unfenced line that matches that section's LINE GRAMMAR (LINE_GRAMMAR below), exactly;
        - an unfenced empty line;
        - the level-2 heading line itself, but only if nothing else in the subtree is kept.
    Everything else beneath those headings (a nested `### Claim`, prose, a fenced block, an indented
    continuation, a line that almost matches the grammar) is KEPT and therefore reviewed.
    The exclusions are fixed by the version (never read from a type contract) as in vp1.

SEAL (`seal1`, media)  seal(body, sealed, asset_hash)
    For each name in `sealed`: the SUBTREE of the first level-2 heading with that key (heading line
    excluded, child headings and their text included, through the next heading of level <= 2), then
    normalised by the SAME §11 rule 5 as own text, then asset links replaced by [[sha256:<hash>]].
    Decision: seals take the subtree, not own text. A sealed `## Text` holds `### Page N` children
    (§18 PDF pages): own text would leave every page outside the seal, so an edit to Page 2 would keep
    it. They reuse own text's grammar and normalisation, so a block anchor Obsidian appends (identity)
    never breaks a seal, and the span is the one §11 subtree_span already defines.

EVIDENCE BINDING (`ev2`)  ev2(body, vault)
    One row per live citation (cite.live_citations over the merged Evidence lines):
        line id, SHA-256 of the evidence line as written (NFC, trailing blanks removed),
        target id, cited selector, MATCH STATUS, current selector at the resolved place
    MATCH STATUS = matched (ok or moved: the cited own text exists in the target) | text-changed |
    section-gone | target-deleted | target-missing. Current selector: the cited selector when matched;
    the selector of the current own text of the first matching fragment when text-changed; "-" otherwise.
    Rows sorted, joined by LF, SHA-256, 16 hex. The line digest is included because vp2 excludes
    grammar lines, and a grammar line carries free text ("what it shows") that is itself a claim.
"""
import hashlib
import re
import unicodedata

import cite
import codec
import owntext

REVIEW_KEYS = ("verified_rev", "verified_by", "verified_at", "checked", "updated")
APPEND_ONLY = ("evidence", "log", "reviews")

ATT = re.compile(r"^- (\d{4}-\d{2}-\d{2}) · ((?:human|agent|process):[^ ·]+) · (reviewed|checked|disputed) · "
                 r"(vp1|vp2):([0-9a-f]{16})(?: · (ev1|ev2):([0-9a-f]{16}))? \^([a-z0-9]{6})$")
LOG = re.compile(r"^- \d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)? · [^\n]+ \^[a-z0-9]{6}$")


def _evidence_line(ln):
    return cite.parse_line(ln) is not None and ln == ln.rstrip()


LINE_GRAMMAR = {
    "evidence": _evidence_line,
    "reviews": lambda ln: ATT.match(ln) is not None,
    "log": lambda ln: LOG.match(ln) is not None,
}


def h16(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


# ---- own text --------------------------------------------------------------------------------------
def own(body, frag=None):
    return owntext.own_text(body, frag)


# ---- review ----------------------------------------------------------------------------------------
def review_body(body, report=None):
    d = owntext.Doc(body)
    drop = set()
    for k, (i, lvl, txt) in enumerate(d.headings):
        key = owntext.heading_key(txt)
        if lvl != 2 or key not in APPEND_ONLY:
            continue
        a, b = d.subtree_span(k)
        gram = LINE_GRAMMAR[key]
        kept = 0
        for j in range(a + 1, b):
            ln = d.lines[j]
            if not d.fenced[j] and (ln.strip(" \t") == "" or gram(ln)):
                drop.add(j)
            else:
                kept += 1
                if report is not None:
                    report.append((txt, ln))
        if kept == 0:
            drop.add(i)
    return "\n".join(ln for n, ln in enumerate(d.lines) if n not in drop)


def vp2(header, body):
    h = {k: v for k, v in header.items() if k not in REVIEW_KEYS}
    return h16(codec.canonical(h, review_body(body)))


def unreviewed_content(body):
    """Lines under append-only headings that vp2 keeps (non-grammar content)."""
    rep = []
    review_body(body, rep)
    return rep


# ---- seal ------------------------------------------------------------------------------------------
ASSET_LINK = re.compile(r"(!?)\[\[([^\]|#]+\.[A-Za-z0-9]+)(\|[^\]]*)?\]\]")


def seal_text(body, name, asset_hash=None):
    d = owntext.Doc(body)
    for k, (i, lvl, txt) in enumerate(d.headings):
        if lvl == 2 and owntext.heading_key(txt) == owntext.heading_key(name):
            a, b = d.subtree_span(k)
            t = d.norm(a + 1, b)
            if asset_hash:
                def sub(m):
                    hsh = asset_hash.get(m.group(2))
                    return f"[[sha256:{hsh}]]" if hsh else m.group(0)
                t = ASSET_LINK.sub(sub, t)
            return t
    return "\0absent"


def seal(body, sealed, asset_hash=None):
    parts = [n + "\n" + seal_text(body, n, asset_hash) for n in sealed]
    return hashlib.sha256("\n\0\n".join(parts).encode("utf-8")).hexdigest()


# ---- evidence binding ------------------------------------------------------------------------------
def section_lines(body, name):
    """Every line of every level-2 `## name` subtree (unfenced, non-empty)."""
    d = owntext.Doc(body)
    out = []
    for k, (i, lvl, txt) in enumerate(d.headings):
        if lvl == 2 and owntext.heading_key(txt) == name.casefold():
            a, b = d.subtree_span(k)
            out += [d.lines[j] for j in range(a + 1, b) if d.lines[j].strip() and not d.fenced[j]]
    return out


def match_status(c, vault):
    code, flags = cite.classify(c, vault)
    rec = vault.by_id.get(c["target_id"])
    if code in ("ok", "moved"):
        return "matched", c["sel"], code, flags
    if code == "text-changed" and rec is not None:
        d = owntext.Doc(rec.body)
        if c["frag"].startswith("^"):
            t = d.block_text(c["frag"][1:])
        elif c["frag"]:
            hits = d.find(c["frag"])
            t = d.own_text(hits[0]) if hits else None
        else:
            t = d.own_text(None)
        return "text-changed", owntext.sel(t) if t is not None else "-", code, flags
    return code, "-", code, flags


def ev2_rows(body, vault):
    lines, _ = cite.merge(section_lines(body, "Evidence"))
    raw = {cite.LINE_ID.search(ln.rstrip()).group(1): ln for ln in lines if cite.LINE_ID.search(ln.rstrip())}
    rows = []
    for c in cite.live_citations(lines):
        st, cur, _, _ = match_status(c, vault)
        ld = h16(unicodedata.normalize("NFC", raw[c["id"]]).rstrip(" \t"))
        rows.append("\t".join([c["id"], ld, c["target_id"], c["sel"], st, cur]))
    return sorted(rows)


def ev2(body, vault):
    return h16("\n".join(ev2_rows(body, vault)))


# ---- attestations and status ------------------------------------------------------------------------
def attest(date, actor, verdict, header, body, vault=None, lid=None):
    s = f"- {date} · {actor} · {verdict} · vp2:{vp2(header, body)}"
    if vault is not None:
        s += f" · ev2:{ev2(body, vault)}"
    return s + f" ^{lid or cite.new_id()}"


def status(header, body, vault=None, vp1_fn=None):
    """Like 0.7 §12.2, over vp2. A legacy vp1 attestation still counts, but ONLY when vp2 keeps nothing
    under the append-only headings (then vp1 and vp2 see the same content); otherwise the record needs
    a new review (vp1 could not see that content)."""
    lines, _ = cite.merge(section_lines(body, "Reviews"))
    atts = [m.groups() for m in (ATT.match(ln) for ln in lines) if m]
    if not atts:
        return "unverified", []
    cur2 = vp2(header, body)
    cur1 = vp1_fn(header, body) if vp1_fn else None
    clean = not unreviewed_content(body)
    match = [a for a in atts if (a[3] == "vp2" and a[4] == cur2) or (a[3] == "vp1" and clean and a[4] == cur1)]
    if not match:
        return "reviewed-earlier-version", []
    human = [a for a in match if a[1].startswith("human:") and a[2] == "reviewed"]
    disputes = [a for a in match if a[2] == "disputed"]
    quals = []
    basis = max(human or match, key=lambda a: (a[0], a[7]))
    if basis[5] == "ev2" and vault is not None and basis[6] != ev2(body, vault):
        quals.append("evidence-changed-since-review")
    if disputes and (not human or max(x[0] for x in disputes) >= max(x[0] for x in human)):
        return "disputed", quals
    if human:
        return "human-reviewed", quals
    return "machine-checked", quals


def add_line(body, section, line):
    d = owntext.Doc(body.rstrip("\n"))
    raw = d.lines
    for k, (i, lvl, txt) in enumerate(d.headings):
        if lvl == 2 and owntext.heading_key(txt) == section.casefold():
            end = d.own_span(k)[1]
            while end > i + 1 and not raw[end - 1].strip():
                end -= 1
            raw = raw[:end] + [line] + raw[end:]
            return "\n".join(raw) + "\n"
    return "\n".join(raw) + f"\n\n## {section}\n{line}\n"
