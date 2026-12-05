"""The PKF 0.10 type library, as data (round five, R30-R32).

What changed from 0.9 (proto/library/catalog.py):
- types are a catalogue, not profiles: each entry names the conventions it uses (`uses`) and its packs;
- `note` is the one page type and absorbs `doc`; the atomic claim is the kind `claim`;
- `kind_fixed` and the `{kind}` placeholder are gone: `source` lives at {created:yyyy}/{slug};
- generic contract keys replace per-type prose: `slug` (naming template), `frozen` + `frozen_from`
  (what a status locks), `unique` (vault-unique when present); statuses and required take `@kind` scopes;
- areas: `projects: links(project)` on project, person and organization.
"""

BUILT_IN = {"vault", "type", "hub", "member", "transition"}
BUILT_IN_FOLDERS = {"types", "attachments", "plainkeep", "members", "transitions", "modules", "log"}
CORE_KEYS = {"type", "id", "title", "kind", "status", "created", "updated", "aliases", "tags",
             "description", "author", "external_ids", "derived_from", "generated_by"}
FRESH = ["checked: date", "volatility: enum(stable, slow, medium, fast, live)"]
CONVENTIONS = {"knowledge", "evidence", "media", "action", "obsidian"}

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


def T(name, uses, collection, path, meaning, not_this, template, **kw):
    return dict(name=name, uses=uses, collection=collection, path=path, meaning=meaning,
                not_this=not_this, template=template, version=1, kinds=kw.pop("kinds", []),
                statuses=kw.pop("statuses", []), required=kw.pop("required", ["title"]),
                properties=kw.pop("properties", []), **kw)


LIB = [
 T("note", ["knowledge"], "notes", "{slug}",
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
   append_only=["Evidence @claim", "Reviews"], max_words=["250 @claim"]),
 T("source", ["knowledge", "media"], "sources", "{created:yyyy}/{slug}",
   "Something made by someone else, kept as it was or tracked while you read it. Choose the most specific "
   "kind; correcting it later never moves the file.",
   {"capture": "your own quick thought", "manuscript": "writing of your own",
    "tool": "software you use (a page about it is a source of kind product)"},
   "## Content\n\n## Highlights\n\n## Notes",
   kinds=["bookmark", "article", "post", "paper", "book", "image", "video", "podcast", "course", "pdf",
          "product", "recording", "email", "chat"],
   statuses=["queued", "reading", "read", "dropped"],
   required=["title", "kind", "captured"],
   properties=["origin: url", "captured: date", "published: date", "creators: list", "file: file",
               "rating: number", "projects: links(project)", "price: number @product", "isbn: text @book",
               "doi: text @paper", "publisher: text @article,paper,book",
               "citekey: text @article,paper,book,post,video,podcast"],
   append_only=["Highlights"]),
 T("capture", ["knowledge"], "captures", "{created:yyyy}/{slug}",
   "Something caught quickly, to be processed later: a thought, a voice memo, a screenshot. Processing it "
   "retypes it (into a note, a task, a source) or marks it processed.",
   {"note": "the worked-out idea it may become", "task": "something to do",
    "source": "something someone else made"},
   "Text.",
   kinds=["text", "voice", "screenshot"], statuses=["inbox", "processed"],
   properties=["file: file", "projects: links(project)"]),
 T("person", ["knowledge"], "people", "{slug}",
   "A person you know, work with or read.",
   {"organization": "a group of people", "member": "a device that replicates the vault (built in)"},
   "## Context\n\n## Log",
   properties=["organizations: links(organization)", "role: text", "relationship: list", "email: text",
               "website: url", "projects: links(project)"],
   append_only=["Log"]),
 T("organization", ["knowledge"], "organizations", "{slug}",
   "A company, institution, nonprofit, community or public body. A client, vendor or employer is a "
   "relationship, never a type or a folder.",
   {"person": "one person", "project": "work you do for it"},
   "## Context\n\n## Log",
   kinds=["company", "institution", "nonprofit", "community", "government"],
   properties=["relationship: list", "website: url", "projects: links(project)"], append_only=["Log"]),
 T("tool", ["knowledge"], "tools", "{slug}",
   "Software or a service you use, evaluate or dropped, and what you know about it.",
   {"source": "a page or review about the tool", "agent": "an AI agent definition you run"},
   "## Why\n\n## How we use it",
   statuses=["evaluating", "using", "dropped"],
   properties=FRESH + ["website: url", "projects: links(project)"]),
 T("drawing", ["media"], "drawings", "{slug}",
   "A drawing kept by the Excalidraw or tldraw plugin; links on it count as links of the record.",
   {"canvas": "a board of cards and links (JSON Canvas)"},
   "## Notes",
   kinds=["excalidraw", "tldraw"], suffixes=["excalidraw"], properties=["projects: links(project)"]),
 T("canvas", ["media"], "canvases", "{slug}",
   "A JSON Canvas board: the record, with its .canvas file as a twin whose file and text nodes are links.",
   {"drawing": "a freehand drawing", "dataset": "a working table or database; its twin has no links"},
   "## Notes",
   properties=["file: file", "projects: links(project)"]),
 T("dataset", ["media"], "datasets", "{slug}",
   "A working table or database (.csv, .sqlite) kept as a twin; it changes, so it has no seal.",
   {"canvas": "a board whose twin holds links", "source": "data captured as it was, sealed"},
   "## Schema\n\n## Notes",
   properties=["file: file", "origin: url", "projects: links(project)"]),
 T("task", ["action"], "tasks", "{created:yyyy}/{slug}",
   "One thing to do.",
   {"project": "an outcome made of tasks", "capture": "something not yet decided to do"},
   "## Log",
   statuses=["inbox", "active", "waiting", "done", "dropped"],
   properties=["projects: links(project)", "parent: link(task)", "due: date",
               "priority: enum(low, normal, high)", "repeat: text", "owner: link(person)"],
   append_only=["Log"]),
 T("project", ["action"], "projects", "{slug}",
   "An outcome you commit to (`project`), a responsibility you keep (`area`: health, family, a client; never "
   "done), or a measurable target for a period (`goal`). A project names its area, or its parent project, in "
   "`projects`.",
   {"task": "one step", "organization": "who the work is for"},
   "## Outcome\n\n## Log",
   kinds=["project", "area", "goal"],
   statuses=["idea @project,goal", "active", "paused", "done @project,goal", "dropped @project,goal",
             "archived @area"],
   properties=["projects: links(project)", "client: link(organization)", "owner: link(person)",
               "people: links(person)", "due: date @project,goal", "target: text @goal", "period: text @goal"],
   append_only=["Log"]),
 T("entry", ["action"], "journal", "{created:yyyy}/{slug}",
   "A journal entry for one period: a day, an ISO week, a month, a quarter or a year. Its name is the period "
   "and its `created` is the period's first day.",
   {"meeting": "one conversation", "note": "a review written for others"},
   "## Log",
   kinds=["day", "week", "month", "quarter", "year"], required=["kind"], append_only=["Log"],
   slug="{period}"),
 T("meeting", ["action"], "meetings", "{created:yyyy}/{slug}",
   "A conversation that is planned or happened, often with its recording as a twin.",
   {"entry": "your day", "decision": "a choice the meeting made (link it from ## Decisions)"},
   "## Agenda\n\n## Notes\n\n## Decisions\n\n## Actions",
   statuses=["scheduled", "held", "cancelled"], required=["title", "start"],
   properties=["start: datetime", "people: links(person)", "organizations: links(organization)",
               "projects: links(project)", "file: file"],
   slug="{start:date}-{title}"),
 T("decision", ["action"], "decisions", "{slug}",
   "A choice and its reasons. Once accepted, ## Decision is not rewritten: a change is a new decision that "
   "supersedes it.",
   {"note": "something true about the world, or a spec a decision may change"},
   "## Context\n\n## Options\n\n## Decision\n\n## Consequences\n\n## Log",
   statuses=["proposed", "accepted", "rejected", "superseded"],
   properties=["decided: date", "people: links(person)", "projects: links(project)",
               "superseded_by: link(any)"],
   append_only=["Log"], frozen=["## Decision"], frozen_from="accepted"),
 T("manuscript", ["action"], "manuscripts", "{slug}/MAIN",
   "Writing of your own for an audience: a book, paper, essay, post, newsletter, talk, proposal or letter. "
   "A package: chapters, figures and drafts live in its folder. `published` means released to its audience.",
   {"note": "a page you maintain or keep for reference", "source": "writing by someone else"},
   "## Brief\n\n## Draft",
   kinds=["book", "paper", "article", "essay", "post", "newsletter", "talk", "proposal", "letter"],
   statuses=["idea", "drafting", "revising", "final", "published"], parts=["chapter"],
   properties=["projects: links(project)", "client: link(organization)", "due: date", "published: date",
               "published_url: url"]),
 T("chapter", ["action"], "chapters", "{slug}",
   "A part of a manuscript, in reading order. Only ever inside a manuscript's folder.",
   {"manuscript": "the whole work"},
   "Text.",
   kinds=["chapter", "scene", "appendix", "front", "back"], statuses=["drafting", "revising", "final"],
   properties=["order: number"], part_of=["manuscript"]),
 T("invoice", ["action"], "invoices", "{created:yyyy}/{slug}",
   "A bill you issue. A person issues it; once issued its lines, amounts and parties are not edited, and a "
   "correction is a credit note. Amounts are exact decimals in the invoice currency.",
   {"project": "the work billed", "note": "a contract or a quote (kind reference), or a vault type `quote`"},
   "## Lines\n\n| Item | Quantity | Price | Amount |\n|---|---|---|---|\n\n## Log",
   kinds=["invoice", "credit-note"], statuses=["draft", "issued", "paid", "void"],
   required=["title", "client", "currency"],
   properties=["number: text", "client: link(organization)", "projects: links(project)", "issued: date",
               "due: date", "paid: date", "currency: text", "total: number", "tax: number",
               "corrects: link(invoice) @credit-note"],
   append_only=["Log"], unique=["number"],
   frozen=["## Lines", "number", "client", "currency", "issued", "total", "tax"], frozen_from="issued"),
 T("workflow", ["action"], "workflows", "{slug}",
   "A scheduled sequence of steps the engine runs.",
   {"task": "one thing a person does", "prompt": "a text an agent is given"},
   "## Steps",
   statuses=["active", "paused"], properties=["schedule: text", "steps: list"]),
 T("prompt", [], "prompts", "{slug}",
   "A reusable text you give a model for one job, with named inputs (a slash command, a .prompt.md).",
   {"instruction": "a rule an agent always follows in a scope", "skill": "a packaged capability with files"},
   "Prompt text with {inputs}.",
   properties=["inputs: list"]),
 T("skill", [], "skills", "{slug}/SKILL",
   "A packaged capability an agent loads on demand: SKILL.md plus scripts and references (Agent Skills).",
   {"prompt": "one text for one job", "agent": "who does the work"},
   "## When to use\n\n## Steps",
   statuses=["draft", "stable"]),
 T("agent", [], "agents", "{slug}/AGENT",
   "An agent definition: its role, model, tools and instructions (a subagent file).",
   {"tool": "software you use", "skill": "a capability an agent loads"},
   "## Role\n\n## How it works",
   statuses=["draft", "stable"], properties=["model: text", "tools: list"]),
 T("instruction", [], "instructions", "{slug}",
   "A standing rule an agent follows whenever it works in a scope (AGENTS.md, CLAUDE.md rules).",
   {"prompt": "a text given for one job", "note": "a policy written for people (kind policy)"},
   "Rules.",
   properties=["applies_to: list"]),
]

BY = {t["name"]: t for t in LIB}
