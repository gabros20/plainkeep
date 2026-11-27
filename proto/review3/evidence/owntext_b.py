"""R7 · Section own text, implementation B: a block parser over character offsets.

Written separately from owntext.py (no shared helpers, no regular expressions): the document is split
into line records with offsets, grouped into blocks (fence, heading, line), the blocks into a section
tree, and the own text is rebuilt from blocks. The definition it implements is in owntext.py's docstring.
"""
import hashlib
import unicodedata

SPACE_TAB = (" ", "\t")
ID_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-")


def _newlines(s):
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c == "\r":
            out.append("\n")
            i += 2 if i + 1 < n and s[i + 1] == "\n" else 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _lines(text):
    """[(start, end)] offsets of each line (end exclusive, newline not included)."""
    spans, start = [], 0
    while True:
        j = text.find("\n", start)
        if j < 0:
            spans.append((start, len(text)))
            return spans
        spans.append((start, j))
        start = j + 1


def _indent(s):
    n = 0
    while n < len(s) and s[n] == " ":
        n += 1
    return n


def _rtrim(s):
    e = len(s)
    while e > 0 and s[e - 1] in SPACE_TAB:
        e -= 1
    return s[:e]


def _trim(s):
    b = 0
    while b < len(s) and s[b] in SPACE_TAB:
        b += 1
    return _rtrim(s[b:])


def _blank(s):
    return all(c in SPACE_TAB for c in s)


def _atx(s):
    ind = _indent(s)
    if ind > 3:
        return None
    k = ind
    while k < len(s) and s[k] == "#":
        k += 1
    level = k - ind
    if level < 1 or level > 6:
        return None
    if k < len(s) and s[k] not in SPACE_TAB:
        return None
    t = _trim(s[k:])
    e = len(t)
    while e > 0 and t[e - 1] == "#":
        e -= 1
    if e == 0:
        t = ""
    elif e < len(t) and t[e - 1] in SPACE_TAB:
        t = _rtrim(t[:e])
    return level, t


def _run(s, at):
    c = s[at] if at < len(s) else ""
    k = at
    while k < len(s) and s[k] == c:
        k += 1
    return c, k - at, k


def _fence_open(s):
    ind = _indent(s)
    if ind > 3:
        return None
    c, n, k = _run(s, ind)
    if c not in ("`", "~") or n < 3:
        return None
    if c == "`" and "`" in s[k:]:
        return None
    return c, n


def _fence_close(s, c, n):
    ind = _indent(s)
    if ind > 3:
        return False
    c2, n2, k = _run(s, ind)
    return c2 == c and n2 >= n and _blank(s[k:])


def _anchor(s):
    """('tail'|'only', id, text_without_anchor) or None. s is right-trimmed."""
    e = len(s)
    b = e
    while b > 0 and s[b - 1] in ID_CHARS:
        b -= 1
    if b == e or b == 0 or s[b - 1] != "^":
        return None
    pre = s[: b - 1]
    if _blank(pre):
        return "only", s[b:e], ""
    if pre[-1] in SPACE_TAB:
        return "tail", s[b:e], _rtrim(pre)
    return None


def _key(t):
    t = _trim(unicodedata.normalize("NFC", t).replace("#", " "))
    out, sp = [], False
    for c in t:
        if c in SPACE_TAB:
            sp = True
            continue
        if sp:
            out.append(" ")
            sp = False
        out.append(c)
    return "".join(out).casefold()


class Parsed:
    def __init__(self, body):
        self.text = unicodedata.normalize("NFC", _newlines(body))
        self.spans = _lines(self.text)
        self.L = [self.text[a:b] for a, b in self.spans]
        # blocks: (kind, first_line, last_line, extra)
        self.blocks = []
        i, n = 0, len(self.L)
        while i < n:
            fo = _fence_open(self.L[i])
            if fo:
                j = i + 1
                while j < n and not _fence_close(self.L[j], *fo):
                    j += 1
                last = j if j < n else n - 1
                self.blocks.append(("fence", i, last, None))
                i = last + 1
                continue
            h = _atx(self.L[i])
            if h:
                self.blocks.append(("heading", i, i, h))
            else:
                self.blocks.append(("line", i, i, None))
            i += 1
        self.fence_line = set()
        for kind, a, b, _ in self.blocks:
            if kind == "fence":
                self.fence_line.update(range(a, b + 1))
        # section tree
        self.nodes = [{"level": 0, "text": None, "parent": None, "blocks": [], "line": -1}]
        stack = [0]
        for bi, (kind, a, b, x) in enumerate(self.blocks):
            if kind == "heading":
                lvl, t = x
                while self.nodes[stack[-1]]["level"] >= lvl:
                    stack.pop()
                self.nodes.append({"level": lvl, "text": t, "parent": stack[-1], "blocks": [], "line": a})
                stack.append(len(self.nodes) - 1)
                self.current = len(self.nodes) - 1
            else:
                self.nodes[len(self.nodes) - 1]["blocks"].append(bi)

    def _render(self, line_ids):
        rows = []
        for i in line_ids:
            s = _rtrim(self.L[i])
            fenced = i in self.fence_line
            if not fenced:
                a = _anchor(s)
                if a and a[0] == "only":
                    continue
                if a:
                    s = a[2]
            if not fenced and s == "" and rows and rows[-1] == ("", False):
                continue
            rows.append((s, fenced))
        b, e = 0, len(rows)
        while b < e and rows[b][0] == "":
            b += 1
        while e > b and rows[e - 1][0] == "":
            e -= 1
        return "\n".join(r[0] for r in rows[b:e])

    def node_text(self, ni):
        ids = []
        for bi in self.nodes[ni]["blocks"]:
            _, a, b, _ = self.blocks[bi]
            ids.extend(range(a, b + 1))
        return self._render(ids)

    def lookup(self, fragment):
        want = [_key(p) for p in fragment.split("#")]
        res = []
        for ni in range(1, len(self.nodes)):
            if _key(self.nodes[ni]["text"]) != want[-1]:
                continue
            chain, p = [], self.nodes[ni]["parent"]
            while p:
                chain.append(p)
                p = self.nodes[p]["parent"]
            chain.reverse()
            need = want[:-1]
            q = 0
            for c in chain:
                if q < len(need) and _key(self.nodes[c]["text"]) == need[q]:
                    q += 1
            if q == len(need):
                res.append(ni)
        return res

    # ---- block anchors -------------------------------------------------------------------------
    def _is_breaker(self, i):
        if i in self.fence_line:
            return False
        if _atx(self.L[i]) is not None:
            return True
        return _blank(self.L[i])

    def anchor_blocks(self):
        runs, cur = {}, None
        for i in range(len(self.L)):
            if self._is_breaker(i):
                cur = None
            else:
                if cur is None:
                    cur = i
                runs[i] = cur
        found = {}
        for i in range(len(self.L)):
            if i in self.fence_line or _atx(self.L[i]) is not None:
                continue
            a = _anchor(_rtrim(self.L[i]))
            if not a or a[1] in found:
                continue
            if a[0] == "tail":
                found[a[1]] = list(range(runs[i], i + 1))
                continue
            j = i - 1
            if j >= 0 and j not in runs and _blank(self.L[j]) and j not in self.fence_line:
                j -= 1
            found[a[1]] = list(range(runs[j], j + 1)) if j >= 0 and j in runs else None
        return found


def sel(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def summary(body):
    p = Parsed(body)
    return {
        "root": p.node_text(0),
        "headings": [(p.nodes[ni]["level"], p.nodes[ni]["text"], p.node_text(ni)) for ni in range(1, len(p.nodes))],
        "anchors": {a: (None if ids is None else p._render(ids)) for a, ids in sorted(p.anchor_blocks().items())},
    }


def own_text(body, fragment=None):
    p = Parsed(body)
    if not fragment:
        return p.node_text(0)
    if fragment.startswith("^"):
        ids = p.anchor_blocks().get(fragment[1:])
        return None if ids is None else p._render(ids)
    hits = p.lookup(fragment)
    return p.node_text(hits[0]) if hits else None
