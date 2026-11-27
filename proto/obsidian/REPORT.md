# Real Obsidian compatibility test (core design §9 oracle, format 0.3)

Run 2026-11-26 in Obsidian 1.14.4 (installer build), macOS, by a computer-use agent, with a test vault and an
isolated profile. Written up by the main session from the agent's findings and the files in `results/`. The agent's
own write of this file was refused by the harness.

## Setup

- `make_vault.py` builds the test vault at `<scratchpad>/obsidian-oracle-vault`. It contains:
  - records with canonical PKF headers;
  - duplicate basenames;
  - every link form;
  - a canvas, an Excalidraw drawing, a `.base` file, `_open/`, `.pk/` and `vault.sqlite`.
- `pk-oracle/` is a plain-JS plugin that dumps metadataCache data into `.pk/oracle/`. `jobs/*.js` are the scripted
  cases, run through the plugin or `obsidian-cli eval`.
- `check.py` re-derives every verdict into `results/check.json`; there are 13 DIFFERS. `graphcmp.py` compares
  Obsidian's link graph with `proto/media/pkmedia.py`.
- The Obsidian profile is isolated: `--user-data-dir=<scratchpad>/obsidian-userdata`. The user's own `obsidian.json` was
  not touched (diffed identical to a backup). To reopen it:
  `/Applications/Obsidian.app/Contents/MacOS/Obsidian --user-data-dir=<scratchpad>/obsidian-userdata`, then choose
  "Trust author and enable plugins".
- Excalidraw 2.29.4 was installed from its GitHub release.

## Results

| # | Case | Spec expectation | Obsidian behaviour | Verdict |
|---|---|---|---|---|
| 1 | Header typing | Dates are strings; decimals are exact | See below | big integer DIFFERS, rest matches |
| 2 | Re-serialising | The content hash does not depend on formatting | See below | formatting matches, values DIFFER |
| 3 | Links | Identical graph; aliases keep old links resolving | Obsidian has 51 resolved edges and 8 unresolved; pkmedia has 50 and 6. See below | DIFFERS |
| 4 | Canvas | Canvas links count; unknown keys survive | See below | matches; bytes not stable |
| 5 | Excalidraw | PKF keys are kept | See below | matches, with caveats |
| 6 | Bases | Result sets are comparable | See below | DIFFERS |
| 7 | Rename | All links are rewritten | See below | DIFFERS |
| 8 | Live editor | No text is lost | See below | `process` OK, others DIFFER |
| 9 | Folders | `.pk` is not indexed; `_open` is visible | `.pk/` is not indexed. `_open/` is fully indexed and shown. `vault.sqlite` is harmless and is listed in the explorer as "vault SQLITE" | matches |

**Case 1, header typing.**
- Dates and datetimes arrive as strings, and frontmatter links count in resolvedLinks and backlinks.
- `n: 12345678901234567890` arrives as the number 12345678901234567000.
- The Properties panel shows the `Z` datetime as text and the price as `12,5` (screenshot
  `results/case1-properties-panel.png`).

**Case 2, re-serialising.** Every write path rewrites the whole header: `processFrontMatter`, a Properties UI edit, a Bases
cell edit and a rename.
- Lists become block lists, `12.50` becomes `12.5`, `"yes"` becomes a bare `yes`, and comments are dropped.
- The strict codec accepted all 6 rewritten files, and the hash did not change for formatting-only rewrites.
- Values do change: big integers and long decimals lose digits.

**Case 3, links.** The differences from pkmedia:
- `[[old-zeta]]` (an alias) is unresolved in Obsidian.
- Markdown links `[md](note-a.md)` count in Obsidian.
- Duplicate basenames resolve by folder in Obsidian, where pkmedia picks one arbitrarily.
- `[[note-a#Nope]]`, a missing heading, still counts as a backlink of note-a.

**Case 4, Canvas.**
- File nodes and links inside text nodes are counted as backlinks; the pane screenshot shows `board.canvas` under
  Linked mentions.
- Unknown `pk` keys, at node level and at the top level, survive a node move in the GUI.
- The file is reformatted and the group node is moved first.

**Case 5, Excalidraw.**
- The header is byte-identical after the save, and our own `## Notes`, `^anchor` and seal survive.
- The save adds `# Excalidraw Data`, compresses the scene and drops the final newline.
- Links in text elements are written as plain Markdown under `## Text Elements` and count as links.

**Case 6, Bases.**
- Filters are correct.
- `_open/` rows appear in results.
- Sorting by `n` is wrong beyond 2^53.
- A `Z` datetime is text in the table and is shifted to local time by `base:query`.

**Case 7, rename.**
- Rename updates bodies, Markdown links, frontmatter links, canvas nodes and Excalidraw `## Text Elements`.
- It does **not** update `.base` files.
- It re-serialises the header of every referencing record, so renaming note-a corrupted `n` in unrelated records.

**Case 8, live editor.**
- `vault.process` merged with unsaved editor text 4 of 4 times.
- `vault.modify` after a stale read overwrote the user's text once the editor had flushed (2.6 s).
- An external write lost a race with a dirty editor in 1 of 5 early attempts and merged 4 of 4 times in the controlled run.

## What the format and engine must change

1. **Big numbers** (format §5, §6.1, §7). Numbers beyond 2^53 and decimals beyond double precision are silently
   corrupted by any Obsidian write, including a rename of a linked file. Such values must be quoted strings; lint
   refuses unquoted ones. Quoted digit strings survive.
2. **Canonical form** (format §7, core §4.5). Obsidian rewrites headers on rename and on Properties or Bases edits. The
   watcher treats "hash equal, bytes different" as a no-op, and never rewrites the file just to restore canonical bytes.
3. **YAML claim** (format §6.1). Obsidian writes `yes: yes` for the string "yes". Readers must keep accepting bare
   `yes`/`no`/`on`/`off` as strings, and the claim "every YAML reader agrees" must be reworded.
4. **Aliases** (format §10.3). `[[old-slug]]` stays unresolved in Obsidian. On rename the engine rewrites links, as
   Obsidian does, including in `.base` files and the Excalidraw scene. Aliases are only a fallback for links that come
   from outside.
5. **Links** (format §10.1, §10.2). Markdown links to `.md` files count in Obsidian, so the engine resolves them too.
   Duplicate basenames resolve by Obsidian's folder rule, which the spec must state exactly, and the lint warns about
   them.
6. **`_open/`** (core §9). Its files appear in Bases, search and the graph. Checkout files carry no `type`, and the
   portable Bases subset excludes `_open`.
7. **Canvas** (format §11). Hash and merge canvases on parsed JSON keyed by node id, never on bytes.
8. **Excalidraw** (format §11, §16). Tolerate the added `# Excalidraw Data` heading, which ends the preceding
   section; a missing final newline; and compressed scenes. Links are read from `## Text Elements`.
9. **Writes** (core §9). Use `Vault.process` only; never `vault.modify` with an earlier read. External writes keep the
   §4.5 "possible revert" flag.
10. **Bases subset** (format §15). Portable values are strings, numbers within 2^53 and bare dates. Datetimes are
    stored as text and are not compared as times.

## The Obsidian CLI as the oracle

- **Enabling it.** Settings → General → Advanced → "Command line interface" stores `"cli": true` in the profile's
  `obsidian.json`. Until it is on, every command prints "Command line interface is not enabled". The app must be
  running.
- **Binary.** `/Applications/Obsidian.app/Contents/MacOS/obsidian-cli <command> key=value`.
- **Commands used** (the full list is in `results/cli/help.txt`):
  - links and graph: `backlinks path= format=json [counts]`, `links path=`, `unresolved verbose format=json`,
    `orphans total`;
  - metadata: `properties path= format=json`, `property:read`, `tags`;
  - files and search: `files`, `folders`, `search query=`;
  - Bases: `base:query path= view= format=json`;
  - control: `open path=`, `command id=`, `plugin:reload id=`, `eval code=`.
- **What it covers.**
  - `eval` runs arbitrary JS and awaits promises. It reaches resolvedLinks, unresolvedLinks, frontmatter,
    `processFrontMatter` and `vault.process`, so a separate oracle plugin is optional in CI.
  - `base:query` returns Obsidian's own result sets and row order as JSON, display-formatted (numbers through a JS
    double, datetimes in local time).

## Not run or limited

- **Live-editor race.** It was not driven by real keystrokes, because the 2 s save debounce is shorter than a tool
  round trip. Unsaved text was made through the editor's transaction API, the same CodeMirror path that typing uses.
- **Excalidraw scene after a rename.** The compressed scene was not decompressed, so it is unverified whether its text
  is updated. The body and `## Text Elements` were.
- **Not tried:**
  - the CLI with two Obsidian instances at once;
  - Linux and Windows;
  - mobile;
  - the CLI commands `create`, `append`, `move`, `rename`, `property:set`, `dev:*` and `history:*`.
- **Obsidian version.** A 1.15.1 build is staged in the user's own profile; this run used the installer's 1.14.4.
