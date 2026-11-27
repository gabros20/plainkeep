# PKF Files, closed (R20 test grammar, proposed for PKF 0.8 Part I)

Status: prototype text for review round 4 (`proto/review4/files/`). Everything here is normative for the
two implementations in this folder (`header_a.py`/`header_b.py`, `links_a.py`/`links_b.py`) and for the
conformance kit in `kit/`. Where this text and PKF 0.7 differ, RESULTS.txt lists the difference as a
decided rule (D-numbers below) or an amendment.

Notation: PEG-style. `/` is ordered choice, `*` `+` `?` as usual, `!x` negative look-ahead, `&x` positive
look-ahead, `'c'` a literal character, `U+XXXX` a code point. All matching is on Unicode code points of
the decoded text. There are no regular-expression classes: every class is listed.

```
WS      = U+0020 / U+0009                       ; the only whitespace (D1)
DIGIT   = '0'..'9'                              ; ASCII only
ALPHA   = 'A'..'Z' / 'a'..'z'                   ; ASCII only
CTRL    = U+0000..U+0008 / U+000A..U+001F / U+007F   ; TAB is not CTRL
```

---------------------------------------------------------------------------------------------------------

## H. The header

### H1. Bytes, lines and delimiters

1. The file is decoded as UTF-8. Any invalid sequence (including encoded surrogates and overlong forms)
   is the error `encoding`.
2. One U+FEFF at the very start is removed. Any other U+FEFF is an ordinary character.
3. The text is split at every LF into **lines**. A line's **terminator** is its LF; if the character
   before the LF is CR, that CR also belongs to the terminator (CRLF). The last line has no terminator
   when the text does not end with LF. A **line's content** is the line without its terminator. (A CR
   that is not immediately before an LF is content, not a terminator.)
4. **Opener.** Line 0 must have content exactly `---` and a terminator. Otherwise: `no-header`.
   (`---` alone with no LF, `--- `, `----` and an empty file are `no-header`.)
5. **Closer.** The first line i >= 1 whose content is exactly `---`. It may be the last, unterminated
   line (a header-only file without a final LF is valid, D2). If there is none: `unclosed-header`.
6. **Header lines** are lines 1 .. i-1. **Body** is all text after the closer's terminator; it is the
   empty string when the closer has no terminator.

```
document    = BOM? "---" EOL header-line* "---" (EOL body / EOF)
EOL         = U+000D? U+000A
header-line = !("---" (EOL / EOF)) line-content EOL
```

### H2. Error precedence

Errors are found in this order, and the first one found is the result (code + line number, line 0 being
the opener):

1. `encoding`
2. `no-header`
3. `unclosed-header`
4. header lines **in file order**; within one line, in this order:
   a. `control-char`: the line content contains a CTRL character (this includes a CR that is not part
      of a terminator);
   b. line classification (H3): `stray-line`, `bad-key-line`;
   c. `duplicate-key`;
   d. the value, scanned left to right (H4-H6); the first problem met is the error.

A reader MUST NOT guess at an erroneous record: it reports `code` and `line` and leaves the bytes alone.

### H3. Line classification (in this order)

1. **Blank**: the content is empty or only WS. Ignored.
2. **Comment**: after any leading WS, the first character is `#`. Ignored.
3. **Item**: the content is `WS* '-'` followed by WS or the end of the content. (Zero-indented items
   `- a` are items, D3.) An item is valid only while a **block list is open**; otherwise `stray-line`.
4. **Indented other**: the content starts with WS and is not blank, comment or item: `stray-line`.
5. **Key line**: `KEY ':' (WS / end)`, where `KEY = ('_' / ALPHA) ('_' / '-' / ALPHA / DIGIT)*`.
   Anything else is `bad-key-line` (this includes `key:value`, `key :`, `Kéy:` and a column-0 `-x`, D4).
   A key seen before is `duplicate-key` (case-sensitive).

A key line **closes** any open block list. If its value is *empty* (H4 form E) it **opens** a block list
for that key. Blank and comment lines never close a list. A key whose list received no items is `null`.

### H4. Values: which form

`V` is the rest of the key line after `':' WS*`, or of the item line after `'-' WS*`. The first matching
form is used.

| Form | Test on V | Context |
|---|---|---|
| E empty | V is empty, or V starts with `#` (it is preceded by WS or by the `:`/`-` and WS) | key: null or list opener; item: `null-list-item` |
| Q double-quoted | V starts with `"` | all |
| S single-quoted | V starts with `'` | all |
| W bare wikilink | V starts with `[[` and `WIKI` matches at the start of V, followed by `TAIL` | key, item |
| L flow list | V starts with `[` | key only; in an item: `nested-list` |
| P plain | anything else | all |

```
WIKI  = "[[" (!('[' / ']' / ',') CHAR)+ "]]"           ; CHAR = any non-CTRL character
TAIL  = WS* END / WS+ '#' CHAR*                          ; END = end of the line content
```

If V starts with `[[` but W does not match, a key value falls through to L (and then usually
`nested-list`); an item value is `nested-list`. `[[a]]` alone is the **string** `[[a]]`, never a list
holding a list (D5). `[[a, b]]` is not W (a comma) and is therefore `nested-list` (0.7 rule kept).

### H5. Scalars

**Q, double-quoted** (JSON string syntax, with a raw TAB allowed, D6):

```
dq      = '"' (dq-char / escape)* '"'
dq-char = !('"' / '\' / CTRL) CHAR            ; TAB is allowed raw
escape  = '\' ('"' / '\' / '/' / 'b' / 'f' / 'n' / 'r' / 't' / 'u' HEX HEX HEX HEX)
HEX     = DIGIT / 'A'..'F' / 'a'..'f'
```

- A `\` followed by anything else, or a missing closing `"`: `bad-double-quoted`.
- `\uD800`-`\uDBFF` must be followed immediately by `\uDC00`-`\uDFFF` (the pair is one code point);
  a high escape without that, or a low escape alone: `lone-surrogate`. Scanning is left to right: the
  first problem decides between `bad-double-quoted` and `lone-surrogate`.
- After the closing quote (key or item context): `TAIL` must follow, else `text-after-quoted`.
- A high escape not followed by `\u` + a low escape is `lone-surrogate` even when what follows is
  itself malformed or the end of the value (`"\uD800\uZZ"`, `"\uD800`): the problem is met at the
  high escape (B's G-H2).

**S, single-quoted**: `"'" ( "''" / !"'" CHAR )* "'"`; `''` is one `'`. PEG semantics: no
backtracking, so `'task''` is unterminated (`bad-single-quoted`), not the string `task` plus a stray quote
(a backtracking regex reads the latter; the kit reader had this bug until a vector caught it). A missing closing quote:
`bad-single-quoted`. Then `TAIL`, else `text-after-quoted`.

**W, bare wikilink**: the value is the string `[[T]]` exactly as written.

**P, plain** (key and item context): the text up to (not including) the first `#` that is immediately
preceded by WS, with trailing WS removed. Call it `s` (never empty here). Checks, in order:

1. first character is one of `{ } [ ] , & * ! | > % @` or a backtick, or, for a flow-list item, `#`:
   `not-flat-scalar` (D7; amendment A2: `[#a]` is an error, as in YAML, not the string `#a`);
2. `s` is `-`, `?` or `:`, or starts with one of them followed by WS: `not-flat-scalar`;
3. `s` contains `:` followed by WS, or ends with `:`: `not-flat-scalar` (a nested map in YAML);
4. typing, case-sensitive:
   - `~`, `null`, `Null`, `NULL` -> null (`null-list-item` inside a list);
   - `true`, `True`, `TRUE` -> true; `false`, `False`, `FALSE` -> false;
   - `NUMBER = '-'? ('0' / '1'..'9' DIGIT*) ('.' DIGIT+)?` -> the number (exact decimal);
   - anything else -> the string `s`.

Typing never applies to Q, S or W: `"12"` is a string.

### H6. Flow lists (form L, key context only)

Scanning starts after the `[`. "Skip WS" means skip SP and TAB.

```
loop:
  skip WS
  END            -> unclosed-list
  ']'            -> if the previous token was ',' and no item preceded it: empty-list-item
                    (that is `[,]`); otherwise the list ends (a single trailing comma is allowed, D8)
  ','            -> if no item since the last ',' (or since '['): empty-list-item
  '"'  -> Q ; "'" -> S
  '[' and WIKI matches here -> W
  '[' / '{' / '}' -> nested-list
  otherwise plain item: scan to the first of ',' ']' '[' '{' '}' END, or '#' preceded by WS
       stopped at '[' '{' '}'        -> nested-list
       stopped at '#' after WS       -> comment-in-flow-list
       stopped at END                -> unclosed-list
       item = scanned text with trailing WS removed; apply P checks 1-4 -> not-flat-scalar / null-list-item
  after a Q, S or W item: skip WS; then ',' or ']' continue;
       END -> unclosed-list; '#' (after WS) -> comment-in-flow-list; anything else -> text-after-quoted
after ']': the rest must be TAIL, else text-after-list
```

A plain item is checked when it ends (at its `,` or `]`), so `[a: b, {` is `not-flat-scalar` and
`[a, {` is `nested-list`. A flow list never spans lines (D9). After a W item the error code is
`text-after-quoted` too. "`#` preceded by WS" tests the character just before the `#` in the line, so
`[ #a]` is `comment-in-flow-list` and `[#a]` is `not-flat-scalar` (A2).

### H7. The value model

`string | number | true | false | null | list of (string | number | true | false)`. Numbers are kept as
exact decimal text. Lists never hold null or lists.

### H8. Error codes (closed set)

`encoding no-header unclosed-header control-char stray-line bad-key-line duplicate-key
bad-double-quoted lone-surrogate bad-single-quoted text-after-quoted text-after-list unclosed-list
nested-list empty-list-item null-list-item comment-in-flow-list not-flat-scalar`

---------------------------------------------------------------------------------------------------------

## C. Canonical form, content hash, revision, external id

### C1. Document

```
canonical = "---" LF (key-line LF)* "---" LF (LF body-text)?
key-line  = KEY ':' (' ' rendered)?          ; null renders as nothing: `key:`
```

Key order: `type`, `id`, `title`, `kind`, `status` (those present), then the rest in ascending code-point
order.

### C2. Values

- null: `key:`; booleans: `true`, `false`; list: `[` items joined by `, ` `]`, empty list `[]`.
- number: no leading `+` (none can occur), fractional trailing zeros removed, a `.` with no digits after
  it removed, `-0` -> `0`.
- string: **bare** when BARE(s) holds, else double-quoted (C3).

**BARE(s)**, purely lexical (D10). All of:

1. `s` is not empty;
2. `s` contains none of QCHARS: U+0000..U+001F, U+007F, U+0080..U+009F, U+2028, U+2029, U+FEFF,
   U+FFFE, U+FFFF;
3. the first and the last character are not in EDGE: U+0009, U+0020, U+00A0, U+1680, U+180E,
   U+2000..U+200A, U+202F, U+205F, U+3000;
4. then: if `s` matches DATE or DATETIME, BARE holds;
   ```
   DATE     = D D D D '-' D D '-' D D                       ; D = DIGIT
   DATETIME = DATE 'T' D D ':' D D (':' D D ('.' D+)?)? ('Z' / ('+' / '-') D D ':' D D)?
   ```
5. otherwise all of:
   - `s` contains none of `: # [ ] { } , & * ! | > ' " % @` and backtick;
   - the first character is not a DIGIT and not one of `- ? + . ~`;
   - `s` with A-Z mapped to a-z is not one of `true false yes no on off y n null = <<`.

No clause refers to what a YAML reader would do. Every YAML 1.1 and 1.2 number, timestamp, `.inf` and
`.nan` starts with a digit, a sign or a dot, so clause 5 covers all of them without listing them.

### C3. Double-quoted output

`"` then each character: `"` -> `\"`, `\` -> `\\`, U+0008 -> `\b`, U+000C -> `\f`, LF -> `\n`, CR -> `\r`,
TAB -> `\t`, any other QCHARS character -> `\u` + 4 lowercase hex digits; every other character raw.
Then `"`.

### C4. Body

1. Every CR LF becomes LF, **and so does every other CR** (amendment A1: PKF 0.7 kept a lone CR, so a
   body ending in a lone CR became CR LF after the final LF was added, and the canonical form was not a
   fixed point; CommonMark already treats a lone CR as a line ending).
2. Split at LF into lines. A line is **blank** if it is empty or only WS.
3. Remove blank lines from the start and from the end (D11).
4. If no line is left, the body is empty and the canonical form ends after the closing `---` LF.
   Otherwise: LF, the lines joined with LF, LF. No Unicode normalisation; everything else byte for byte.

### C5. Hashes and ids

- content hash = lowercase hex SHA-256 of the UTF-8 canonical form.
- revision = lowercase hex SHA-256 of UTF-8( NFC(slug as written) + LF + content hash ) (R21, D12).
- external id = `pk_` + the first 20 characters of lowercase RFC 4648 base32 (no padding) of
  SHA-256( `pkf-external-id/1` 0x00 vault-id 0x00 claim ). The **claim is named by the connector at
  ingestion**; there is no default (PKF 0.8, with tables4: "smallest pair" gave two ids when devices had
  seen different aliases). external_ids without a claim and without an explicit id is `claim-required`.
  claim = system `:` id split at the first `:`; system matches `[A-Za-z0-9][A-Za-z0-9.+_-]{0,63}` and is
  ASCII-lowercased; id is 1..1024 UTF-8 bytes, byte-exact (no folding, no NFC), without U+0000; the vault
  id is non-empty without U+0000 (else `bad-vault-id`, checked first). Anything else is `bad-external-id`;
  a claim not among the record's external_ids is `claim-not-in-external-ids` (D13). Vectors:
  `kit/vectors/external_id.json` (tables4's 13 id vectors imported, plus ingestion and refusal cases) and
  `revision_vectors.json` (copied from `proto/review4/tables/`).

---------------------------------------------------------------------------------------------------------

## N. Names

`name_key(s) = NFC( fold( NFD(s) ) )`, fold = Unicode 15.0 full case folding from the pinned table
(`legacy/casefold_pinned.json`). A path key is the path with every component name-keyed. Order: the
input may be in any normalisation form; NFD first, then fold, then NFC (D14).

---------------------------------------------------------------------------------------------------------

## L. Links

### L1. Where links are (AST)

The body is parsed as **CommonMark 0.31.2** with two inline extensions, WIKILINK and EMBED, tried at a
`[` (resp. `!`) **before** the link and image rules. Constructs CommonMark tries first at an earlier
position (code spans, autolinks, raw HTML, backslash escapes, entity references) win by position, as in
CommonMark: scanning is left to right.

```
WIKILINK = "[[" T "]]"          EMBED = "![[" T "]]"
T        = (!('[' / ']' / '`' / LF / CR) CHAR)+       ; no backtick, no line ending (D15)
```

- A `[` preceded by a backslash escape is text: `\[[a]]` is not a wikilink.
- A wikilink can appear inside the text of a Markdown link (`[see [[a]]](b.md)` gives two
  occurrences: the link to `b.md` and the wikilink `a`).
- `[[a]](b.md)` is the wikilink `a` followed by the text `(b.md)`.

For the CommonMark parse, CR LF and a lone CR are line endings (B's G-L1); tabs in block indentation
expand to the next multiple of 4 columns (G-L21). A link whose destination is empty (`[t]()`, `[t](<>)`,
`[x]: <>`) is consumed as a link, so its text is not re-scanned, but it is not an occurrence (G-L20). A
full reference with a blank label (`[x][ ]`) is not a link and does not fall back to a shortcut (G-L16).

Link **occurrences**, in this order:
1. header string values (scalars, and list items in order) whose whole text matches WIKILINK below
   (`source: "[[x]]"`, `related: ["[[a]]", "[[b]]"]`), in file order of the keys. The body's WIKILINK
   grammar applies, so a header string `[[a`b]]` (valid as header form W) is not an occurrence (G-L18);
2. body occurrences in document order of their opening character: WIKILINK, EMBED, Markdown inline
   links and images, full/collapsed/shortcut reference links and images. A reference definition is not
   an occurrence; a definition that no link uses is ignored. Text inside fenced or indented code, code
   spans, autolinks and raw HTML (inline or block) is never a link.

For a Markdown link or image, the **destination** is the CommonMark destination after backslash
escapes and entity references are decoded (no percent-decoding yet, no URL normalisation). Reference
labels are matched by: trim SP/TAB/LF, collapse each run of them to one space, then the pinned full
case fold, code point by code point, with no normalisation (D16, G-L16; CommonMark says "Unicode case fold"; markdown-it and commonmark.js use
`toLowerCase().toUpperCase()`, which differ for U+0131 and U+0130). The first definition of a label wins.

### L2. Wikilink text

`T` is split: **label** after the first `|`; if the text before that `|` ends in `\`, that `\` is
dropped (the table-cell escape `[[a\|b]]`, D17). The rest is split at the first `#` into **path** P and
**fragment** F. P is trimmed of WS. No escapes, entities or percent-decoding apply to wikilink text (D18).

### L3. The inventory

Resolution works on an inventory of entries, each with a vault-relative NFC `path` and, for entries in
the name registry, a **scope**: `""` for the vault scope, else the folder path of its folder scope (the
record's own folder for `names: folder` types and adopted files, the package folder for package
members; a twin has its owner's scope):

| kind | in name registry | matched by |
|---|---|---|
| `record` (managed or enrolled adopted) | yes, by slug, scope `vault` or `folder` | names and paths |
| (package main file) | its registry name is the entry's `name`, the package folder name, not `MAIN` (A3) | `[[book-a]]` by name, `[[book-a/MAIN]]` by path |
| `unenrolled` (adopted, discovered, no id yet) | yes, as a pending name | names and paths; result carries `not-enrolled` |
| `asset` | yes, by file name, scope `vault` or `folder` | names and paths |
| `alias` (of a record) | yes, in the record's scope; its path is `<record folder>/<alias>` | names and wikilink paths |
| `unmanaged` file | no | Markdown paths and root-anchored wikilinks only (`unmanaged-target`) |
| `symlink`, `other-volume` | no | never: `missing` with that reason |

A record's (or unenrolled file's) **name path** is its path without a final `.md` (ASCII
case-insensitive); an asset's is its full path; an unmanaged, symlink or other-volume entry uses the
record rule when it ends in `.md`, else its full path (G-L3). Only `record` entries contribute aliases
(G-L2). An entry without `scope` is in the vault scope. A source's own scope counts only when the source
is a registry kind (G-L4). Scopes are compared by path key (A4).

### L4. Wikilink resolution

Let P' = P with a final `.md` removed (ASCII case-insensitive). Then, in this order:

1. P empty: a link to the **source record itself** (status `self`), fragment checked against it.
2. P starts with `/`: **root-anchored**. The rest, split at `/`, must have no empty, `.` or `..`
   component (else `missing bad-path`). Candidates: entries whose name path key equals the key of P'
   (unmanaged files included, warning `unmanaged-target`).
3. P starts with `./` or `../`: **source-relative**. Leading `.`/`..` components are applied to the
   source's folder; a `..` above the vault root is `missing outside-vault`; `.`/`..` after a normal
   component, or an empty component, is `missing bad-path`. Then as root-anchored.
4. P contains `/`: **suffix path**. No empty, `.` or `..` component (else `missing bad-path`).
   Candidates: every entry whose name-path key equals the key of P' or ends with `/` + key of P'
   (component-aligned). **There is no precedence between a full match and a suffix match** (D19).
5. Otherwise a **bare name** K = name_key(P'):
   - Ss = when the source itself has a folder scope S: registry entries whose scope has the same
     **path key** as S (A4) and whose registry name has key K. One distinct target in Ss: resolved (a name in one's own folder scope is
     unique there, so nothing created elsewhere can take it, D30). Several: `ambiguous`. None: go on;
   - Vv = vault-scope registry entries with key K (records, unenrolled, assets, aliases);
   - Ff = folder-scope registry entries whose last name component has key K.
   - one distinct target in Vv: resolved; warning `stale-link` if only an alias matched,
     `shadows-folder-scoped` if Ff is not empty;
   - two or more distinct targets in Vv: `ambiguous` (a live slug and another record's alias are both
     candidates: no alias precedence, D20);
   - none in Vv, some in Ff: `missing needs-path`, hints = Ff paths;
   - none: `missing no-such-name`.

For 2-4: one distinct target: resolved (`stale-link` if only through an alias); several: `ambiguous`
with the sorted candidate paths; none: `missing no-such-path`, or `missing symlink` / `missing
other-volume` when such an entry matches by the same rule (key equality, plus component-aligned suffix
for 4; the first in inventory order decides, G-L8). Root-anchored and source-relative forms include
unmanaged files (G-L6); suffix and bare forms never do. Path checks run in one left-to-right pass and the
first problem wins (`../../x//y` from a root-level source is `outside-vault`, G-L7). `stale-link` and
`not-enrolled` apply in every step; `shadows-folder-scoped` only to a resolved Vv result, never to an
ambiguous one (G-L5, G-L9). Candidates and hints are distinct target paths (an alias contributes its
record's path), sorted by code point. A final `.md` is removed only when something remains (`.md` alone
stays `.md`).

### L5. Markdown link resolution (inline, reference, image)

Destination D (L1). In this order:

1. D is empty: not an occurrence (D21).
2. D starts with `//`, or with a scheme `ALPHA (ALPHA / DIGIT / '+' / '.' / '-')* ':'`: `external`.
   (`C:/x` is therefore external, D22.)
3. Split D at the first `#`: fragment F (percent-decoded as in 5; if that is not UTF-8 the raw text
   is used, G-L13) and the rest; split the rest at the first `?`: the query is ignored with warning
   `query-ignored`, which is kept on every result, `self` included, even for an empty query (G-L10).
4. Path part empty: `self` with F.
5. Leading `/`: base is the vault root; else the source's folder. Split the path at `/`. All segments
   are decoded and checked first (bad-encoding, then bad-path), then step 6 runs. Every segment
   is percent-decoded: each `%` followed by two HEX is one byte; a `%` not followed by two HEX is kept
   as `%`; the bytes must be valid UTF-8, else `missing bad-encoding`. A decoded segment containing `/`
   or `\` is `missing bad-path` (an encoded separator is never a separator, D23).
6. An empty segment (`a//b`) is `missing bad-path`; a final empty segment (`dir/`) is
   `missing not-a-file`. Decoded `.` is skipped and decoded `..` removes one component; going above the
   root is `missing outside-vault` (never clamped, D24).
7. R = the resulting path (`a/..`, `x/.` are looked up like any other path, G-L12). Candidates: entries whose file path key equals key(R), and, when R does
   not end in `.md` (ASCII case-insensitive), entries whose file path key equals key(R + `.md`). Aliases
   never match a Markdown path. Several distinct targets: `ambiguous`; none: `missing no-such-path`
   (or `symlink`/`other-volume`).
8. When the target's path differs byte for byte from R **as written** (decoded, dot segments applied,
   not NFC-normalised; plus `.md` when only R + `.md` matched), warning `spelling-differs` (it would
   break on a case-sensitive host such as GitHub, G-L11).

### L6. Fragments

F empty: no fragment. Assets, and any target whose path does not end in `.md`: `not-checked`
(G-L15). A heading's text is the inventory's text as given, with no inline Markdown processing (G-L17).
The ancestor chain of a heading of level L is the nearest earlier heading of lower level, then the
nearest earlier one below that, and so on; c1..c(n-1) must be a not necessarily contiguous subsequence
of it, outermost first (G-L14). `^id`: the block id must exist in the target (exact
match): `ok` or `broken-anchor`. Otherwise F is split at `#` into a heading path c1..cn. A heading's
key: NFC, runs of WS collapsed to one space, trimmed, pinned full case fold. Matches for cn are the
headings with key(cn) that have, among their ancestors (by ATX level), headings matching c1..c(n-1) in
that order. 0 -> `broken-heading`, 1 -> `ok`, 2+ -> `ambiguous-heading`. A fragment problem never changes
the record target.

### L7. Symlinks, volumes, the vault boundary

Inventory discovery never follows a symbolic link (file or folder), a Windows reparse point, or a mount
point onto another volume (`st_dev` differs). Each is listed as a `symlink` or `other-volume` entry and
reported; it is never a record or an asset, and nothing is read through it. Resolution is purely on
vault-relative paths, so no link can reach outside the vault (D25).

---------------------------------------------------------------------------------------------------------

## A. Adoption and globs

### A1. Globs

Patterns in `adopted` and `unmanaged` are vault-relative, `/`-separated, NFC. `*` matches any run of
characters within one component, `?` one character within one component, `**` (a whole component) zero
or more components. `[`, `{`, a leading `/`, `.` or `..` components are invalid patterns (reported,
ignored). Matching compares name keys (case-insensitive) component by component. A pattern also matches
everything below a folder it matches (`legacy` == `legacy/**`).

### A2. Precedence (D26)

For a path matched by both lists, the pattern with more **leading literal components** (components
before the first one containing `*`, `?`) wins; on a tie, `unmanaged` wins (it is the state that never
writes). Paths under a type's collection folder, under `types/`, `plainkeep/`, dot folders and `Home.md`
are never adopted or unmanaged (`glob-ignored-reserved`). A Markdown file outside collections and outside
every glob is `stray`: reported, treated as unmanaged.

### A3. The enrollment state machine (D27)

```
            preview(path)                 enroll(path, token, id?)
discovered ───────────────▶ previewed ───────────────────────────▶ enrolled
    ▲   bytes changed            │                                     │ observed: id removed, header broken,
    └────────────────────────────┘                                     │ path left the adopted scope, file absent
                                                                       ▼
                                                     id-lost / unparseable / out-of-scope / absent
                                                     (the id stays bound; repair is an explicit act)
```

- **headerless files** (D31): adopted Markdown with no header reads as an empty header plus the whole
  text as body; a file whose first line is `---` must parse, or it is `unparseable` (no guessing).
- **discovered**: a `.md` file under an adopted glob that the vault has not enrolled. An `id` already in
  its header does not enroll it. Read-only: it is
  indexed as an `unenrolled` entry so that its name takes part in collisions and links do not later
  retarget when it is enrolled.
- **preview** is pure: no byte, mtime or index change. It returns the proposed header (with the id it
  would assign, the header the file would get), diagnostics, and a token = SHA-256 of the file bytes.
- **enroll** is the only act that assigns an id. It refuses when the bytes changed since the preview
  (`stale-preview`). It writes `id` (a new one, or the file's existing `id` if that id is not taken in
  the vault; a taken id needs an explicit `new_id=true`, D28). A file with no header gets one.
- After enrollment, an observed change never mints or moves an id: a removed `id` is `id-lost` with a
  repair preview (re-insert the bound id), a broken header is `unparseable` (bytes kept, id still
  bound), a path outside the adopted scope is `out-of-scope`, a missing file is `absent` (a review
  item, never a delete).
- Contract paths may use `{p}` only when `p` is listed in the contract's `stable:` key (D29).
- A header value written as a Markdown link (`up: "[b](b.md)"`) is not a relation; observation reports
  it as `header-markdown-link` rather than dropping it silently (D32).

---------------------------------------------------------------------------------------------------------

## R. Result shapes (shared by both implementations, the kit and the corpora)

Header parse: `{"ok": true, "header": [[key, value], ...] (file order), "body": str}` or
`{"ok": false, "code": <H8 code>, "line": <line index, opener = 0; -1 for encoding/no-header/
unclosed-header>}`. Values: `["s", text]`, `["n", canonical decimal text]`, `["b", true|false]`,
`["null"]`, `["list", [value, ...]]`.

Link occurrence:
```
{"kind": "header"|"wikilink"|"embed"|"link"|"image",
 "text": T (wikilinks, header) or D (Markdown, after escapes/entities),
 "status": "resolved"|"self"|"ambiguous"|"missing"|"external",
 "target": path or null, "id": id or null,
 "candidates": sorted paths ([] unless ambiguous, or the hints of needs-path),
 "reason": null or one of no-such-name needs-path no-such-path bad-path outside-vault bad-encoding
           not-a-file symlink other-volume,
 "warnings": sorted subset of stale-link shadows-folder-scoped unmanaged-target not-enrolled
             query-ignored spelling-differs,
 "fragment": "none"|"ok"|"broken-heading"|"broken-anchor"|"ambiguous-heading"|"not-checked"}
```
`target` is the record's path for an alias match; `self` has the source path as target and the source's
id (G-L19); `id` is the target entry's `id` field, null when absent. `external` and
`missing` have `target: null` and fragment `none`.

Inventory entry: `{"path", "kind": record|unenrolled|asset|unmanaged|symlink|other-volume, "id",
"scope" ("" or folder path; registry kinds only), "aliases": [...], "headings": [[level, text], ...],
"blocks": [...]}`.
