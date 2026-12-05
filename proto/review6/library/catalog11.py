"""The PKF 0.11 type library, as data (round six, design sheet R44; names R40, ids R43, manifest R46).

What changed from 0.10 (proto/review5/library/catalog10.py), type by type the same 22 types:
- `collection` + `path` + `slug` become `folder` + `name_format`. `folder` is only where plainkeep CREATES a
  new record; nothing is claimed, placed, enforced or moved, and several types share one (`Writing`, `Agents`).
- file names are titles (`Weekly sync.md`, `2026-11-29 Weekly sync.md`, `2026-11-29.md`), not slugs;
- contracts live at `plainkeep/types/<name>.type.md` (feature configuration, written only when the types
  feature is enabled); the dotted `.type` suffix (like `.excalidraw.md`) means no bare link `[[task]]` can hit one;
- the `## Template` body section becomes an ordinary Obsidian template file, `templates/<Name> template.md`,
  named by `template: "[[templates/<Name> template]]"` (again: `[[Meeting]]` never lands on a template);
- SAFE TEMPLATES: a template's header gives a value only to `type` (and `kind: day` for the journal entry);
  every other key is present and empty (`key:` or `key: []`), and there is no `created`. So Obsidian's "Insert
  template" into an existing note can retype it, never overwrite its values (see T());
- FIRST-STATUS RULE: a record without `status` (absent, null or empty) is in its contract's first status, the
  first in `statuses` that applies to its kind (`check11.first_status`): a new task is `inbox`, an area `active`;
- `ids: required | on-reference` says whether plainkeep gives a record an id when it creates it (R43).
  NOTE: the design sheet calls this key `id`. A contract is itself a note, and `id` in a note's header is the
  note's own identity (R43: `pk_` + 20 base32), so `id: required` would read as a malformed id of the contract
  file and leave the contract no way to carry its own id. The library uses `ids` (see RESULTS.txt).
- packages and parts (`{slug}/MAIN`, `parts`, `part_of`) are gone with paths: a chapter names its manuscript
  in a typed relation `manuscript: link(manuscript)`; a skill or agent is one note (Agent Skills' folder
  layout is an export, module `interop`);
- `status: draft|active` on contracts, `stable`, `names`, `kind_fixed` stay removed.

Folder style: Title Case plural words, the way people name folders in Obsidian (`Notes`, `People`,
`Journal`), because these are the person's folders and show in the file explorer next to their own. The
lowercase names (`plainkeep/`, `templates/`) are kept for the system's own folders, so the two
read differently at a glance. A folder is a suggestion for creation only; a vault edits it freely.
"""

BUILT_IN = {"vault", "type", "hub", "member", "transition"}
RESERVED_FOLDERS = {"plainkeep", "templates", ".plainkeep", ".obsidian", ".trash", ".git"}   # configuration
CORE_KEYS = {"type", "id", "title", "kind", "status", "created", "updated", "aliases", "tags",
             "description", "author", "external_ids", "derived_from", "generated_by"}
FRESH = ["checked: date", "volatility: enum(stable, slow, medium, fast, live)"]
CONVENTIONS = {"knowledge", "evidence", "media", "action", "journal", "obsidian"}
PERIODS = ["day", "week", "month", "quarter", "year"]

STARTER = ["note", "source", "capture", "task", "project", "entry", "person"]     # plus the built-in hub
PACKS = {
    "starter": STARTER,
    "people": ["person", "organization"],
    "meetings": ["meeting", "decision"],
    "writing": ["manuscript", "chapter"],
    "invoicing": ["invoice", "organization"],
    "agents": ["prompt", "instruction", "skill", "agent", "workflow"],
    "media": ["drawing", "canvas", "dataset"],
    "tools": ["tool"],
}


def T(name, uses, folder, meaning, not_this, body, **kw):
    """One contract. `fields`: the keys its template lists, in order, after `type`. A template gives a value
    only to `type` (and `kind` for the journal entry, `values`); every other key is present and EMPTY: a bare
    `key:` (null) for a scalar, `[]` for a list. That makes "Insert template" into an existing note safe: Obsidian
    replaces a note's value only with a template value that is set (an empty string "" counts as set), keeps it
    for a null, and unions lists (round six). So applying a template can retype a note, never overwrite it."""
    d = dict(name=name, uses=uses, folder=folder, meaning=meaning, not_this=not_this, body=body, version=2,
             template=f"[[templates/{name.capitalize()} template]]", name_format=kw.pop("name_format", "{title}"),
             ids=kw.pop("ids", "on-reference"), kinds=kw.pop("kinds", []), statuses=kw.pop("statuses", []),
             required=kw.pop("required", []), properties=kw.pop("properties", []))
    values = kw.pop("values", {})
    lists = {p.split(":")[0] for p in d["properties"] if p.split(":")[1].split()[0].startswith(("list", "links"))}
    d["defaults"] = [(k, values.get(k, "[]" if k in lists else "")) for k in kw.pop("fields", [])]
    d.update(kw)
    return d


LIB = [
 T("note", ["knowledge"], "Notes",
   "A page of your own: a topic, a concept, a guide, a reference, an answer, a spec. It grows by editing and "
   "may be one line or many sections. A `claim` is the strict form: one idea, titled as a sentence, short "
   "enough to stay current, with its evidence.",
   {"source": "what someone else made", "capture": "a thought not yet worked out",
    "hub": "a page whose content is its links", "decision": "a choice with its own lifecycle",
    "manuscript": "writing you will publish or send to an audience"},
   "",
   kinds=["topic", "concept", "guide", "reference", "howto", "claim", "question", "answer", "research",
          "spec", "runbook", "policy"],
   statuses=["draft", "active", "snapshot", "superseded"],
   properties=FRESH + ["superseded_by: link(any)", "projects: links(project)", "owner: link(person)"],
   append_only=["Evidence @claim", "Reviews"], max_words=["250 @claim"],
   fields=["status"]),
 T("source", ["knowledge", "media"], "Sources",
   "Something made by someone else, kept as it was or tracked while you read it. Choose the most specific "
   "kind; correcting it later is an edit.",
   {"capture": "your own quick thought", "manuscript": "writing of your own",
    "tool": "software you use (a page about it is a source of kind product)"},
   "## Content\n\n## Highlights\n\n## Notes\n",
   kinds=["bookmark", "article", "post", "paper", "book", "image", "video", "podcast", "course", "pdf",
          "product", "recording", "email", "chat"],
   statuses=["queued", "reading", "read", "dropped"],
   required=["kind", "captured"],
   properties=["origin: url", "captured: date", "published: date", "creators: list", "file: file",
               "rating: number", "projects: links(project)", "price: number @product", "isbn: text @book",
               "doi: text @paper", "publisher: text @article,paper,book",
               "citekey: text @article,paper,book,post,video,podcast"],
   append_only=["Highlights"],
   fields=["kind", "status", "origin", "captured"]),
 T("capture", ["knowledge"], "Captures",
   "Something caught quickly, to be processed later: a thought, a voice memo, a screenshot. Processing it "
   "retypes it (into a note, a task, a source) or marks it processed; nothing moves.",
   {"note": "the worked-out idea it may become", "task": "something to do",
    "source": "something someone else made"},
   "",
   kinds=["text", "voice", "screenshot"], statuses=["inbox", "processed"],
   properties=["file: file", "projects: links(project)"],
   fields=["kind", "status"]),
 T("person", ["knowledge"], "People",
   "A person you know, work with or read.",
   {"organization": "a group of people", "member": "a device that replicates the vault (built in)"},
   "## Context\n\n## Log\n",
   properties=["organizations: links(organization)", "role: text", "relationship: list", "email: text",
               "website: url", "projects: links(project)"],
   append_only=["Log"],
   fields=["organizations", "relationship"]),
 T("organization", ["knowledge"], "Organizations",
   "A company, institution, nonprofit, community or public body. A client, vendor or employer is a "
   "relationship, never a type or a folder.",
   {"person": "one person", "project": "work you do for it"},
   "## Context\n\n## Log\n",
   kinds=["company", "institution", "nonprofit", "community", "government"],
   properties=["relationship: list", "website: url", "projects: links(project)"], append_only=["Log"],
   fields=["kind", "relationship"]),
 T("tool", ["knowledge"], "Tools",
   "Software or a service you use, evaluate or dropped, and what you know about it.",
   {"source": "a page or review about the tool", "agent": "an AI agent definition you run"},
   "## Why\n\n## How we use it\n",
   statuses=["evaluating", "using", "dropped"],
   properties=FRESH + ["website: url", "projects: links(project)"],
   fields=["status", "website"]),
 T("drawing", ["media"], "Drawings",
   "A drawing kept by the Excalidraw or tldraw plugin; links on it count as links of the record. The plugin "
   "names and places its own files (Excalidraw: `Excalidraw/Drawing <date>.excalidraw.md`); the folder here "
   "is only where plainkeep creates one.",
   {"canvas": "a board of cards and links (JSON Canvas)"},
   "## Notes\n",
   kinds=["excalidraw", "tldraw"], suffixes=["excalidraw"], properties=["projects: links(project)"],
   fields=["kind"]),
 T("canvas", ["media"], "Canvases",
   "A JSON Canvas board: the record, with its .canvas file as a twin whose file and text nodes are links.",
   {"drawing": "a freehand drawing", "dataset": "a working table or database; its twin has no links"},
   "## Notes\n",
   properties=["file: file", "projects: links(project)"]),
 T("dataset", ["media"], "Datasets",
   "A working table or database (.csv, .sqlite) kept as a twin; it changes, so it has no seal.",
   {"canvas": "a board whose twin holds links", "source": "data captured as it was, sealed"},
   "## Schema\n\n## Notes\n",
   properties=["file: file", "origin: url", "projects: links(project)"]),
 T("task", ["action"], "Tasks",
   "One thing to do.",
   {"project": "an outcome made of tasks", "capture": "something not yet decided to do"},
   "## Log\n",
   ids="required",
   statuses=["inbox", "active", "waiting", "done", "dropped"],
   properties=["projects: links(project)", "parent: link(task)", "due: date",
               "priority: enum(low, normal, high)", "repeat: text", "owner: link(person)"],
   append_only=["Log"],
   fields=["status", "due", "projects"]),
 T("project", ["action"], "Projects",
   "An outcome you commit to (`project`), a responsibility you keep (`area`: health, family, a client; never "
   "done), or a measurable target for a period (`goal`). A project names its area, or its parent project, in "
   "`projects`.",
   {"task": "one step", "organization": "who the work is for"},
   "## Outcome\n\n## Log\n",
   ids="required",
   kinds=["project", "area", "goal"],
   statuses=["idea @project,goal", "active", "paused", "done @project,goal", "dropped @project,goal",
             "archived @area"],
   properties=["projects: links(project)", "client: link(organization)", "owner: link(person)",
               "people: links(person)", "due: date @project,goal", "target: text @goal", "period: text @goal"],
   append_only=["Log"],
   fields=["kind", "status", "projects"]),
 T("entry", ["journal"], "Journal",
   "A journal entry for one period: a day, an ISO week, a month, a quarter or a year. Its name is the period "
   "(`2026-11-29`, `2026-W48`), which is also its date: the template sets no `created`, because Daily notes "
   "fills `{{date}}` with today even when it makes another day's note. The day entry is Obsidian's daily note: "
   "the journal convention reads the Daily notes folder, format and template.",
   {"meeting": "one conversation", "note": "a review written for others"},
   "## Log\n",
   name_format="{period}",
   kinds=PERIODS, required=["kind"], append_only=["Log"],
   fields=["kind"], values={"kind": "day"}),
 T("meeting", ["action"], "Meetings",
   "A conversation that is planned or happened, often with its recording as a twin.",
   {"entry": "your day", "decision": "a choice the meeting made (link it from ## Decisions)"},
   "## Agenda\n\n## Notes\n\n## Decisions\n\n## Actions\n",
   name_format="{date} {title}",
   statuses=["scheduled", "held", "cancelled"], required=["start"],
   properties=["start: datetime", "people: links(person)", "organizations: links(organization)",
               "projects: links(project)", "file: file"],
   fields=["status", "start", "people", "projects"]),
 T("decision", ["action"], "Decisions",
   "A choice and its reasons. Once accepted, ## Decision is not rewritten: a change is a new decision that "
   "supersedes it.",
   {"note": "something true about the world, or a spec a decision may change"},
   "## Context\n\n## Options\n\n## Decision\n\n## Consequences\n\n## Log\n",
   ids="required",
   statuses=["proposed", "accepted", "rejected", "superseded"],
   properties=["decided: date", "people: links(person)", "projects: links(project)",
               "superseded_by: link(any)"],
   append_only=["Log"], frozen=["## Decision"], frozen_from="accepted",
   fields=["status", "decided", "projects"]),
 T("manuscript", ["action"], "Writing",
   "Writing of your own for an audience: a book, paper, essay, post, newsletter, talk, proposal or letter. "
   "Its chapters are records that name it in `manuscript`. `published` means released to its audience.",
   {"note": "a page you maintain or keep for reference", "source": "writing by someone else",
    "chapter": "one part of it"},
   "## Brief\n\n## Draft\n",
   kinds=["book", "paper", "article", "essay", "post", "newsletter", "talk", "proposal", "letter"],
   statuses=["idea", "drafting", "revising", "final", "published"],
   properties=["projects: links(project)", "client: link(organization)", "due: date", "published: date",
               "published_url: url"],
   fields=["kind", "status"]),
 T("chapter", ["action"], "Writing",
   "A part of a manuscript, in reading order. It names its manuscript in `manuscript`; it shares the "
   "manuscript's folder by default.",
   {"manuscript": "the whole work"},
   "",
   kinds=["chapter", "scene", "appendix", "front", "back"], statuses=["drafting", "revising", "final"],
   required=["manuscript"],
   properties=["manuscript: link(manuscript)", "order: number"],
   fields=["kind", "status", "manuscript", "order"]),
 T("invoice", ["action"], "Invoices",
   "A bill you issue, named by its number. A person issues it; once issued its lines, amounts and parties "
   "are not edited, and a correction is a credit note. Amounts are exact decimals in the invoice currency.",
   {"project": "the work billed", "note": "a contract or a quote (kind reference), or a vault type `quote`"},
   "## Lines\n\n| Item | Quantity | Price | Amount |\n|---|---|---|---|\n\n## Log\n",
   name_format="{number}", ids="required",
   kinds=["invoice", "credit-note"], statuses=["draft", "issued", "paid", "void"],
   required=["number", "client", "currency"],
   properties=["number: text", "client: link(organization)", "projects: links(project)", "issued: date",
               "due: date", "paid: date", "currency: text", "total: number", "tax: number",
               "corrects: link(invoice) @credit-note"],
   append_only=["Log"], unique=["number"],
   frozen=["## Lines", "number", "client", "currency", "issued", "total", "tax"], frozen_from="issued",
   fields=["kind", "status", "number", "client", "currency", "issued", "due", "total", "tax"]),
 T("workflow", ["action"], "Agents",
   "A scheduled sequence of steps the engine runs.",
   {"task": "one thing a person does", "prompt": "a text an agent is given"},
   "## Steps\n",
   ids="required",
   statuses=["active", "paused"], properties=["schedule: text", "steps: list"],
   fields=["status", "schedule", "steps"]),
 T("prompt", [], "Agents",
   "A reusable text you give a model for one job, with named inputs (a slash command, a .prompt.md).",
   {"instruction": "a rule an agent always follows in a scope", "skill": "a packaged capability with files"},
   "Prompt text with {inputs}.\n",
   properties=["inputs: list"], fields=["inputs"]),
 T("skill", [], "Agents",
   "A capability an agent loads on demand (Agent Skills). The note is the SKILL.md text; exporting it as a "
   "`<name>/SKILL.md` folder with scripts is module `interop`.",
   {"prompt": "one text for one job", "agent": "who does the work"},
   "## When to use\n\n## Steps\n",
   statuses=["draft", "stable"], fields=["status"]),
 T("agent", [], "Agents",
   "An agent definition: its role, model, tools and instructions (a subagent file).",
   {"tool": "software you use", "skill": "a capability an agent loads"},
   "## Role\n\n## How it works\n",
   statuses=["draft", "stable"], properties=["model: text", "tools: list"],
   fields=["status", "model", "tools"]),
 T("instruction", [], "Agents",
   "A standing rule an agent follows whenever it works in a scope (AGENTS.md, CLAUDE.md rules).",
   {"prompt": "a text given for one job", "note": "a policy written for people (kind policy)"},
   "Rules.\n",
   properties=["applies_to: list"], fields=["applies_to"]),
]

BY = {t["name"]: t for t in LIB}

# datatype -> Obsidian property type (.obsidian/types.json), so the shared vocabulary is also Obsidian's
OBSIDIAN_TYPE = {"text": "text", "number": "number", "boolean": "checkbox", "date": "date",
                 "datetime": "datetime", "url": "text", "file": "text", "list": "multitext",
                 "enum": "text", "link": "text", "links": "multitext"}
CORE_OBSIDIAN = {"created": "date", "updated": "date", "aliases": "aliases", "tags": "tags", "type": "text",
                 "id": "text", "status": "text", "kind": "text"}
