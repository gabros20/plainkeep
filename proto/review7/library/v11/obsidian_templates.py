"""Round six: do Obsidian's own core Templates and Daily notes plugins make typed PKF 0.11 records, with no
plainkeep plugin? Real Obsidian 1.15.1 in an isolated profile, driven over CDP (proto/real/obsidian-mac/cdp.py).

    PYTHONDONTWRITEBYTECODE=1 python3 obsidian_templates.py            # build, launch, run, kill
    PYTHONDONTWRITEBYTECODE=1 python3 obsidian_templates.py --build    # only build the vault and profile

Everything lives under the scratch dir; the user's own vaults and profile are never touched. Results go to
results/obsidian-1.15.1.json beside this file; the summary is in RESULTS.txt.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "real" / "obsidian-mac"))
import catalog11 as C  # noqa: E402
import check11 as K  # noqa: E402

SCRATCH = Path("/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/"
               "a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/r6-library")
BASE = SCRATCH / "obsidian"
VAULT = BASE / "vault"
USERDATA = BASE / "userdata"
PORT = 9562
VAULT_ID = "6b1a7e5c0ffee011"
ASAR = Path("/Users/tamas/Library/Application Support/obsidian/obsidian-1.15.1.asar")
APP = "/Applications/Obsidian.app/Contents/MacOS/Obsidian"
OUT = HERE / "results" / "obsidian-1.15.1.json"

EXISTING = """---
id: pk_existing00000000001
status: held
tags: [alpha, beta]
# a comment line
people:
  - "[[Anna]]"
custom: keep me
start: 2026-11-20T09:00
---
Existing body line.
"""

PROBE = """---
type: probe
probe_title: "{{title}}"
probe_date: "{{date}}"
probe_time: "{{time}}"
probe_fmt: "{{date:dddd D MMMM YYYY}}"
---
Title {{title}} on {{date}} at {{time}}; {{date:YYYY-MM-DD}} {{time:HH:mm:ss}} {{ title }} {{unknown}}
"""


MERGE_A = """---
type: probe
tags: [gamma]
people:
  - "[[Bob]]"
number:
status: ""
custom2: x
---
Merged body.
"""
MERGE_B = "---\ntype: x\n---\n"
MERGES = {
    "Merge lists.md": '---\ntype: meeting\n# comment\ntags: [alpha]\npeople:\n  - "[[Anna]]"\nnumber: "2026-014"\nstatus: held\n---\nLine one\nLine two\n',
    "Merge no header.md": "Line one\nLine two\n",
    "Merge duplicate keys.md": "---\na: 1\na: 2\n---\nLine one\n",
    "Merge values.md": ('---\ncode: "0012"\nbig: "12345678901234567890"\nbignum: 12345678901234567890\nflag: "yes"\n'
                        'when: 2026-11-27\nprice: 12.50\ndate created: 2026-01-01\nempty:\nquoted: "a: b"\n'
                        'link: "[[Anna]]"\nlst: ["[[A]]", b]\nnum: 1e3\n---\nBody\n'),
    "Merge source mode.md": "---\nstatus: held\ncustom: keep\n---\nBody line\n",
}


EXISTING_TASK = '---\nid: pk_existingtask000001\nstatus: waiting\ndue: 2026-12-01\nprojects:\n  - "[[Home]]"\n---\nOld task body.\n'
LINKS = "See [[Meeting]] and [[Task]] and [[task]] and [[templates/Meeting template]].\n"


def w(rel, text):
    p = VAULT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="")
    return p


def build():
    if BASE.exists():
        subprocess.run(["trash", str(BASE)], check=True)
    VAULT.mkdir(parents=True)
    K.write_library(C.LIB, VAULT)
    w("plainkeep/vault.md", "---\ntype: vault\nformat: pkf/0.11\nfeatures: [types]\ntemplates: templates\n---\n")
    w("templates/Probe.md", PROBE)
    w("templates/Merge A.md", MERGE_A)
    w("templates/Merge B.md", MERGE_B)
    for k, v in MERGES.items():
        w(k, v)
    w("Existing props.md", EXISTING)
    w("Existing task.md", EXISTING_TASK)
    w("Links.md", LINKS)                # no `Meeting.md` / `Task.md` yet: case (d) writes Meeting.md later
    w("Meetings.base", 'filters:\n  and:\n    - type == "meeting"\nviews:\n  - type: table\n    name: All\n'
      "    order:\n      - file.name\n      - status\n      - start\n")
    ob = VAULT / ".obsidian"
    ob.mkdir()
    (ob / "app.json").write_text(json.dumps({"alwaysUpdateLinks": True, "promptDelete": False}, indent=2))
    (ob / "core-plugins.json").write_text(json.dumps({k: True for k in
        ["file-explorer", "global-search", "switcher", "graph", "backlink", "outgoing-link", "tag-pane",
         "properties", "page-preview", "daily-notes", "templates", "command-palette", "editor-status", "bases",
         "file-recovery"]}, indent=2))
    (ob / "templates.json").write_text(json.dumps({"folder": "templates"}))
    (ob / "daily-notes.json").write_text(json.dumps({"folder": C.BY["entry"]["folder"], "format": "YYYY-MM-DD",
                                                     "template": "templates/Entry template"}))
    (ob / "types.json").write_text(json.dumps(K.obsidian_types(C.LIB), indent=2))
    USERDATA.mkdir(parents=True)
    (USERDATA / "obsidian.json").write_text(json.dumps(
        {"vaults": {VAULT_ID: {"path": str(VAULT), "ts": int(time.time() * 1000), "open": True}},
         "updateDisabled": True}))
    shutil.copy2(ASAR, USERDATA / ASAR.name)
    return VAULT


def snapshot():
    return {str(p.relative_to(VAULT)): p.read_bytes() for p in VAULT.rglob("*")
            if p.is_file() and ".obsidian" not in p.parts}


# ====================================================================== driving the real app
RES = {"app": None, "drive": {}, "cases": {}}
LINES = []
OK = [True]


def expect(cond, msg):
    line = ("PASS " if cond else "FAIL ") + msg
    print(line); LINES.append(line)
    OK[0] &= bool(cond)


class Run:
    def __init__(self, o):
        self.o = o

    def sleep(self, ms):
        self.o.js(f"await new Promise(r => setTimeout(r, {ms})); return 1")

    def read(self, path):
        return self.o.js(f"return await app.vault.adapter.read({json.dumps(path)})")

    def fm(self, path):
        return self.o.js(f"const f = app.vault.getAbstractFileByPath({json.dumps(path)}); "
                         "return f && app.metadataCache.getFileCache(f)?.frontmatter || null")

    def active(self):
        return self.o.js("const f = app.workspace.getActiveFile(); return f && f.path")

    def suggestions(self):
        return self.o.js("return [...document.querySelectorAll('.suggestion-item')].map(e => e.innerText.replace(/\\n/g, ' | ')"
                         " + (e.classList.contains('mod-downranked') ? ' [down]' : ''))")

    def notices(self):
        return self.o.js("return [...document.querySelectorAll('.notice')].map(e => e.innerText)")

    def palette(self, command):
        """Cmd+P, type the command's name, Enter: real key events into the command palette."""
        self.o.key("p", modifiers=4); self.sleep(500)
        self.o.type(command); self.sleep(400)
        hits = self.suggestions()
        self.o.key("\n"); self.sleep(700)
        return hits

    def new_note(self, title):
        """Cmd+N (core 'Create new note'), type the title into the inline title, Enter."""
        self.o.key("n", modifiers=4); self.sleep(800)
        self.o.type(title); self.o.key("\n"); self.sleep(900)
        return self.active()

    def open(self, name):
        """Cmd+O (quick switcher), type, Enter."""
        self.o.key("o", modifiers=4); self.sleep(500)
        self.o.type(name); self.sleep(500)
        self.o.key("\n"); self.sleep(1000)

    def insert_template(self, template):
        """Palette 'Templates: Insert template', then type the template's name into the core suggester, Enter."""
        self.palette("Insert template")
        listed = self.suggestions()                # every template the core suggester offers
        self.o.type(template); self.sleep(400)
        self.o.key("\n"); self.sleep(2800)        # the editor saves about two seconds after a change
        return listed

    def cursor(self, line, ch):
        self.o.js(f"const e = app.workspace.activeEditor.editor; e.focus(); e.setCursor({{line: {line}, ch: {ch}}}); return 1")


def run():
    from cdp import Obs
    import datetime as dt
    build()
    before = snapshot()
    log = open(BASE / "obsidian.log", "w")
    proc = subprocess.Popen([APP, f"--user-data-dir={USERDATA}", f"--remote-debugging-port={PORT}"],
                            stdout=log, stderr=log, start_new_session=True)
    try:
        time.sleep(4)
        o = Obs(PORT)
        r = Run(o)
        r.sleep(2500)
        RES["app"] = o.js("return {version: require('electron').ipcRenderer.sendSync('version'), files: app.vault.getFiles().length,"
                          " enabled: Object.keys(app.internalPlugins.plugins).filter(k => app.internalPlugins.plugins[k].enabled),"
                          " community: Object.keys(app.plugins.plugins)}")
        RES["drive"] = {
            "real key events": "Cmd+N + inline-title typing; Cmd+P command palette + typing + Enter for 'Templates: Insert "
                               "template' and 'Daily notes: Open today's daily note'; typing into the template suggester; "
                               "Cmd+O quick switcher; typing `[[tas` into an editor",
            "internal calls": "editor.setCursor (position only), vault.setConfig (Excluded files, the Settings toggle), "
                              "daily-notes instance.getDailyNote(moment) for a day other than today (no core UI makes one), "
                              "fileManager.renameFile (what a file-explorer rename calls), adapter reads"}
        expect(RES["app"]["version"] == "1.15.1" and not RES["app"]["community"] and
               {"templates", "daily-notes"} <= set(RES["app"]["enabled"]),
               f"Obsidian {RES['app']['version']}, core Templates and Daily notes enabled, no community plugin "
               f"(none: {RES['app']['community']})")

        # ---------------------------------------------------------------- (a) new note + Insert template: Meeting
        made = r.new_note("Weekly sync")
        listed = r.insert_template("Meeting template")
        now = dt.datetime.now()
        text = r.read("Weekly sync.md")
        fm = r.fm("Weekly sync.md")
        RES["cases"]["a_meeting"] = {"path": made, "listed": listed, "text": text, "frontmatter": fm}
        expect(made == "Weekly sync.md", f"(a) Cmd+N + typed title makes `{made}` at the vault root (new-note location "
               "default); Obsidian applies neither the type's folder `Meetings/` nor its name_format `{date} {title}`")
        expect(fm == {"type": "meeting", "status": None, "start": None, "people": [], "projects": []},
               f"(a) the safe Meeting template: type meeting, every other field present and empty, no id, no created: {fm}")
        expect(text == K.render_template(C.BY["meeting"]),
               "(a) into an empty note the template is inserted byte for byte (bare `key:` and `[]` kept)")
        expect("Meeting template" in listed and "Task template" in listed and len(listed) == 25,
               f"(a) Insert template lists every `<Name> template` ({len(listed)} files in templates/)")

        made = r.new_note("Probe target")
        r.insert_template("Probe")
        text = r.read("Probe target.md")
        when = dt.datetime.strptime(dict(l.split(": ", 1) for l in text.split("---")[1].strip().splitlines())["probe_time"].strip('"'), "%H:%M")
        RES["cases"]["a_probe"] = {"text": text}
        expect("Probe target" in text and '{{ title }}' in text and '{{unknown}}' in text and
               f'probe_date: "{now:%Y-%m-%d}"' in text and now.strftime("%A %-d %B %Y") in text,
               "(a) placeholders (probe template): {{title}} = the note's name, {{date}} / {{time}} = now in the plugin's "
               "formats (YYYY-MM-DD, HH:mm), {{date:FMT}} any moment format; `{{ title }}` and `{{unknown}}` stay literal")
        mine = K.fill(PROBE, "Probe target", now.replace(hour=when.hour, minute=when.minute))
        expect(mine.split("\n")[:6] == text.split("\n")[:6], "(a) check11.fill() reproduces the probe header exactly")

        # ---------------------------------------------------------------- (b) daily notes
        hits = r.palette("Open today")
        notes = r.notices()
        missing_folder = not (VAULT / "Journal").exists()
        (VAULT / "Journal").mkdir()      # what ENABLING the journal (with consent) does: a feature-enable write (R46)
        r.sleep(1500)
        r.palette("Open today")
        r.sleep(2000)
        day = dt.date.today().isoformat()
        path = r.active()
        text = r.read(path)
        RES["cases"]["b_daily"] = {"palette": hits, "notice_without_folder": notes, "path": path, "text": text}
        expect(missing_folder and any('Folder "Journal" not found' in n for n in notes),
               f"(b) without the folder, 'Open today's daily note' makes nothing and says: {notes}")
        expect(path == f"Journal/{day}.md" and text == K.render_template(C.BY["entry"]) and
               r.fm(path) == {"type": "entry", "kind": "day"},
               f"(b) once enabling the journal has made `Journal/`, it makes `{path}`: type entry, kind day, the Entry "
               "template's body, no id, no created")
        other = o.js("const i = app.internalPlugins.getPluginById('daily-notes').instance; i.options.template = 'templates/Probe';"
                     " const f = await i.getDailyNote(window.moment('2026-11-01')); i.options.template = 'templates/Entry template';"
                     " await new Promise(r => setTimeout(r, 1200)); return {path: f.path, text: await app.vault.adapter.read(f.path)}")
        RES["cases"]["b_other_day"] = other
        expect(other["path"] == "Journal/2026-11-01.md" and 'probe_title: "2026-11-01"' in other["text"] and
               f'probe_date: "{day}"' in other["text"],
               "(b) a daily note for another day (2026-11-01): {{title}} is that day, but {{date}} is TODAY "
               "(why Entry has no `created`, and the warning `template-date-in-journal`)")

        # ---------------------------------------------------------------- (c) inserting into a note with properties
        def into(path, line, ch, tpl, source_mode=False):
            r.open(path[:-3])
            if source_mode:
                o.js("app.commands.executeCommandById('editor:toggle-source'); await new Promise(r => setTimeout(r, 600)); return 1")
            r.cursor(line, ch)
            r.insert_template(tpl)
            out = r.read(path)
            if source_mode:
                o.js("app.commands.executeCommandById('editor:toggle-source'); await new Promise(r => setTimeout(r, 600)); return 1")
            return out
        c = RES["cases"]
        c["c_existing_meeting"] = into("Existing props.md", 11, 0, "Meeting template")
        c["c_existing_task"] = into("Existing task.md", 7, 0, "Task template")
        c["c_lists"] = into("Merge lists.md", 9, 4, "Merge A")
        c["c_no_header"] = into("Merge no header.md", 0, 4, "Merge A")
        c["c_duplicate_keys"] = into("Merge duplicate keys.md", 4, 0, "Merge A")
        c["c_values"] = into("Merge values.md", 15, 0, "Merge B")
        c["c_source_mode_start"] = into("Merge source mode.md", 0, 0, "Meeting template", source_mode=True)
        src = o.js("return String(app.internalPlugins.getPluginById('templates').instance.insertTemplate)")
        RES["insertTemplate"] = {"cursor_at_0_0_pastes_whole_text": "l.line===0&&l.ch===0" in src.replace(" ", ""),
                                 "else_merges_header_with": "metadataEditor.insertProperties" if "insertProperties" in src else None,
                                 "invalid_template_header": "notice msgFailInvalidTemplateProperties, nothing inserted"
                                 if "msgFailInvalidTemplateProperties" in src else None}
        e = c["c_existing_meeting"]
        efm = r.fm("Existing props.md")
        expect(efm["status"] == "held" and efm["start"] == "2026-11-20T09:00" and efm["people"] == ["[[Anna]]"] and
               efm["id"] == "pk_existing00000000001" and efm["custom"] == "keep me" and efm["type"] == "meeting"
               and efm["projects"] == [] and "created" not in efm and e.index("type: meeting") > e.index("custom:"),
               "(c) SAFE Meeting template into a note with properties: status held, start, people [[Anna]], id and custom "
               "all KEPT; only `type: meeting` and the empty `projects: []` are added (at the end): it can retype, not "
               f"overwrite: {efm}")
        expect("# a comment line" not in e and "tags:\n  - alpha\n  - beta" in e,
               "(c) ... but Obsidian still re-serialises the whole header (comment dropped, flow list -> block list)")
        tfm = r.fm("Existing task.md")
        expect(tfm == {"id": "pk_existingtask000001", "status": "waiting", "due": "2026-12-01", "projects": ["[[Home]]"],
                       "type": "task"},
               f"(c) Task template into an existing task (status waiting, due, projects): nothing overwritten: {tfm}")
        L_ = c["c_lists"]
        expect("tags:\n  - alpha\n  - gamma" in L_ and '  - "[[Anna]]"\n  - "[[Bob]]"' in L_ and "number: 2026-014" in L_
               and 'status: ""' in L_ and "type: probe" in L_ and "LineMerged body.\n one" in L_,
               "(c) raw rule (unsafe probe template): lists are UNIONED; a null template value (`number:`) leaves the "
               "note's value; a set value, even an empty STRING `\"\"`, replaces it (status held -> \"\"); `type` is "
               "replaced; the body goes in at the cursor, mid-line")
        expect(c["c_no_header"].startswith("---\ntype: probe\ntags:\n  - gamma") and "LineMerged body.\n one" in c["c_no_header"],
               "(c) a note with no header gets one at the top (re-serialised: block lists) and the body at the cursor")
        expect("a: 1" not in c["c_duplicate_keys"] and "a:" not in c["c_duplicate_keys"],
               "(c) DATA LOSS: a header Obsidian cannot read (duplicate key) is replaced by the template's; `a` is gone")
        v = c["c_values"]
        expect("bignum: 12345678901234567000" in v and "price: 12.5\n" in v and "num: 1000" in v and "flag: yes" in v
               and 'code: "0012"' in v and 'big: "12345678901234567890"' in v,
               "(c) the rewrite changes values it did not merge: 12345678901234567890 -> 12345678901234567000 (lost), "
               "12.50 -> 12.5, 1e3 -> 1000, \"yes\" -> yes (a YAML 1.1 boolean); quoted \"0012\" and the quoted big number survive")
        s = c["c_source_mode_start"]
        expect(s.startswith("---\ntype: meeting") and "---\nstatus: held\ncustom: keep\n---\nBody line" in s,
               "(c) cursor at 0:0 (Source mode): the template is pasted verbatim BEFORE the existing header; the old "
               "header becomes body text (safe templates do not help here)")
        expect(RES["insertTemplate"]["cursor_at_0_0_pastes_whole_text"] and RES["insertTemplate"]["else_merges_header_with"],
               "(c) source of insertTemplate confirms: cursor at 0:0 -> paste the whole text; else paste the body and "
               "merge the header with metadataEditor.insertProperties")

        # ---------------------------------------------------------------- (d) names a bare link cannot hit; clutter
        r.open("Links")
        o.key("e", modifiers=4); r.sleep(1200)                       # Cmd+E: reading view
        resolve = o.js("const m = app.metadataCache; return {Meeting: m.getFirstLinkpathDest('Meeting', 'Links.md')?.path ?? null,"
                       " Task: m.getFirstLinkpathDest('Task', 'Links.md')?.path ?? null, task: m.getFirstLinkpathDest('task', 'Links.md')?.path ?? null,"
                       " unresolved: m.unresolvedLinks['Links.md'], resolved: m.resolvedLinks['Links.md']}")
        rect = o.js("const a = [...document.querySelectorAll('.workspace-leaf.mod-active .markdown-preview-view a.internal-link')]"
                    ".find(a => a.getAttribute('data-href') === 'Task'); if (!a) return null; const b = a.getBoundingClientRect();"
                    " return {x: b.x + b.width / 2, y: b.y + b.height / 2, cls: a.className}")
        for t_ in ("mousePressed", "mouseReleased"):
            o.call("Input.dispatchMouseEvent", {"type": t_, "x": rect["x"], "y": rect["y"], "button": "left", "clickCount": 1})
        r.sleep(1500)
        clicked = {"active": r.active(), "exists": (VAULT / "Task.md").exists(),
                   "bytes": (VAULT / "Task.md").read_bytes().decode() if (VAULT / "Task.md").exists() else None, "class": rect["cls"]}
        w("Meeting.md", "A note of the person's own that happens to be called Meeting.\n")      # now the person writes one
        r.sleep(1500)
        r.open("plainkeep/types/meeting.type")
        r.sleep(1500)
        opened = r.active()
        o.key("o", modifiers=4); r.sleep(500); o.type("meeting"); r.sleep(500)
        sw = r.suggestions(); o.key("Escape"); r.sleep(300)
        r.open("Links")
        o.js("const v = app.workspace.activeLeaf.view; if (v.getMode && v.getMode() === 'preview') app.commands.executeCommandById('markdown:toggle-preview'); await new Promise(r => setTimeout(r, 600)); return 1")
        r.cursor(1, 0)
        o.type("\n[[tas"); r.sleep(700)
        sug = r.suggestions(); o.key("Escape"); r.sleep(300)
        o.js("app.workspace.activeEditor.editor.setValue(%s); return 1" % json.dumps(LINKS))
        r.sleep(2500)
        resolve2 = o.js("return app.metadataCache.getFirstLinkpathDest('Meeting', 'Links.md')?.path ?? null")
        base_rows = o.js("const L = app.workspace.getLeaf(true); await L.openFile(app.vault.getAbstractFileByPath('Meetings.base'));"
                         " await new Promise(r => setTimeout(r, 2500)); const out = [...L.view.containerEl.querySelectorAll('.bases-tr')]"
                         ".map(r => [...r.querySelectorAll('[data-href]')].map(a => a.getAttribute('data-href')).join(',')).filter(x => x);"
                         " L.detach(); return out")
        widgets = o.js("const t = app.metadataTypeManager; return Object.fromEntries(['start', 'people', 'due', 'total', 'projects', 'created']"
                       ".map(k => [k, t.getAssignedWidget(k)]))")
        ignore_default = o.js("return app.vault.getConfig('userIgnoreFilters') || []")
        o.js("app.vault.setConfig('userIgnoreFilters', ['plainkeep/', 'templates/']); await new Promise(r => setTimeout(r, 1500)); return 1")
        o.key("o", modifiers=4); r.sleep(500); o.type("meeting"); r.sleep(500)
        sw_x = r.suggestions(); o.key("Escape"); r.sleep(300)
        base_x = o.js("const L = app.workspace.getLeaf(true); await L.openFile(app.vault.getAbstractFileByPath('Meetings.base'));"
                      " await new Promise(r => setTimeout(r, 2500)); const out = [...L.view.containerEl.querySelectorAll('.bases-tr')]"
                      ".map(r => [...r.querySelectorAll('[data-href]')].map(a => a.getAttribute('data-href')).join(',')).filter(x => x);"
                      " L.detach(); return out")
        r.new_note("Excluded target")
        listed_x = r.insert_template("Task template")
        made_x = r.read("Excluded target.md")
        o.js("app.vault.setConfig('userIgnoreFilters', []); await new Promise(r => setTimeout(r, 1000)); return 1")
        after = snapshot()
        cfg_changed = sorted(p for p in before if (p.startswith("plainkeep/") or p.startswith("templates/")) and after.get(p) != before[p])
        RES["cases"]["d"] = {"resolve_without_notes": resolve, "click_unresolved_task": clicked, "opened": opened,
                             "switcher": sw, "suggest": sug[:12], "resolve_meeting_with_note": resolve2, "bases": base_rows,
                             "widgets": widgets, "ignore_default": ignore_default, "switcher_excluded": sw_x,
                             "bases_excluded": base_x, "templates_listed_excluded": len(listed_x), "insert_excluded": made_x,
                             "config_changed": cfg_changed}
        expect(resolve["Meeting"] is None and resolve["Task"] is None and resolve["task"] is None and
               {"Meeting", "Task"} <= set(resolve["unresolved"]) and resolve["resolved"] == {"templates/Meeting template.md": 1},
               f"(d) with no such notes, [[Meeting]], [[Task]] and [[task]] are UNRESOLVED (`Meeting template.md`, "
               f"`task.type.md` are not hit); only the path link resolves: {resolve['unresolved']}")
        expect("is-unresolved" in clicked["class"] and clicked["active"] == "Task.md" and clicked["exists"] and clicked["bytes"] == "",
               f"(d) a real click on the unresolved [[Task]] (reading view) creates and opens an empty `Task.md` at the "
               f"new-note location: {clicked}")
        expect(opened == "plainkeep/types/meeting.type.md" and not cfg_changed,
               "(d) opening a contract and using every template leaves plainkeep/types/*.type.md and templates/* byte "
               "for byte (`## Meaning`, `## Not this`, flow lists, quotes)")
        expect(sw[0] == "Meeting" and resolve2 == "Meeting.md",
               f"(d) the quick switcher now ranks the person's Meeting.md FIRST {sw}; [[Meeting]] goes to it")
        expect(any("template" in x for x in sug) and any(".type" in x for x in sug),
               f"(d) link suggestions for `[[tas` still list them (by fuzzy match, not by name): {sug[:4]}")
        expect(ignore_default == [] and "templates/Meeting template.md" in base_rows,
               "(d) templates/ is excluded from nothing by default: a Base `type == \"meeting\"` still lists "
               f"templates/Meeting template.md: {base_rows}")
        expect(sw_x[0] == "Meeting" and all("[down]" in x for x in sw_x if "template" in x or ".type" in x) and
               base_x == [p for p in base_rows if not p.startswith("templates/")] and len(listed_x) == 25
               and "type: task" in made_x,
               f"(d) with Excluded files = plainkeep/, templates/: switcher down-ranks them, the Base drops the template, "
               f"Insert template still lists all {len(listed_x)} templates and works")
        expect(widgets == {"start": "datetime", "people": "multitext", "due": "date", "total": "number",
                           "projects": "multitext", "created": "date"},
               f"(d) .obsidian/types.json from the shared vocabulary is honoured: {widgets}")

        # ---------------------------------------------------------------- (e) renaming a template
        ren = o.js("await app.fileManager.renameFile(app.vault.getAbstractFileByPath('templates/Meeting template.md'), "
                   "'templates/Team meeting template.md'); await new Promise(r => setTimeout(r, 2500));"
                   " return await app.vault.adapter.read('plainkeep/types/meeting.type.md')")
        RES["cases"]["e_rename_contract"] = ren
        files = {str(p.relative_to(VAULT)): p.read_text(encoding="utf-8") for p in (VAULT / "templates").glob("*.md")}
        parsed = K.parse_contract(ren)
        F = K.check([parsed], files=files)
        expect('template: "[[Team meeting template]]"' in ren and "statuses:\n  - scheduled" in ren and "library: meeting@2" in ren,
               "(e) renaming the template rewrites the contract's link to the SHORTEST form `[[Team meeting template]]` "
               "(not the path) and re-serialises the whole contract header (block lists, quotes dropped)")
        expect(parsed and not K.errors(F), f"(e) check11 still accepts the rewritten contract (template by unique "
               f"basename among the template files): {K.errors(F)}")
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        proc.wait(timeout=20)
        log.close()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(RES, indent=1, ensure_ascii=False))
    (OUT.parent / "obsidian.txt").write_text("\n".join(LINES) + ("\n\nALL PASS\n" if OK[0] else "\n\nFAILURES\n"))
    print("\nALL PASS" if OK[0] else "\nFAILURES")
    return OK[0]


if __name__ == "__main__":
    if "--build" in sys.argv:
        print(build())
    else:
        sys.exit(0 if run() else 1)
