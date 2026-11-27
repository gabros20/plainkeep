"""PKF link extraction and resolution, implementation B (GRAMMAR.md L1-L7, R).

Structure
---------
No regular expressions and no third-party Markdown library.

* Block pass (``_blocks``): a line-by-line state machine over the body
  (states: none / paragraph / fenced code) recognising blank lines, ATX
  headings, fenced code (``` and ~~~), indented code (cannot interrupt a
  paragraph) and paragraphs.  Each paragraph / heading becomes an *inline
  block*: a string plus a parallel list of document offsets.  Link reference
  definitions are peeled off the start of each paragraph and collected (first
  definition of a label wins) before any inline scanning happens.
* Inline pass (``_scan_inlines``): a left-to-right scanner with a bracket stack
  in the style of the CommonMark reference algorithm (active/inactive openers,
  ``bracket_after``), trying at each position: backslash escape, code span,
  entity/numeric reference, autolink, raw HTML, EMBED / WIKILINK (before the
  link rules), ``[`` / ``![`` openers, and ``]`` closers (inline link, then
  full / collapsed / shortcut reference).  Emphasis is not needed and not
  implemented.
* Resolution: an ``_Inventory`` object builds the name registry (records,
  unenrolled, assets, record aliases) with name-path keys; wikilink and
  Markdown resolvers follow L4 / L5 step by step; ``_fragment`` implements L6.

SPEC GAPS (choices made where GRAMMAR.md is silent or ambiguous)
----------------------------------------------------------------
G-L1  Line endings in the body: CR LF and a lone CR are both treated as line
      endings for the CommonMark parse (CommonMark rule; C4 now agrees, A1).
      Offsets are only used for ordering.
G-L2  Aliases: inventory entries carry ``aliases`` (list of names); only entries
      of kind ``record`` contribute aliases (L3 "alias (of a record)"); aliases on
      ``unenrolled`` entries are ignored.  An alias's name path is
      ``<record folder>/<alias>`` (just ``<alias>`` at the vault root).
G-L3  Name paths: a record/unenrolled entry's name path is its path with a
      final ``.md`` removed (ASCII case-insensitive); an asset's is its full path;
      an unmanaged / symlink / other-volume entry uses the record rule if it
      ends in ``.md`` and its full path otherwise.
G-L4  Bare names (L4.5): the key compared is the entry's registry name - its
      ``name`` field when present (A3), else the LAST component of its name
      path - for every registry entry (Ss, Vv and Ff alike); an alias's
      registry name is the alias itself.  Scopes are compared by path key (A4).  A missing/None ``scope`` on a registry entry means vault
      scope ``""``.  The source's own scope is taken from its inventory entry
      only when that entry is a registry kind.
G-L5  The Ss step (own folder scope) applies ``stale-link`` (alias-only match)
      and ``not-enrolled`` just as the Vv step does; ``shadows-folder-scoped`` is
      only produced by the Vv step.
G-L6  Source-relative wikilinks ("then as root-anchored") include unmanaged
      files as candidates (with ``unmanaged-target``); suffix paths do not.
G-L7  Path validity checks are made in one left-to-right pass over the
      components, the first problem wins (e.g. ``../`` from a root-level source is
      ``outside-vault``, not ``not-a-file``; ``../../x//y`` likewise).  For
      Markdown paths each segment is percent-decoded and checked
      (bad-encoding, then bad-path for '/' or '\\') before step 6 is applied to
      the segment list.
G-L8  A wikilink's "that exact name path" for symlink / other-volume (L4 2-4) is
      compared with the same rule as candidates (key equality for root/relative,
      equality or component-aligned suffix for suffix paths), by name key, not
      byte for byte; Markdown (L5.7) likewise uses file-path key equality with
      R or R + ``.md``.  If several match, the first in inventory order decides.
G-L9  ``ambiguous`` results have ``target``/``id`` null and fragment ``none``;
      their candidates (and ``needs-path`` hints) are the distinct TARGET paths
      (an alias contributes its record's path), sorted by code point.
G-L10 ``query-ignored`` is reported whenever the destination (before '#') contains
      '?', even with an empty query, and is kept on ``self``, ``resolved``,
      ``ambiguous`` and ``missing`` results.
G-L11 ``spelling-differs`` (L5.8) compares the target path with the path as
      written (percent-decoded, dot segments applied, NOT NFC-normalised;
      plus ``.md`` when only R + ``.md`` matched).  Comparing with the NFC form R
      would make "normalisation" differences undetectable, and comparing with
      R when the match was via R + ``.md`` would flag every extension-less link.
G-L12 A Markdown path that resolves to the vault root (``a/..``) or ends in a
      ``.``/``..`` segment is looked up like any other path (normally
      ``no-such-path``); only a final EMPTY segment is ``not-a-file``.
G-L13 Fragment percent-decoding (L5.3) uses the L5.5 rule; if the bytes are not
      valid UTF-8 the raw fragment text is used (so it normally fails to match).
G-L14 L6 heading paths: "among their ancestors, headings matching c1..c(n-1) in
      that order" is read as a (not necessarily contiguous) subsequence of the
      ancestor chain, outermost first.  The ancestor chain of a heading of level
      L is: the nearest earlier heading with level < L, then the nearest
      earlier one with a level below that, and so on.
G-L15 Fragment checking: ``not-checked`` for entries of kind ``asset`` and for any
      other target whose path does not end in ``.md`` (e.g. an unmanaged PDF);
      otherwise headings/blocks of the entry are used (missing lists = empty).
      A self link whose source is not in the inventory checks against nothing.
G-L16 Reference labels: "trim" and "collapse" use SP, TAB and LF only (not other
      Unicode white space); the fold is the pinned table applied per code point
      with no normalisation.  A full reference whose label is blank (``[x][ ]``)
      is not a link and does not fall back to a shortcut reference (as in
      commonmark.js and markdown-it).
G-L17 Heading key (L6) "runs of WS" = runs of SP/TAB; inventory heading text is
      used as given (no Markdown inline processing of heading text).
G-L18 Header occurrences use the L1 WIKILINK grammar on the whole string value
      (so a header value ``[[a`b]]`` - valid H4 W form - is not an occurrence).
G-L19 Occurrence ``id`` is the target entry's ``id`` field (None when absent, e.g.
      most assets and all unenrolled files); for ``self`` it is the source
      entry's id.
G-L20 An inline-link destination ``<>`` or ``()`` and a reference definition
      ``[x]: <>`` give D empty: no occurrence (D21), but the construct is still
      consumed as a link (its text is not re-scanned as plain text).
G-L21 Tabs in block indentation expand to the next multiple of 4 columns;
      paragraph continuation lines are stripped of all leading SP/TAB.
"""

import html.entities
import importlib.util
import os
import unicodedata

try:
    import header_b as _hb
except ImportError:  # loaded by path from elsewhere
    _spec = importlib.util.spec_from_file_location(
        "header_b", os.path.join(os.path.dirname(os.path.abspath(__file__)), "header_b.py"))
    _hb = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_hb)

name_key = _hb.name_key
fold = _hb.fold

ASCII_PUNCT = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
SPTAB = " \t"
WIKI_EXCL = frozenset("[]`\n\r")


def _is_alpha(c):
    return ("A" <= c <= "Z") or ("a" <= c <= "z")


def _is_digit(c):
    return "0" <= c <= "9"


def _is_alnum(c):
    return _is_alpha(c) or _is_digit(c)


def _is_hex(c):
    return _is_digit(c) or ("A" <= c <= "F") or ("a" <= c <= "f")


def _is_ctrl_or_space(c):
    o = ord(c)
    return o <= 0x20 or o == 0x7F


# ===========================================================================
# inline primitives
# ===========================================================================

def match_wiki(s, i):
    """s[i:i+2] == '[[' -> (T, end) or None."""
    if not s.startswith("[[", i):
        return None
    k = i + 2
    n = len(s)
    while k < n and s[k] not in WIKI_EXCL:
        k += 1
    if k == i + 2 or not s.startswith("]]", k):
        return None
    return s[i + 2:k], k + 2


def match_entity(s, i):
    """s[i] == '&' -> (decoded, end) or None."""
    n = len(s)
    j = i + 1
    if j < n and s[j] == "#":
        j += 1
        if j < n and s[j] in "xX":
            k = j + 1
            while k < n and _is_hex(s[k]):
                k += 1
            digits = s[j + 1:k]
            if not (1 <= len(digits) <= 6):
                return None
            cp = int(digits, 16)
        else:
            k = j
            while k < n and _is_digit(s[k]):
                k += 1
            digits = s[j:k]
            if not (1 <= len(digits) <= 7):
                return None
            cp = int(digits)
        if k >= n or s[k] != ";":
            return None
        if cp == 0 or cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
            return "�", k + 1
        return chr(cp), k + 1
    if j >= n or not _is_alpha(s[j]):
        return None
    k = j
    while k < n and _is_alnum(s[k]) and k - j < 32:
        k += 1
    if k >= n or s[k] != ";":
        return None
    name = s[j:k] + ";"
    val = html.entities.html5.get(name)
    if val is None:
        return None
    return val, k + 1


def match_code_span(s, i):
    """s[i] == '`' -> (end or None, run length)."""
    n = len(s)
    run = 0
    while i + run < n and s[i + run] == "`":
        run += 1
    j = i + run
    while True:
        k = s.find("`", j)
        if k < 0:
            return None, run
        r2 = 0
        while k + r2 < n and s[k + r2] == "`":
            r2 += 1
        if r2 == run:
            return k + r2, run
        j = k + r2


_EMAIL_LOCAL = frozenset(".!#$%&'*+/=?^_`{|}~-")


def match_autolink(s, i):
    n = len(s)
    # URI autolink
    j = i + 1
    if j < n and _is_alpha(s[j]):
        k = j + 1
        while k < n and (_is_alnum(s[k]) or s[k] in "+.-"):
            k += 1
        if 2 <= k - j <= 32 and k < n and s[k] == ":":
            m = k + 1
            while m < n and not _is_ctrl_or_space(s[m]) and s[m] not in "<>":
                m += 1
            if m < n and s[m] == ">":
                return m + 1
    # email autolink
    k = j
    while k < n and (_is_alnum(s[k]) or s[k] in _EMAIL_LOCAL):
        k += 1
    if k == j or k >= n or s[k] != "@":
        return None
    m = k + 1
    while True:
        # one label: [a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?
        st = m
        while m < n and (_is_alnum(s[m]) or s[m] == "-"):
            m += 1
        lab = s[st:m]
        if not lab or len(lab) > 63 or not _is_alnum(lab[0]) or not _is_alnum(lab[-1]):
            return None
        if m < n and s[m] == ".":
            m += 1
            continue
        break
    if m < n and s[m] == ">":
        return m + 1
    return None


def _skip_tag_ws(s, k):
    n = len(s)
    nl = 0
    st = k
    while k < n and (s[k] in SPTAB or s[k] == "\n"):
        if s[k] == "\n":
            nl += 1
            if nl > 1:
                break
        k += 1
    return k, k - st


def match_html(s, i):
    """Inline raw HTML per CommonMark 0.31.2; s[i] == '<' -> end or None."""
    n = len(s)
    if s.startswith("<!--", i):
        if s.startswith("<!-->", i):
            return i + 5
        if s.startswith("<!--->", i):
            return i + 6
        k = s.find("-->", i + 4)
        return k + 3 if k >= 0 else None
    if s.startswith("<?", i):
        k = s.find("?>", i + 2)
        return k + 2 if k >= 0 else None
    if s.startswith("<![CDATA[", i):
        k = s.find("]]>", i + 9)
        return k + 3 if k >= 0 else None
    if s.startswith("<!", i):
        if i + 2 < n and _is_alpha(s[i + 2]):
            k = s.find(">", i + 2)
            return k + 1 if k >= 0 else None
        return None
    closing = s.startswith("</", i)
    k = i + 2 if closing else i + 1
    if k >= n or not _is_alpha(s[k]):
        return None
    while k < n and (_is_alnum(s[k]) or s[k] == "-"):
        k += 1
    if closing:
        k, _ = _skip_tag_ws(s, k)
        return k + 1 if k < n and s[k] == ">" else None
    # attributes
    while True:
        k2, w = _skip_tag_ws(s, k)
        if w == 0 or k2 >= n or not (_is_alpha(s[k2]) or s[k2] in "_:"):
            break
        m = k2 + 1
        while m < n and (_is_alnum(s[m]) or s[m] in "_.:-"):
            m += 1
        k = m
        # optional value spec
        v, _ = _skip_tag_ws(s, k)
        if v < n and s[v] == "=":
            v, _ = _skip_tag_ws(s, v + 1)
            if v >= n:
                return None
            q = s[v]
            if q in "\"'":
                e = s.find(q, v + 1)
                if e < 0:
                    return None
                k = e + 1
            else:
                e = v
                while e < n and not (s[e] in " \t\n\"'=<>`"):
                    e += 1
                if e == v:
                    return None
                k = e
    k, _ = _skip_tag_ws(s, k)
    if k < n and s[k] == "/":
        k += 1
    return k + 1 if k < n and s[k] == ">" else None


def decode_text(t):
    """Backslash escapes of ASCII punctuation and entity references."""
    out = []
    i = 0
    n = len(t)
    while i < n:
        c = t[i]
        if c == "\\" and i + 1 < n and t[i + 1] in ASCII_PUNCT:
            out.append(t[i + 1])
            i += 2
            continue
        if c == "&":
            m = match_entity(t, i)
            if m:
                out.append(m[0])
                i = m[1]
                continue
        out.append(c)
        i += 1
    return "".join(out)


def parse_link_label(s, j):
    """s[j] == '[' -> (raw inner, end) or None (no unescaped brackets, <= 999)."""
    n = len(s)
    if j >= n or s[j] != "[":
        return None
    k = j + 1
    while k < n:
        c = s[k]
        if c == "\\" and k + 1 < n:
            k += 2
            continue
        if c == "[":
            return None
        if c == "]":
            inner = s[j + 1:k]
            if len(inner) > 999:
                return None
            return inner, k + 1
        k += 1
    return None


def parse_dest(s, j):
    """-> (raw, end, pointy) or None.  Bare destinations may be empty here."""
    n = len(s)
    if j < n and s[j] == "<":
        k = j + 1
        while k < n:
            c = s[k]
            if c == "\\" and k + 1 < n and s[k + 1] in ASCII_PUNCT:
                k += 2
                continue
            if c == "\n" or c == "<":
                return None
            if c == ">":
                return s[j + 1:k], k + 1, True
            k += 1
        return None
    k = j
    depth = 0
    while k < n:
        c = s[k]
        if c == "\\" and k + 1 < n and s[k + 1] in ASCII_PUNCT:
            k += 2
            continue
        if c == "(":
            depth += 1
            if depth > 32:
                return None
        elif c == ")":
            if depth == 0:
                break
            depth -= 1
        elif _is_ctrl_or_space(c):
            break
        k += 1
    if depth != 0:
        return None
    return s[j:k], k, False


def parse_title(s, j):
    n = len(s)
    if j >= n or s[j] not in "\"'(":
        return None
    close = ")" if s[j] == "(" else s[j]
    k = j + 1
    while k < n:
        c = s[k]
        if c == "\\" and k + 1 < n and s[k + 1] in ASCII_PUNCT:
            k += 2
            continue
        if c == close:
            return k + 1
        if close == ")" and c == "(":
            return None
        k += 1
    return None


def skip_spnl(s, k):
    n = len(s)
    while k < n and s[k] in SPTAB:
        k += 1
    if k < n and s[k] == "\n":
        k += 1
        while k < n and s[k] in SPTAB:
            k += 1
    return k


def parse_inline_tail(s, j):
    """j = index after '(' -> (decoded dest, end) or None."""
    n = len(s)
    k = skip_spnl(s, j)
    r = parse_dest(s, k)
    if r is None:
        return None
    raw, k2, pointy = r
    if not pointy and k2 == k and (k2 >= n or s[k2] != ")"):
        return None
    k3 = skip_spnl(s, k2)
    if k3 > k2 and k3 < n and s[k3] in "\"'(":
        t = parse_title(s, k3)
        if t is not None:
            k3 = skip_spnl(s, t)
    if k3 < n and s[k3] == ")":
        return decode_text(raw), k3 + 1
    return None


def norm_label(raw):
    out = []
    pending = False
    for c in raw:
        if c in " \t\n":
            pending = True
            continue
        if pending and out:
            out.append(" ")
        pending = False
        out.append(c)
    return fold("".join(out))


# ===========================================================================
# block pass
# ===========================================================================

def _indent(line):
    w = 0
    k = 0
    while k < len(line) and line[k] in SPTAB:
        w = w + 1 if line[k] == " " else w + 4 - (w % 4)
        k += 1
    return w, k


def _fence_open(line):
    w, k = _indent(line)
    if w >= 4 or k >= len(line) or line[k] not in "`~":
        return None
    c = line[k]
    m = k
    while m < len(line) and line[m] == c:
        m += 1
    if m - k < 3:
        return None
    if c == "`" and "`" in line[m:]:
        return None
    return c, m - k


def _fence_close(line, fence):
    c, ln = fence
    w, k = _indent(line)
    if w >= 4:
        return False
    m = k
    while m < len(line) and line[m] == c:
        m += 1
    if m - k < ln:
        return False
    return all(ch in SPTAB for ch in line[m:])


def _atx(line):
    """-> (content start index, content end index) or None."""
    w, k = _indent(line)
    if w >= 4:
        return None
    m = k
    while m < len(line) and line[m] == "#":
        m += 1
    lvl = m - k
    if not (1 <= lvl <= 6):
        return None
    if m < len(line) and line[m] not in SPTAB:
        return None
    a = m
    while a < len(line) and line[a] in SPTAB:
        a += 1
    b = len(line)
    while b > a and line[b - 1] in SPTAB:
        b -= 1
    # optional closing sequence
    e = b
    while e > a and line[e - 1] == "#":
        e -= 1
    if e < b and (e == a or line[e - 1] in SPTAB):
        b = e
        while b > a and line[b - 1] in SPTAB:
            b -= 1
    return a, b


def _parse_definitions(s, defs):
    """Peel link reference definitions off the start of paragraph text s.
    Returns the index where the remaining paragraph text starts."""
    pos = 0
    n = len(s)
    while pos < n:
        lab = parse_link_label(s, pos)
        if lab is None:
            break
        inner, k = lab
        if not inner.strip(" \t\n"):
            break
        if k >= n or s[k] != ":":
            break
        k = skip_spnl(s, k + 1)
        r = parse_dest(s, k)
        if r is None:
            break
        raw, k2, pointy = r
        if not pointy and k2 == k:
            break
        end = None
        k3 = skip_spnl(s, k2)
        if k3 > k2 and k3 < n and s[k3] in "\"'(":
            t = parse_title(s, k3)
            if t is not None:
                m = t
                while m < n and s[m] in SPTAB:
                    m += 1
                if m >= n or s[m] == "\n":
                    end = m
        if end is None:
            m = k2
            while m < n and s[m] in SPTAB:
                m += 1
            if m >= n or s[m] == "\n":
                end = m
            else:
                break
        key = norm_label(inner)
        if key not in defs:
            defs[key] = decode_text(raw)
        pos = end + 1 if end < n else n
    return pos


def _blocks(text):
    """-> (inline blocks [(string, offsets)], definitions {label: dest})."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = []
    defs = {}
    para = []          # [(line, line start offset)]

    def flush():
        if not para:
            return
        chars = []
        offs = []
        for idx, (line, off) in enumerate(para):
            _, k = _indent(line)
            if idx:
                chars.append("\n")
                offs.append(off - 1)
            for q in range(k, len(line)):
                chars.append(line[q])
                offs.append(off + q)
        s = "".join(chars)
        start = _parse_definitions(s, defs)
        if start < len(s):
            blocks.append((s[start:], offs[start:]))
        del para[:]

    fence = None
    off = 0
    for line in text.split("\n"):
        line_off = off
        off += len(line) + 1
        if fence is not None:
            if _fence_close(line, fence):
                fence = None
            continue
        if all(c in SPTAB for c in line):
            flush()
            continue
        w, _ = _indent(line)
        if w >= 4:
            if para:
                para.append((line, line_off))
            continue
        f = _fence_open(line)
        if f is not None:
            flush()
            fence = f
            continue
        h = _atx(line)
        if h is not None:
            flush()
            a, b = h
            if b > a:
                blocks.append((line[a:b], list(range(line_off + a, line_off + b))))
            continue
        para.append((line, line_off))
    flush()
    return blocks, defs


# ===========================================================================
# inline pass
# ===========================================================================

class _Opener(object):
    __slots__ = ("pos", "image", "text_start", "active", "bracket_after")

    def __init__(self, pos, image, text_start):
        self.pos = pos
        self.image = image
        self.text_start = text_start
        self.active = True
        self.bracket_after = False


def _scan_inlines(s, offs, defs, out):
    n = len(s)
    i = 0
    stack = []

    def push(op):
        if stack:
            stack[-1].bracket_after = True
        stack.append(op)

    while i < n:
        c = s[i]
        if c == "\\":
            i += 2 if (i + 1 < n and s[i + 1] in ASCII_PUNCT) else 1
            continue
        if c == "`":
            end, run = match_code_span(s, i)
            i = end if end is not None else i + run
            continue
        if c == "&":
            m = match_entity(s, i)
            i = m[1] if m else i + 1
            continue
        if c == "<":
            e = match_autolink(s, i)
            if e is None:
                e = match_html(s, i)
            i = e if e is not None else i + 1
            continue
        if c == "!":
            if s.startswith("![[", i):
                w = match_wiki(s, i + 1)
                if w is not None:
                    out.append((offs[i], "embed", w[0]))
                    i = w[1]
                    continue
            if i + 1 < n and s[i + 1] == "[":
                push(_Opener(i, True, i + 2))
                i += 2
                continue
            i += 1
            continue
        if c == "[":
            w = match_wiki(s, i)
            if w is not None:
                out.append((offs[i], "wikilink", w[0]))
                i = w[1]
                continue
            push(_Opener(i, False, i + 1))
            i += 1
            continue
        if c == "]":
            i = _close(s, i, stack, defs, offs, out)
            continue
        i += 1


def _close(s, i, stack, defs, offs, out):
    n = len(s)
    if not stack:
        return i + 1
    op = stack[-1]
    if not op.active:
        stack.pop()
        return i + 1
    j = i + 1
    dest = None
    end = None
    if j < n and s[j] == "(":
        r = parse_inline_tail(s, j + 1)
        if r is not None:
            dest, end = r
    if dest is None:
        lab = parse_link_label(s, j)
        ref = None
        if lab is not None and lab[0] != "":
            ref, after = lab
        else:
            after = lab[1] if lab is not None else j
            if not op.bracket_after:
                ref = s[op.text_start:i]
        if ref is not None:
            d = defs.get(norm_label(ref))
            if d is not None:
                dest, end = d, after
    if dest is None:
        stack.pop()
        return i + 1
    stack.pop()
    if dest != "":
        out.append((offs[op.pos], "image" if op.image else "link", dest))
    if not op.image:
        for b in stack:
            if not b.image:
                b.active = False
    return end


def body_occurrence_texts(body):
    """[(offset, kind, text)] in document order (debug / tests)."""
    blocks, defs = _blocks(body)
    out = []
    for s, offs in blocks:
        _scan_inlines(s, offs, defs, out)
    out.sort(key=lambda t: t[0])
    return out


# ===========================================================================
# resolution
# ===========================================================================

REGISTRY_KINDS = ("record", "unenrolled", "asset")


def _ascii_lower(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def _strip_md(p):
    return p[:-3] if _ascii_lower(p[-3:]) == ".md" else p


def path_key(p):
    return "/".join(name_key(c) for c in p.split("/"))


def _dirname(p):
    k = p.rfind("/")
    return p[:k] if k >= 0 else ""


def _name_path(e):
    if e.get("kind") == "asset":
        return e["path"]
    return _strip_md(e["path"])


class _Reg(object):
    __slots__ = ("key", "last", "scope", "scope_key", "entry", "alias")

    def __init__(self, name_path, scope, entry, alias):
        self.key = path_key(name_path)
        # registry name: the entry's "name" when present (A3, package main
        # files), else the last component of the name path; aliases use theirs
        name = None if alias else entry.get("name")
        self.last = name_key(name) if name else self.key.rsplit("/", 1)[-1]
        self.scope = scope
        self.scope_key = path_key(scope) if scope else ""
        self.entry = entry
        self.alias = alias


class _Inventory(object):
    def __init__(self, inventory):
        self.entries = list(inventory or [])
        self.by_path = {}
        for e in self.entries:
            self.by_path.setdefault(e["path"], e)
        self.registry = []
        self.unmanaged = []     # _Reg-like for unmanaged files
        self.blocked = []       # symlink / other-volume
        for e in self.entries:
            kind = e.get("kind")
            if kind in REGISTRY_KINDS:
                scope = e.get("scope") or ""
                self.registry.append(_Reg(_name_path(e), scope, e, False))
                if kind == "record":
                    folder = _dirname(e["path"])
                    for a in e.get("aliases") or []:
                        ap = folder + "/" + a if folder else a
                        self.registry.append(_Reg(ap, scope, e, True))
            elif kind == "unmanaged":
                self.unmanaged.append(_Reg(_name_path(e), None, e, False))
            elif kind in ("symlink", "other-volume"):
                self.blocked.append(_Reg(_name_path(e), None, e, False))
        self.file_keys = [(path_key(e["path"]), e) for e in self.entries
                          if e.get("kind") not in ("symlink", "other-volume")]
        self.blocked_files = [(path_key(e["path"]), e) for e in self.entries
                              if e.get("kind") in ("symlink", "other-volume")]


def _occ(kind, text, status, target=None, ident=None, candidates=(), reason=None,
         warnings=(), fragment="none"):
    return {"kind": kind, "text": text, "status": status, "target": target,
            "id": ident, "candidates": sorted(set(candidates)), "reason": reason,
            "warnings": sorted(set(warnings)), "fragment": fragment}


def _heading_key(t):
    t = unicodedata.normalize("NFC", t)
    out = []
    pending = False
    for c in t:
        if c in SPTAB:
            pending = True
            continue
        if pending and out:
            out.append(" ")
        pending = False
        out.append(c)
    return fold("".join(out))


def _fragment(entry, F):
    if F == "":
        return "none"
    if entry is None:
        entry = {}
    path = entry.get("path", "")
    if entry.get("kind") == "asset" or (path and _ascii_lower(path[-3:]) != ".md"):
        return "not-checked"
    if F.startswith("^"):
        return "ok" if F[1:] in (entry.get("blocks") or []) else "broken-anchor"
    keys = [_heading_key(c) for c in F.split("#")]
    hs = [(int(h[0]), _heading_key(h[1])) for h in (entry.get("headings") or [])]
    count = 0
    for idx, (lvl, hk) in enumerate(hs):
        if hk != keys[-1]:
            continue
        anc = []
        cur = lvl
        for j in range(idx - 1, -1, -1):
            if hs[j][0] < cur:
                anc.append(hs[j][1])
                cur = hs[j][0]
        anc.reverse()
        want = keys[:-1]
        p = 0
        for a in anc:
            if p < len(want) and a == want[p]:
                p += 1
        if p == len(want):
            count += 1
    return "ok" if count == 1 else ("broken-heading" if count == 0 else "ambiguous-heading")


def _group(regs):
    """distinct targets: {target path: (entry, all-via-alias)}"""
    g = {}
    for r in regs:
        p = r.entry["path"]
        if p in g:
            g[p] = (g[p][0], g[p][1] and r.alias)
        else:
            g[p] = (r.entry, r.alias)
    return g


def _resolved(kind, text, entry, alias_only, F, extra=()):
    w = list(extra)
    if alias_only:
        w.append("stale-link")
    k = entry.get("kind")
    if k == "unmanaged":
        w.append("unmanaged-target")
    if k == "unenrolled":
        w.append("not-enrolled")
    return _occ(kind, text, "resolved", entry["path"], entry.get("id"),
                warnings=w, fragment=_fragment(entry, F))


def _missing(kind, text, reason, candidates=(), warnings=()):
    return _occ(kind, text, "missing", None, None, candidates, reason, warnings)


def _self(kind, text, source_path, inv, F, warnings=()):
    e = inv.by_path.get(source_path)
    return _occ(kind, text, "self", source_path, e.get("id") if e else None,
                warnings=warnings, fragment=_fragment(e or {"path": source_path}, F))


def _from_group(kind, text, g, F, blocked_reason):
    if len(g) == 1:
        (entry, alias_only), = g.values()
        return _resolved(kind, text, entry, alias_only, F)
    if len(g) > 1:
        return _occ(kind, text, "ambiguous", candidates=list(g.keys()))
    return _missing(kind, text, blocked_reason or "no-such-path")


def _split_wiki(T):
    k = T.find("|")
    before = T
    if k >= 0:
        before = T[:k]
        if before.endswith("\\"):
            before = before[:-1]
    h = before.find("#")
    if h >= 0:
        P, F = before[:h], before[h + 1:]
    else:
        P, F = before, ""
    return P.strip(SPTAB), F


def _resolve_wiki(source_path, T, inv, kind):
    P, F = _split_wiki(T)
    if P == "":
        return _self(kind, T, source_path, inv, F)
    if P.startswith("/") or P.startswith("./") or P.startswith("../"):
        if P.startswith("/"):
            comps = P[1:].split("/")
            for c in comps:
                if c in ("", ".", ".."):
                    return _missing(kind, T, "bad-path")
            full = comps
        else:
            base = [c for c in _dirname(source_path).split("/") if c]
            comps = P.split("/")
            idx = 0
            while idx < len(comps) and comps[idx] in (".", ".."):
                if comps[idx] == "..":
                    if not base:
                        return _missing(kind, T, "outside-vault")
                    base.pop()
                idx += 1
            rest = comps[idx:]
            if not rest:
                return _missing(kind, T, "bad-path")
            for c in rest:
                if c in ("", ".", ".."):
                    return _missing(kind, T, "bad-path")
            full = base + rest
        key = path_key(_strip_md("/".join(full)))
        regs = [r for r in inv.registry if r.key == key]
        regs += [r for r in inv.unmanaged if r.key == key]
        blocked = [r for r in inv.blocked if r.key == key]
        return _from_group(kind, T, _group(regs), F,
                           blocked[0].entry.get("kind") if blocked else None)
    if "/" in P:
        for c in P.split("/"):
            if c in ("", ".", ".."):
                return _missing(kind, T, "bad-path")
        key = path_key(_strip_md(P))
        suf = "/" + key

        def hit(r):
            return r.key == key or r.key.endswith(suf)
        regs = [r for r in inv.registry if hit(r)]
        blocked = [r for r in inv.blocked if hit(r)]
        return _from_group(kind, T, _group(regs), F,
                           blocked[0].entry.get("kind") if blocked else None)
    # bare name
    K = name_key(_strip_md(P))
    src = inv.by_path.get(source_path)
    S = ""
    if src is not None and src.get("kind") in REGISTRY_KINDS:
        S = src.get("scope") or ""
    if S:
        SK = path_key(S)  # A4: scopes compared by path key
        ss = _group([r for r in inv.registry if r.scope_key == SK and r.last == K])
        if len(ss) == 1:
            (entry, alias_only), = ss.values()
            return _resolved(kind, T, entry, alias_only, F)
        if len(ss) > 1:
            return _occ(kind, T, "ambiguous", candidates=list(ss.keys()))
    vv = _group([r for r in inv.registry if r.scope == "" and r.last == K])
    ff = _group([r for r in inv.registry if r.scope != "" and r.last == K])
    if len(vv) == 1:
        (entry, alias_only), = vv.values()
        return _resolved(kind, T, entry, alias_only, F,
                         ["shadows-folder-scoped"] if ff else [])
    if len(vv) > 1:
        return _occ(kind, T, "ambiguous", candidates=list(vv.keys()))
    if ff:
        return _missing(kind, T, "needs-path", candidates=list(ff.keys()))
    return _missing(kind, T, "no-such-name")


def resolve_wikilink(source_path, T, inventory, kind="wikilink"):
    return _resolve_wiki(source_path, T, _Inventory(inventory), kind)


def _is_external(D):
    if D.startswith("//"):
        return True
    if not D or not _is_alpha(D[0]):
        return False
    k = 1
    while k < len(D) and (_is_alnum(D[k]) or D[k] in "+.-"):
        k += 1
    return k < len(D) and D[k] == ":"


def _pct_decode(seg):
    out = bytearray()
    k = 0
    n = len(seg)
    while k < n:
        c = seg[k]
        if c == "%" and k + 2 < n and _is_hex(seg[k + 1]) and _is_hex(seg[k + 2]):
            out.append(int(seg[k + 1:k + 3], 16))
            k += 3
            continue
        out.extend(c.encode("utf-8", "surrogatepass"))
        k += 1
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _resolve_md(source_path, D, inv, kind):
    if D == "":
        return None
    if _is_external(D):
        return _occ(kind, D, "external")
    h = D.find("#")
    if h >= 0:
        rest, Fraw = D[:h], D[h + 1:]
    else:
        rest, Fraw = D, ""
    F = _pct_decode(Fraw)
    if F is None:
        F = Fraw
    warnings = []
    q = rest.find("?")
    if q >= 0:
        rest = rest[:q]
        warnings.append("query-ignored")
    if rest == "":
        return _self(kind, D, source_path, inv, F, warnings)
    if rest.startswith("/"):
        base = []
        segs = rest[1:].split("/")
    else:
        base = [c for c in _dirname(source_path).split("/") if c]
        segs = rest.split("/")
    decoded = []
    for seg in segs:
        d = _pct_decode(seg)
        if d is None:
            return _missing(kind, D, "bad-encoding", warnings=warnings)
        if "/" in d or "\\" in d:
            return _missing(kind, D, "bad-path", warnings=warnings)
        decoded.append(d)
    comps = list(base)
    last = len(decoded) - 1
    for idx, d in enumerate(decoded):
        if d == "":
            return _missing(kind, D, "not-a-file" if idx == last else "bad-path",
                            warnings=warnings)
        if d == ".":
            continue
        if d == "..":
            if not comps:
                return _missing(kind, D, "outside-vault", warnings=warnings)
            comps.pop()
            continue
        comps.append(d)
    written = "/".join(comps)
    R = unicodedata.normalize("NFC", written)
    spellings = [(path_key(R), written)]
    if _ascii_lower(R[-3:]) != ".md":
        spellings.append((path_key(R + ".md"), written + ".md"))
    g = {}
    for fk, e in inv.file_keys:
        for key, sp in spellings:
            if fk == key and e["path"] not in g:
                g[e["path"]] = (e, sp)
    if len(g) == 1:
        (entry, sp), = g.values()
        w = list(warnings)
        if entry["path"] != sp:
            w.append("spelling-differs")
        return _resolved(kind, D, entry, False, F, w)
    if len(g) > 1:
        return _occ(kind, D, "ambiguous", candidates=list(g.keys()), warnings=warnings)
    for fk, e in inv.blocked_files:
        if any(fk == key for key, _ in spellings):
            return _missing(kind, D, e.get("kind"), warnings=warnings)
    return _missing(kind, D, "no-such-path", warnings=warnings)


def resolve_markdown(source_path, D, inventory, kind="link"):
    return _resolve_md(source_path, D, _Inventory(inventory), kind)


# ===========================================================================
# occurrences
# ===========================================================================

def _header_wiki_text(v):
    if not (isinstance(v, (list, tuple)) and v and v[0] == "s"):
        return None
    t = v[1]
    m = match_wiki(t, 0)
    if m is not None and m[1] == len(t):
        return m[0]
    return None


def occurrences(source_path, header, body, inventory):
    inv = _Inventory(inventory)
    result = []
    for _key, val in header or []:
        vals = val[1] if (val and val[0] == "list") else [val]
        for v in vals:
            T = _header_wiki_text(v)
            if T is not None:
                result.append(_resolve_wiki(source_path, T, inv, "header"))
    found = body_occurrence_texts(body or "")
    for _off, kind, text in found:
        if kind in ("wikilink", "embed"):
            result.append(_resolve_wiki(source_path, text, inv, kind))
        else:
            o = _resolve_md(source_path, text, inv, kind)
            if o is not None:
                result.append(o)
    return result
