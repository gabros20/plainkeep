"""The type library as PKF 0.9 first published it (27 Nov 2026), from the spec's Appendix, §8.1, §17–§19
and Page 22's types table, folder explorer and examples. Properties are only those the documents give.
`used_as_package_in_examples`, `examples_reference` and `extra_keys` record what the documents do with a
type outside its contract, so the checker can see it."""

def O(name, collection, path, kinds=(), statuses=(), properties=(), **kw):
    return dict(name=name, collection=collection, path=path, kinds=list(kinds), statuses=list(statuses),
                properties=list(properties), meaning=kw.pop("meaning", ""), not_this=kw.pop("not_this", {}),
                template=kw.pop("template", ""), **kw)

LIB = [
 O("note", "notes", "{slug}", ["concept", "fact", "trend", "howto", "question"],
   ["draft", "active", "contested", "superseded"],
   ["checked: date", "volatility: enum(stable, slow, medium, fast, live)", "superseded_by: link(note)"],
   meaning="One idea, titled as a sentence.", template="Current text, Evidence, Related, Reviews"),
 O("report", "reports", "{slug}", ["research", "analysis", "runbook", "answer", "reference", "log"],
   ["draft", "active", "snapshot", "superseded"], ["superseded_by: link(report)"],
   meaning="Long documents kept whole."),
 O("hub", "hubs", "{slug}", ["home", "collection", "topic", "space"], meaning="A page whose job is to link."),
 O("source", "sources", "{kind}/{created:yyyy}/{slug}",
   ["bookmark", "article", "post", "image", "video", "pdf", "product", "recording"], [],
   ["origin: url", "captured: date", "file: file", "price: number @product", "projects: links(project)"],
   kind_fixed=True, meaning="Something captured as it was."),
 O("capture", "captures", "{created:yyyy}/{slug}", ["text", "voice", "screenshot"]),
 O("person", "people", "{slug}", properties=["company: link(company)"]),
 O("company", "companies", "{slug}", properties=["relationship: text"]),
 O("book", "books", "{slug}", properties=["author: text", "rating: number"],
   used_as_package_in_examples=["books/my-novel/MAIN.md with members: chapter (Page 22)"]),
 O("tool", "tools", "{slug}", statuses=["evaluating", "using", "dropped"]),
 O("drawing", "drawings", "{slug}", ["excalidraw", "tldraw"]),
 O("canvas", "canvases", "{slug}"),
 O("dataset", "datasets", "{slug}"),
 O("meeting", "meetings", "{created:yyyy}/{slug}"),
 O("task", "tasks", "{created:yyyy}/{slug}", [], ["inbox", "active", "waiting", "done", "dropped"],
   ["projects: links(project)", "parent: link(task)", "due: date", "priority: enum(low, normal, high)",
    "repeat: text"], meaning="One thing to do.", examples_reference=["doc"]),
 O("project", "projects", "{slug}", ["project", "area"], ["idea", "active", "paused", "done"]),
 O("entry", "journal", "{created:yyyy}/{created:mm}/{created:date}", ["day", "week"]),
 O("workflow", "workflows", "{slug}", statuses=["active", "paused"],
   properties=["schedule: text", "steps: list"]),
 O("prompt", "prompts", "{slug}"),
 O("skill", "skills", "{slug}/SKILL", statuses=["draft", "stable"]),
 O("agent", "agents", "{slug}/AGENT"),
 O("instruction", "instructions", "{slug}"),
]
# §8.4 names the package key `members`, the word the built-in `member` type and plainkeep/members/ use.
for t in LIB:
    if t["name"] == "book":
        t["extra_keys"] = ["members"]
