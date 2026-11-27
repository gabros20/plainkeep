"""R7 · Section own text — the normative definition, implementation A (a line scanner).

This is the ONE definition PKF uses for a citation selector. Implementation B (owntext_b.py) is written
separately as a block parser over character offsets; test_owntext.py runs both on vectors and on random
documents and requires zero disagreements.

THE RULE (proposed PKF 0.7 text, §15 "Section own text"):

 1. Line endings. CRLF and lone CR become LF. Then the body is put in Unicode NFC.
 2. Fenced code. A fence opens on a line of up to 3 spaces, then 3+ backticks or 3+ tildes; a backtick
    fence whose info string contains a backtick is not a fence (CommonMark 0.31.2 §4.5). It closes on a
    line of up to 3 spaces, then 3+ of the same character, at least as many as opened, then only spaces
    or tabs. An unclosed fence runs to the end of the body. Every line from opener to closer is "fenced".
 3. Headings. An unfenced line is a heading when it is a CommonMark ATX heading: up to 3 spaces, 1-6 '#',
    then a space, a tab or the end of the line. Its text is the rest, trimmed of spaces and tabs, with an
    optional closing run of '#' (preceded by a space or tab, or making up the whole text) removed.
    NOT headings (stated, tested): setext headings (text over === or ---), anything in a block quote or
    list marker line ('> # x', '- # x'), 4+ spaces or a tab before '#', '#tag' with no space.
    Setext and HTML-block masking are left out on purpose: they need paragraph and container state that
    two independent implementations then disagree on. Writers of the knowledge profile write ATX headings.
 4. A heading's OWN TEXT is the lines after its heading line up to the next heading of ANY level (its
    child sections are not part of it). The ROOT own text is the lines before the first heading.
 5. Normalising those lines:
    a. remove trailing spaces and tabs from every line (so a CommonMark two-space hard break is NOT
       kept; a backslash hard break is text and is kept — see RESULTS.txt for why);
    b. outside fences: remove a trailing block anchor ' ^id' (id = [A-Za-z0-9-]+) from a line, and drop
       a line that is only '^id' — anchors are identity, not text (Obsidian appends them when someone
       links a paragraph, which must not drift every citation of the section);
    c. outside fences: a run of empty lines becomes one empty line;
    d. remove leading and trailing empty lines; join with LF; no final LF.
 6. The selector hash is the first 16 hex digits of SHA-256 over the UTF-8 of the normalised text.

Block own text ('#^id'): the anchor's block is the run of lines ending at the anchored line (or, for a
line that is only '^id', the run ending on the line above it, or above one empty line), where a run
never crosses an unfenced empty line or a heading line. It is normalised by rule 5.
"""
import hashlib
import re
import unicodedata

ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t](.*))?$")
FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
FENCE_CLOSE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
ANCHOR_TAIL = re.compile(r"[ \t]+\^([A-Za-z0-9-]+)$")
ANCHOR_ONLY = re.compile(r"^[ \t]*\^([A-Za-z0-9-]+)$")
CLOSING = re.compile(r"(?:^|[ \t]+)#+$")


def prepare(body):
    return unicodedata.normalize("NFC", body.replace("\r\n", "\n").replace("\r", "\n"))


def heading_text(rest):
    s = (rest or "").strip(" \t")
    m = CLOSING.search(s)
    if m:
        s = s[: m.start()].rstrip(" \t")
    return s


def heading_key(text):
    """'#' is the heading-path separator in a fragment, so a '#' inside heading text matches as a space."""
    return re.sub(r"[ \t]+", " ", unicodedata.normalize("NFC", text).replace("#", " ").strip(" \t")).casefold()


class Doc:
    """lines, fenced[i], headings = [(line, level, text)]."""

    def __init__(self, body):
        self.lines = prepare(body).split("\n")
        self.fenced = []
        self.headings = []
        fence = None
        for i, ln in enumerate(self.lines):
            if fence is not None:
                self.fenced.append(True)
                m = FENCE_CLOSE.match(ln)
                if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                    fence = None
                continue
            m = FENCE_OPEN.match(ln)
            if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
                fence = m.group(1)
                self.fenced.append(True)
                continue
            self.fenced.append(False)
            h = ATX.match(ln)
            if h:
                self.headings.append((i, len(h.group(1)), heading_text(h.group(2))))
        self.is_heading = {i for i, _, _ in self.headings}

    # ---- spans -----------------------------------------------------------------------------------
    def own_span(self, k):
        """k = index into headings, or None for the root."""
        if k is None:
            return 0, (self.headings[0][0] if self.headings else len(self.lines))
        start = self.headings[k][0] + 1
        end = self.headings[k + 1][0] if k + 1 < len(self.headings) else len(self.lines)
        return start, end

    def subtree_span(self, k):
        """Heading line through the end of its descendants (next heading of level <= own)."""
        i, lvl, _ = self.headings[k]
        for j, l2, _ in self.headings[k + 1:]:
            if l2 <= lvl:
                return i, j
        return i, len(self.lines)

    def norm(self, a, b):
        out = []
        for i in range(a, b):
            s = self.lines[i].rstrip(" \t")
            f = self.fenced[i]
            if not f:
                if ANCHOR_ONLY.match(s):
                    continue
                s = ANCHOR_TAIL.sub("", s).rstrip(" \t")
            out.append((s, f))
        res = []
        for s, f in out:
            if s == "" and not f and res and res[-1][0] == "" and not res[-1][1]:
                continue
            res.append((s, f))
        txt = [s for s, _ in res]
        while txt and txt[0] == "":
            txt.pop(0)
        while txt and txt[-1] == "":
            txt.pop()
        return "\n".join(txt)

    def own_text(self, k):
        return self.norm(*self.own_span(k))

    # ---- lookup ----------------------------------------------------------------------------------
    def find(self, fragment):
        """Heading indices matching a fragment. 'A#B' is a heading path: B under an ancestor A
        (Obsidian's form). Comparison: NFC, '#' as a space, runs of space/tab as one space, trimmed, case-folded."""
        parts = [heading_key(p) for p in fragment.split("#")]
        hits = []
        for k, (_, lvl, txt) in enumerate(self.headings):
            if heading_key(txt) != parts[-1]:
                continue
            anc, need, cur = self.ancestors(k), parts[:-1], 0
            for a in anc:  # ancestors outermost first; need is a subsequence
                if cur < len(need) and heading_key(self.headings[a][2]) == need[cur]:
                    cur += 1
            if cur == len(need):
                hits.append(k)
        return hits

    def ancestors(self, k):
        out, lvl = [], self.headings[k][1]
        for j in range(k - 1, -1, -1):
            if self.headings[j][1] < lvl:
                out.append(j)
                lvl = self.headings[j][1]
        return out[::-1]

    def anchors(self):
        """{id: (first_line, last_line)} of each block anchor; first occurrence wins."""
        out = {}
        for i, ln in enumerate(self.lines):
            if self.fenced[i] or i in self.is_heading:
                continue
            s = ln.rstrip(" \t")
            m = ANCHOR_ONLY.match(s)
            if m:
                end = i - 1
                if end >= 0 and self.breaker(end) and self.lines[end].strip(" \t") == "" and not self.fenced[end]:
                    end -= 1
                if end < 0 or self.breaker(end):
                    out.setdefault(m.group(1), None)
                    continue
                out.setdefault(m.group(1), (self.run_start(end), end))
                continue
            m = ANCHOR_TAIL.search(s)
            if m:
                out.setdefault(m.group(1), (self.run_start(i), i))
        return out

    def breaker(self, i):
        return i in self.is_heading or (not self.fenced[i] and self.lines[i].strip(" \t") == "")

    def run_start(self, end):
        a = end
        while a > 0 and not self.breaker(a - 1):
            a -= 1
        return a

    def block_text(self, block_id):
        span = self.anchors().get(block_id)
        if span is None:
            return None
        return self.norm(span[0], span[1] + 1)


def sel(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def summary(body):
    """Everything an implementation must agree on: root text, every heading's (level, text, own text),
    every anchor's block text. Used to compare implementations."""
    d = Doc(body)
    return {
        "root": d.own_text(None),
        "headings": [(lvl, txt, d.own_text(k)) for k, (_, lvl, txt) in enumerate(d.headings)],
        "anchors": {a: (None if sp is None else d.norm(sp[0], sp[1] + 1)) for a, sp in sorted(d.anchors().items())},
    }


def own_text(body, fragment=None):
    """Own text of the first heading matching fragment ('' or None = root; '^id' = block)."""
    d = Doc(body)
    if not fragment:
        return d.own_text(None)
    if fragment.startswith("^"):
        return d.block_text(fragment[1:])
    hits = d.find(fragment)
    return d.own_text(hits[0]) if hits else None
