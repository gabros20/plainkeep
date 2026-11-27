#!/usr/bin/env python3
"""pk2: working prototype of plainkeep v2 (vault layout draft 4). Python 3.10+, stdlib only.

The vault is records (markdown files with a flat YAML header) in collections (one folder per type).
Types are records in types/. The model proposes; this tool computes paths, checks, and writes.

  pk2 init VAULT                     create a vault from the default types
  pk2 -C VAULT search QUERY          ranked search (BM25 over title, aliases, description, body)
  pk2 -C VAULT context SLUG          lookup packet for an agent: sections + existing related notes
  pk2 -C VAULT apply PLAN.json       validate and apply typed operations, all or nothing
  pk2 -C VAULT capture TEXT          drop a raw capture into inbox/
  pk2 -C VAULT ingest FILE --kind K  capture a text source, immutable from then on
  pk2 -C VAULT lint                  structural checks (errors) and upkeep warnings
  pk2 -C VAULT review                ranked queue: overdue, orphans, undistilled, recurring themes
  pk2 -C VAULT catalog               write .pk/catalog.jsonl, one line per record
  pk2 -C VAULT backlinks SLUG        records linking to SLUG
  pk2 -C VAULT run [NAME|--due]      run workflows; agent steps are queued, never run

Environment: PK_TODAY=YYYY-MM-DD and PK_NOW=YYYY-MM-DDTHH:MM pin the clock (tests).
"""
import argparse, datetime as dt, hashlib, json, math, os, re, sys, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
LINK = re.compile(r"!?\[\[([^\]|#\\]+)(?:#([^\]|\\]*))?(?:\\?\|[^\]]*)?\]\]")
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)


def strip_code(s):
    return CODE.sub(" ", s)


FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def fenced_lines(text):
    """Yield (line, inside) for each line; fence lines and their content count as inside (PKF 0.3: fences are opaque)."""
    fence = None
    for ln in text.split("\n"):
        m = FENCE.match(ln)
        if fence is None and m:
            fence = m.group(1)
            yield ln, True
        elif fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not ln.strip()[len(m.group(1)):]:
                fence = None
            yield ln, True
        else:
            yield ln, False


def blank_fences(text):
    """The text with every fenced line emptied, so headings, anchors and links inside fences are not seen."""
    return "\n".join("" if inside else ln for ln, inside in fenced_lines(text))
RELMD = re.compile(r"\]\((\.{1,2}/[^)\s]+\.md)[^)]*\)")
EVID = re.compile(r"^- (\d{4}-\d{2}-\d{2}) · (\[\[[^\]]+\]\]) · (.+)$")
PACKAGE_MAIN = {"skill", "agent"}
WINDOWS = {"stable": None, "slow": 365, "medium": 180, "fast": 90, "live": 30}
STOP = set("""a an and are as at be but by for from has have how i if in into is it its of on or that the
their there these this to was we what when which who why will with you your not no can do does more most
than then so our over under about after before between also just only very via per new using use one two
all any each other some such they them been being were would could should may might must here out up
""".split())


class PlanError(Exception):
    pass


# ---------------------------------------------------------------- small helpers
def today():
    return dt.date.fromisoformat(os.environ["PK_TODAY"]) if os.environ.get("PK_TODAY") else dt.date.today()


def now():
    if os.environ.get("PK_NOW"):
        return dt.datetime.fromisoformat(os.environ["PK_NOW"])
    if os.environ.get("PK_TODAY"):
        return dt.datetime.combine(today(), dt.time(12, 0))
    return dt.datetime.now().replace(second=0, microsecond=0)


def fold(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()


def slugify(s, n=80):
    s = re.sub(r"[^a-z0-9]+", "-", fold(s).lower()).strip("-")
    if len(s) > n:
        s = s[:n].rsplit("-", 1)[0]
    return s or "untitled"


def tokens(s):
    return [t for t in re.findall(r"[a-z0-9]+", fold(s).lower()) if len(t) > 1 and t not in STOP]


def words(s):
    return len(re.findall(r"\w+", s))


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def norm_heading(h):
    return re.sub(r"\s+", " ", fold(h).lower()).strip(" #")


def as_list(v):
    if v is None or v == "":
        return []
    return v if isinstance(v, list) else [v]


def link_target(s):
    m = LINK.search(str(s))
    return m.group(1).strip().split("/")[-1].removesuffix(".md").lower() if m else None


# ---------------------------------------------------------------- frontmatter (flat keys only)
def split_flow(s):
    out, cur, depth, q = [], "", 0, None
    for ch in s:
        if q:
            cur += ch
            q = None if ch == q else q
        elif ch in "'\"":
            q, cur = ch, cur + ch
        elif ch == "[":
            depth, cur = depth + 1, cur + ch
        elif ch == "]":
            depth, cur = depth - 1, cur + ch
        elif ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [x.strip() for x in out if x.strip()]


def unq(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        return json.loads(v) if v[0] == '"' else v[1:-1]
    return v


def parse_fm(block):
    fm, key = {}, None
    for ln in block.splitlines():
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z0-9_\-]+):\s*(.*)$", ln)
        if m:
            key, val = m.group(1), m.group(2).strip()
            if val.startswith("[") and val.endswith("]"):
                fm[key] = [unq(x) for x in split_flow(val[1:-1])]
            elif val in ("", "|", ">", "|-", ">-"):
                fm[key] = []
            else:
                fm[key] = unq(val)
        elif key and ln.lstrip().startswith("- ") and isinstance(fm.get(key), list):
            fm[key].append(unq(ln.lstrip()[2:]))
        elif key and ln[:1] in " \t":
            cur = fm.get(key)
            if cur == []:
                fm[key] = ln.strip()
            elif isinstance(cur, str):
                fm[key] = cur + " " + ln.strip()
    return fm


def q(x):
    x = str(x)
    if x == "" or re.search(r"[:#\[\]{},&*!|>'\"%@`]", x) or x != x.strip() \
            or x.lower() in ("yes", "no", "true", "false", "null", "~"):
        return json.dumps(x, ensure_ascii=False)
    return x


def dump_fm(fm):
    lines = []
    for k, v in fm.items():
        if v is None:
            continue
        lines.append(f"{k}: [{', '.join(q(x) for x in v)}]" if isinstance(v, list) else f"{k}: {q(v)}")
    return "---\n" + "\n".join(lines) + "\n---\n"


def split_doc(text):
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            nl = text.find("\n", end + 4)
            return parse_fm(text[4:end]), (text[nl + 1:] if nl != -1 else "")
    return {}, text


# ---------------------------------------------------------------- body sections
def section_bounds(lines, heading):
    """(start, end) line indexes of a '## heading' section body, or None."""
    want = norm_heading(heading)
    for i, ln in enumerate(lines):
        if ln.startswith("## ") and norm_heading(ln[3:]) == want:
            j = i + 1
            while j < len(lines) and not lines[j].startswith(("## ", "# ")):
                j += 1
            return i + 1, j
    return None


def append_to_section(body, heading, new_lines):
    lines = body.rstrip("\n").split("\n")
    b = section_bounds(lines, heading)
    if b is None:
        lines += ["", f"## {heading}", ""] + new_lines
    else:
        s, e = b
        k = e
        while k > s and not lines[k - 1].strip():
            k -= 1
        pad = [] if k > s and lines[k - 1].startswith("- ") else ([""] if k > s else [])
        lines[k:k] = pad + new_lines
    return "\n".join(lines).rstrip("\n") + "\n"


def current_bounds(lines):
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    start = i + 1 if i < len(lines) and lines[i].startswith("# ") else i
    end = start
    while end < len(lines) and not lines[end].startswith("## "):
        end += 1
    return start, end


def current_text(body):
    lines = body.split("\n")
    s, e = current_bounds(lines)
    return "\n".join(lines[s:e]).strip()


def set_current(body, text):
    lines = body.rstrip("\n").split("\n")
    s, e = current_bounds(lines)
    lines[s:e] = ["", text.strip(), ""]
    return "\n".join(lines).rstrip("\n") + "\n"


def evidence_lines(body):
    lines = body.split("\n")
    b = section_bounds(lines, "Evidence")
    return [ln for ln in lines[b[0]:b[1]] if ln.startswith("- ")] if b else []


# ---------------------------------------------------------------- records and vault
class Rec:
    def __init__(self, path, rel, fm, body):
        self.path, self.rel, self.fm, self.body = path, rel, fm, body
        stem = Path(rel).stem
        self.slug = (Path(rel).parent.name if stem.lower() in PACKAGE_MAIN else stem).lower()
        self.dirty = False

    @property
    def type(self):
        return self.fm.get("type") or ("capture" if self.rel.startswith("inbox/") else "")

    @property
    def title(self):
        t = self.fm.get("title")
        if isinstance(t, str) and t:
            return t
        m = re.search(r"^# (.+)$", self.body, re.M)
        return m.group(1).strip() if m else self.slug

    def links(self):
        out = [m.group(1).strip().split("/")[-1].removesuffix(".md").lower() for m in LINK.finditer(strip_code(self.body))]
        for v in self.fm.values():
            for x in as_list(v):
                t = link_target(x)
                if t:
                    out.append(t)
        return out

    def headings(self):
        return {norm_heading(m.group(1)) for m in re.finditer(r"^#{1,6} (.+)$", blank_fences(self.body), re.M)}

    def text(self):
        return dump_fm(self.fm) + "\n" + self.body.lstrip("\n")


class Type:
    def __init__(self, rec):
        fm = rec.fm
        self.name, self.collection, self.path = fm["name"], fm["collection"], fm.get("path", "{slug}")
        self.statuses, self.kinds = as_list(fm.get("statuses")), as_list(fm.get("kinds"))
        self.required, self.properties = as_list(fm.get("required")), as_list(fm.get("properties"))
        self.volatility = fm.get("volatility") or ""
        self.max_words = int(fm["max_words"]) if fm.get("max_words") else None
        body = rec.body
        self.description = body.split("## Template")[0].strip()
        self.template = body.split("## Template", 1)[1].lstrip("\n") if "## Template" in body else "# {title}\n\n{current}\n"


class Vault:
    def __init__(self, root):
        self.root = Path(root).resolve()
        if not (self.root / "types").is_dir():
            raise SystemExit(f"not a pk2 vault (no types/): {self.root}")
        self.types, self.recs, self.dupes = {}, {}, []
        for p in sorted((self.root / "types").glob("*.md")):
            fm, body = split_doc(p.read_text(encoding="utf-8"))
            if fm.get("type") == "type":
                t = Type(Rec(p, f"types/{p.name}", fm, body))
                self.types[t.name] = t
        dirs = sorted({t.collection for t in self.types.values()} | {"types"})
        files = [self.root / "Home.md"] if (self.root / "Home.md").exists() else []
        for d in dirs:
            if (self.root / d).is_dir():
                files += sorted((self.root / d).rglob("*.md"))
        for p in files:
            rel = p.relative_to(self.root).as_posix()
            fm, body = split_doc(p.read_text(encoding="utf-8", errors="replace"))
            r = Rec(p, rel, fm, body)
            if r.slug in self.recs:
                self.dupes.append((r.slug, self.recs[r.slug].rel, rel))
                continue
            self.recs[r.slug] = r

    def of(self, *types):
        return [r for r in self.recs.values() if r.type in types]

    def get(self, slug):
        return self.recs.get(str(slug).lower())

    def compute_path(self, tname, slug, fm):
        t = self.types[tname]
        d = today()
        created = str(fm.get("created") or d.isoformat())
        proj = link_target(as_list(fm.get("projects"))[0]) if as_list(fm.get("projects")) else "unfiled"
        rel = t.path.format(slug=slug, yyyy=created[:4], mm=created[5:7], date=created[:10],
                            time=now().strftime("%H%M"), kind=fm.get("kind") or "other", project=proj)
        return f"{t.collection}/{rel}.md"

    def due(self, r):
        w = WINDOWS.get(r.fm.get("volatility") or "", None)
        c = r.fm.get("checked")
        if not w or not c:
            return None
        try:
            d = dt.date.fromisoformat(str(c)[:10]) + dt.timedelta(days=w)
        except ValueError:
            return None
        return (today() - d).days if d <= today() else None

    def save(self, r):
        r.path.parent.mkdir(parents=True, exist_ok=True)
        r.path.write_text(r.text(), encoding="utf-8")


# ---------------------------------------------------------------- search (BM25, field-weighted)
class Index:
    def __init__(self, recs):
        self.docs = []
        for r in recs:
            tf = Counter()
            for t in tokens(r.title):
                tf[t] += 3
            for a in as_list(r.fm.get("aliases")):
                for t in tokens(a):
                    tf[t] += 3
            for t in tokens(r.fm.get("description") or ""):
                tf[t] += 2
            for t in tokens(r.body):
                tf[t] += 1
            self.docs.append((r, tf, sum(tf.values())))
        self.N = len(self.docs) or 1
        self.avg = sum(n for _, _, n in self.docs) / self.N or 1
        self.df = Counter(t for _, tf, _ in self.docs for t in tf)

    def search(self, query, k=10):
        qt = Counter(tokens(query))
        out = []
        for r, tf, n in self.docs:
            s = 0.0
            for t in qt:
                if t in tf:
                    idf = math.log(1 + (self.N - self.df[t] + 0.5) / (self.df[t] + 0.5))
                    s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * n / self.avg))
            if s > 0:
                out.append((s, r))
        out.sort(key=lambda x: -x[0])
        return out[:k]


def related(v, text, types=("note",), k=5, exclude=()):
    """BM25 hits, then one hop along links (nashsu-style graph expansion, decayed)."""
    pool = [r for r in v.of(*types) if r.slug not in exclude]
    hits = {r.slug: s for s, r in Index(pool).search(text, k=k * 2)}
    for slug, s in list(hits.items()):
        for t in v.recs[slug].links():
            if t in hits and t != slug:
                hits[t] += 0.3 * s
    return sorted(((s, v.recs[x]) for x, s in hits.items()), key=lambda x: -x[0])[:k]


def head(r):
    return " ".join([r.title] + as_list(r.fm.get("aliases")) + [r.fm.get("description") or ""])


def same_idea(v, text, k=3, exclude=(), title=None):
    """Existing notes whose headline (title, aliases, description) shares at least two meaningful
    words with TEXT, ranked by BM25 over headlines only. Bodies are ignored: they match on noise."""
    notes = [r for r in v.of("note") if r.slug not in exclude and r.fm.get("status") != "superseded"]
    idx = Index([])
    idx.docs = []
    for r in notes:
        tf = Counter(tokens(head(r)))
        idx.docs.append((r, tf, sum(tf.values())))
    idx.N = len(idx.docs) or 1
    idx.avg = sum(n for _, _, n in idx.docs) / idx.N or 1
    idx.df = Counter(t for _, tf, _ in idx.docs for t in tf)
    qt = set(tokens(title if title is not None else text))
    return [(s, r) for s, r in idx.search(text, k=k * 3) if len(qt & set(tokens(head(r)))) >= 2][:k]


def title_sim(a, b):
    """max(Jaccard, overlap coefficient). The overlap term catches a short title that restates a
    longer one ("Memory bandwidth decides local token speed" vs the full claim): 5/6 shared words."""
    ta, tb = set(tokens(a)), set(tokens(b))
    if not ta or not tb:
        return 0.0
    jac = len(ta & tb) / len(ta | tb)
    ovl = len(ta & tb) / min(len(ta), len(tb)) if min(len(ta), len(tb)) >= 3 else 0.0
    return max(jac, 0.9 * ovl)


# ---------------------------------------------------------------- journal log
def log_line(v, op, slug, detail=""):
    d = today()
    rel = v.compute_path("entry", d.isoformat(), {"created": d.isoformat()})
    r = v.get(d.isoformat())
    if r is None:
        r = Rec(v.root / rel, rel, {"type": "entry", "kind": "day", "created": d.isoformat()}, f"# {d.isoformat()}\n")
        v.recs[r.slug] = r
    r.body = append_to_section(r.body, "Log", [f"- {now().strftime('%H:%M')} {op} | [[{slug}]]" + (f" | {detail}" if detail else "")])
    r.dirty = True


# ---------------------------------------------------------------- apply: the closed operation set
OPS = ("create", "extend", "confirm", "supersede", "link", "map_add", "set", "file_capture")


class Applier:
    def __init__(self, v):
        self.v, self.created, self.removed = v, [], []

    def need(self, slug, types=None):
        r = self.v.get(link_target(slug) or slug)
        if r is None and slug:                 # an exact title works too: slugs of long titles are truncated
            r = next((x for x in self.v.recs.values() if x.title.strip().lower() == str(slug).strip().lower()), None)
        if r is None:
            raise PlanError(f"no record '{slug}'")
        if types and r.type not in types:
            raise PlanError(f"'{r.slug}' is a {r.type}, expected {'/'.join(types)}")
        return r

    def check_cites(self, entries):
        out = []
        for e in entries:
            if not isinstance(e, dict) or not e.get("cite") or not e.get("text"):
                raise PlanError("evidence entries need 'cite' and 'text'")
            m = LINK.search(e["cite"]) or LINK.search(f"[[{e['cite']}]]")
            tgt = self.v.get(m.group(1).split("/")[-1].removesuffix(".md"))
            if tgt is None:
                raise PlanError(f"evidence cites missing record {e['cite']}")
            if not m.group(2):
                raise PlanError(f"evidence must cite a section: [[{tgt.slug}#Heading]]")
            if norm_heading(m.group(2)) not in tgt.headings():
                raise PlanError(f"evidence cites missing heading '{m.group(2)}' in {tgt.slug}")
            date = e.get("date") or today().isoformat()
            dt.date.fromisoformat(date)
            out.append(f"- {date} · [[{tgt.slug}{'#' + m.group(2) if m.group(2) else ''}]] · {e['text'].strip()}")
        return out

    def check_props(self, t, props):
        for k, val in props.items():
            if k not in t.properties and k not in ("status", "kind", "title", "created", "author", "verified_by", "updated"):
                raise PlanError(f"property '{k}' is not defined for type {t.name}")
            if k == "status" and t.statuses and val not in t.statuses:
                raise PlanError(f"status '{val}' not in {t.statuses}")
            if k == "kind" and t.kinds and val not in t.kinds:
                raise PlanError(f"kind '{val}' not in {t.kinds}")
            if k == "volatility" and val not in WINDOWS:
                raise PlanError(f"volatility '{val}' not in {list(WINDOWS)}")
            for x in as_list(val):
                tl = link_target(x)
                if tl and not self.v.get(tl):
                    raise PlanError(f"property {k} links to missing record {x}")

    # -- ops
    def op_create(self, o):
        tname = o.get("type")
        if tname not in self.v.types or tname in ("entry", "capture"):
            raise PlanError(f"cannot create type '{tname}'")
        t, title = self.v.types[tname], (o.get("title") or "").strip()
        if not title:
            raise PlanError("create needs a title")
        props = dict(o.get("props") or {})
        if o.get("kind"):
            props["kind"] = o["kind"]
        props["status"] = o.get("status") or props.get("status") or \
            ("active" if tname in ("note", "report") else (t.statuses[0] if t.statuses else None))
        props.setdefault("author", o.get("author") or "agent")
        if t.volatility and tname in ("note", "report"):
            props.setdefault("volatility", t.volatility)
        if "checked" in t.required or "checked" in t.properties:
            props.setdefault("checked", today().isoformat())
        props = {k: val for k, val in props.items() if val is not None}
        self.check_props(t, props)
        slug = slugify(o.get("slug") or title)
        if slug in self.v.types or slug in {x.collection for x in self.v.types.values()}:
            raise PlanError(f"'{slug}' is reserved: it names a type or collection")
        if self.v.get(slug):
            raise PlanError(f"slug '{slug}' already exists ({self.v.get(slug).rel}); extend it or choose another title")
        body_text = (o.get("body") or "").strip()
        evidence = self.check_cites(o.get("evidence") or [])
        if tname == "note":
            if not evidence:
                raise PlanError("a note needs at least one evidence line citing where the idea comes from")
            if t.max_words and words(body_text) > t.max_words:
                raise PlanError(f"note body is {words(body_text)} words; the limit is {t.max_words}. Split it or write a report")
            for other in self.v.of("note"):
                sim = max([title_sim(title, other.title)] + [title_sim(title, a) for a in as_list(other.fm.get("aliases"))])
                if sim >= 0.7 and not o.get("why_new"):
                    raise PlanError(f"'{title}' is too close to existing note '{other.title}' ({sim:.2f}); extend [[{other.slug}]] or give why_new")
            considered = {link_target(x) or str(x).lower() for x in as_list(o.get("considered"))}
            must = [r.slug for s, r in same_idea(self.v, title + "\n" + body_text, k=3, title=title)]
            missing = [m for m in must if m not in considered and m not in self.created]
            if missing:
                raise PlanError(f"looked-up notes not considered: {missing}. List them in 'considered' "
                                f"(and extend one instead if it states the same idea)")
        fm = {"id": "pk-" + sha(title + now().isoformat())[:10], "type": tname, "title": title}
        fm.update({k: props[k] for k in props if k not in ("title",)})
        fm["created"] = props.get("created") or today().isoformat()
        rel = self.v.compute_path(tname, slug, fm)
        body = t.template.replace("{title}", title).replace("{current}", body_text).replace("{date}", fm["created"])
        if evidence:
            body = append_to_section(body, "Evidence", evidence)
        r = Rec(self.v.root / rel, rel, fm, body)
        if r.slug != slug:
            r.slug = slug
        self.v.recs[slug] = r
        r.dirty = True
        self.created.append(slug)
        home = self.v.get("home")
        if tname == "map" and props.get("kind") == "topic" and home:
            home.body = append_to_section(home.body, "Topic maps", [f"- [[{slug}]]"])
            home.dirty = True
        for m in as_list(o.get("maps")):
            self.op_map_add({**m, "target": slug} if isinstance(m, dict) else {"map": m, "target": slug, "sentence": f"[[{slug}]]"})
        return slug

    def op_extend(self, o):
        r = self.need(o.get("target"))
        t = self.v.types.get(r.type)
        ev = self.check_cites(o.get("evidence") or [])
        if not ev and not o.get("current"):
            raise PlanError("extend needs evidence or a new current text")
        before = evidence_lines(r.body)
        if o.get("current"):
            if t and t.max_words and words(o["current"]) > t.max_words:
                raise PlanError(f"current text is {words(o['current'])} words; limit {t.max_words}")
            if r.type == "note" and not ev:
                raise PlanError("rewriting a note's current text needs an evidence line saying why")
            r.body = set_current(r.body, o["current"])
        if ev:
            r.body = append_to_section(r.body, "Evidence", ev)
            if t and ("checked" in t.properties or "checked" in t.required):
                r.fm["checked"] = today().isoformat()
        if not all(x in evidence_lines(r.body) for x in before):
            raise PlanError("internal: evidence lines were lost")
        if o.get("props"):
            self.check_props(t, o["props"])
            r.fm.update(o["props"])
        r.fm["updated"] = today().isoformat()
        r.dirty = True
        return r.slug

    def op_confirm(self, o):
        o = dict(o)
        o["evidence"] = [{"cite": o.get("cite"), "text": "re-checked; unchanged. " + (o.get("text") or "")}]
        o.pop("current", None)
        return self.op_extend(o)

    def op_supersede(self, o):
        r, by = self.need(o.get("target"), ("note", "report")), self.need(o.get("by"), ("note", "report"))
        r.fm["status"], r.fm["superseded_by"] = "superseded", f"[[{by.slug}]]"
        r.fm["updated"] = today().isoformat()
        r.dirty = True
        return r.slug

    def op_link(self, o):
        a, b = self.need(o.get("from")), self.need(o.get("to"))
        s = (o.get("sentence") or "").strip()
        if b.slug not in [link_target(m.group(0)) for m in LINK.finditer(s)]:
            raise PlanError("a link sentence must contain [[to]]; say how the two relate")
        a.body = append_to_section(a.body, "Related", [f"- {s}"])
        a.dirty = True
        return a.slug

    def op_map_add(self, o):
        m = self.v.get(link_target(o.get("map")) or o.get("map")) or self.v.get(slugify(o.get("map") or ""))
        if m is None and o.get("create_map"):
            m = self.v.get(self.op_create({"type": "map", "title": o["create_map"], "kind": "topic",
                                           "body": o.get("map_intro", ""), "slug": o.get("map")}))
        if m is None or m.type != "map":
            raise PlanError(f"no map '{o.get('map')}'. To make it, add \"create_map\": \"<Map title>\" to this map entry "
                            f"(works in map_add and in a create op's maps list)")
        tgt = self.need(o.get("target"))
        s = (o.get("sentence") or f"[[{tgt.slug}]]").strip()
        if tgt.slug not in [link_target(x.group(0)) for x in LINK.finditer(s)]:
            raise PlanError("a map line must contain [[target]]")
        under = o.get("under") or "Notes"
        m.body = append_to_section(m.body, under, [f"- {s}"])
        m.dirty = True
        return m.slug

    def op_set(self, o):
        r = self.need(o.get("target"))
        self.check_props(self.v.types[r.type], o.get("props") or {})
        r.fm.update(o.get("props") or {})
        r.dirty = True
        return r.slug

    def op_file_capture(self, o):
        c = self.need(o.get("capture"), ("capture",))
        inner = o.get("as") or {}
        if inner == "discard":
            slug = c.slug
        else:
            kind = inner.get("op")
            if kind not in ("create", "extend"):
                raise PlanError("file_capture 'as' must be a create or extend op, or 'discard'")
            slug = getattr(self, "op_" + kind)(inner)
        self.removed.append(c)
        del self.v.recs[c.slug]
        return slug

    def run(self, plan):
        ops = plan.get("ops") if isinstance(plan, dict) else plan
        if not isinstance(ops, list) or not ops:
            raise PlanError("a plan is {\"ops\": [...]}")
        done = []
        for i, o in enumerate(ops, 1):
            name = o.get("op")
            if name not in OPS:
                raise PlanError(f"op {i}: unknown op '{name}'; allowed: {', '.join(OPS)}")
            try:
                slug = getattr(self, "op_" + name)(o)
            except PlanError as e:
                label = o.get("title") or o.get("target") or o.get("map") or o.get("capture") or ""
                raise PlanError(f"op {i} of {len(ops)} ({name} '{label}'): {e}") from None
            done.append((name, slug))
            log_line(self.v, name, slug, o.get("why") or "")
        return done


def apply_plan(v, plan):
    a = Applier(v)
    done = a.run(plan)            # raises before anything is written
    E, _ = lint(v, only={slug for _, slug in done})
    if E:                         # validate the result in memory; publish nothing that would be invalid
        raise PlanError("the plan would leave invalid records; nothing written: "
                        + "; ".join(f"{k} {r} {d}".strip() for k, r, d in E[:5]))
    for r in v.recs.values():
        if r.dirty:
            v.save(r)
    for c in a.removed:
        c.path.unlink()
    return done


def touched_findings(root, done):
    v = Vault(root)
    return lint(v, only={slug for _, slug in done})


# ---------------------------------------------------------------- lint
def lint(v, only=None):
    E, W = lint_all(v)
    if only is not None:
        keep = {v.recs[x].rel for x in only if x in v.recs}
        E, W = [e for e in E if e[1] in keep], [w for w in W if w[1] in keep]
    return E, W


def lint_all(v):
    E, W = [], []
    for slug, a, b in v.dupes:
        E.append(("duplicate-slug", slug, f"{a} and {b}"))
    reserved = set(v.types) | {t.collection for t in v.types.values()}
    for r in v.recs.values():
        if r.slug in reserved and not (r.type == "type" or (r.type == "map" and r.fm.get("kind") == "collection")):
            E.append(("reserved-slug", r.rel, f"'{r.slug}' names a type or collection"))
    maps_link = defaultdict(set)
    for r in v.recs.values():
        if r.type == "map":
            for t in r.links():
                maps_link[t].add(r.slug)
    for r in v.recs.values():
        if r.type == "type":
            continue
        t = v.types.get(r.type)
        if t is None:
            E.append(("unknown-type", r.rel, r.type or "(none)"))
            continue
        for k in t.required:
            if r.fm.get(k) in (None, "", []) and not (k == "title" and r.title):
                E.append(("missing-property", r.rel, k))
        if t.statuses and r.fm.get("status") and r.fm["status"] not in t.statuses:
            E.append(("bad-status", r.rel, r.fm["status"]))
        if t.kinds and r.fm.get("kind") and r.fm["kind"] not in t.kinds:
            E.append(("bad-kind", r.rel, r.fm["kind"]))
        for tl in r.links():
            if not v.get(tl):
                E.append(("broken-link", r.rel, tl))
        for rl in RELMD.findall(r.body):
            W.append(("relative-link", r.rel, rl))
        if r.type == "source" and r.fm.get("sha256") and sha(r.body.strip()) != r.fm["sha256"]:
            E.append(("source-changed", r.rel, "body no longer matches sha256"))
        if r.type == "note":
            n = words(current_text(r.body))
            if t.max_words and n > t.max_words:
                W.append(("not-atomic", r.rel, f"{n} words"))
            if not evidence_lines(r.body):
                W.append(("no-evidence", r.rel, ""))
            if not maps_link[r.slug] and r.fm.get("status") != "superseded":
                W.append(("orphan", r.rel, "no map links here"))
        if r.type in ("note", "report") and not r.fm.get("description") and r.type == "report":
            W.append(("no-description", r.rel, ""))
        late = v.due(r)
        if late is not None and r.fm.get("status") not in ("snapshot", "superseded"):
            W.append(("due", r.rel, f"{late} days past its {r.fm.get('volatility')} re-check"))
    for m in v.of("map"):
        for t in set(m.links()):
            x = v.get(t)
            if x is not None and x.fm.get("status") == "superseded":
                W.append(("map-links-superseded", m.rel, f"{t} -> {x.fm.get('superseded_by')}"))
    home = v.get("home")
    for m in v.of("map"):
        if m.fm.get("kind") == "topic" and home and m.slug not in home.links():
            W.append(("map-not-on-home", m.rel, ""))
    return E, W


# ---------------------------------------------------------------- review: the promotion queue
OPLINE = re.compile(r"^- \d{2}:\d{2} [a-z_]+ \|")


def phrases(text):
    out = []
    for line in strip_code(text).split("\n"):
        if OPLINE.match(line) or "(automated)" in line:
            continue
        line = LINK.sub(" ", line)
        tk = [t for t in re.findall(r"[a-z0-9]+", fold(line).lower())]
        for i in range(len(tk) - 1):
            a, b = tk[i], tk[i + 1]
            if a in STOP or b in STOP or a.isdigit() or b.isdigit() or len(a) < 3 or len(b) < 3:
                continue
            out.append(f"{a} {b}")
    return out


def review(v, limit=12):
    items = []
    for r in v.of("note", "report", "tool"):
        late = v.due(r)
        if late is not None and r.fm.get("status") not in ("snapshot", "superseded"):
            base = 3.5 if r.type == "note" else 2.5          # an idea people rely on outranks a document
            items.append((base + min(late, 365) / 60, "re-check", r.slug, f"{late} days overdue ({r.fm.get('volatility')})"))
    maps = v.of("map")
    in_map = {t for m in maps for t in m.links()}
    topic_maps = [m for m in maps if m.fm.get("kind") == "topic"]
    for r in v.of("note"):
        if r.slug not in in_map and r.fm.get("status") != "superseded":
            best = Index(topic_maps).search(r.title, k=1) if topic_maps else []
            items.append((2.5, "add-to-map", r.slug, f"suggested map: [[{best[0][1].slug}]]" if best else "no topic map fits; consider a new one"))
    cited = Counter(link_target(m) for n in v.of("note") for m in re.findall(r"\[\[[^\]]+\]\]", "\n".join(evidence_lines(n.body))))
    for m in maps:
        for t in set(m.links()):
            x = v.get(t)
            if x is not None and x.fm.get("status") == "superseded":
                items.append((4.0, "fix-map", m.slug, f"links superseded [[{t}]]; replace with {x.fm.get('superseded_by')}"))
    for r in v.of("report"):
        if r.fm.get("status") in ("superseded",):
            continue
        if not cited[r.slug] and words(r.body) > 800:
            inbound = sum(1 for o in v.recs.values() if r.slug in o.links() and o.type != "entry")
            items.append((1 + min(inbound, 5) * 0.4, "distill", r.slug, f"{words(r.body)} words, no note cites it, {inbound} inbound links"))
    for r in v.of("capture"):
        age = (today() - dt.date.fromisoformat(r.slug[:10])).days if re.match(r"\d{4}-\d{2}-\d{2}", r.slug) else 0
        if age >= 3:
            items.append((2 + age / 7, "triage", r.slug, f"{age} days in inbox"))
    # recurring themes (dreaming): frequency, diversity across records, recency
    seen, recent = defaultdict(set), defaultdict(lambda: dt.date.min)
    for r in v.of("entry", "capture", "report"):
        text = r.body if r.type != "report" else "\n".join([r.title] + re.findall(r"^#{2,3} (.+)$", r.body, re.M))
        d = str(r.fm.get("updated") or r.fm.get("created") or r.slug)[:10]
        for p in set(phrases(text)):
            seen[p].add(r.slug)
            try:
                recent[p] = max(recent[p], dt.date.fromisoformat(d))
            except ValueError:
                pass
    covered = " ".join(fold(x).lower() for n in v.of("note", "map") for x in [n.title, n.slug.replace("-", " ")] + as_list(n.fm.get("aliases")))
    themes = []
    mined = len({x for recs in seen.values() for x in recs}) or 1
    for p, recs in seen.items():
        if len(recs) < 3 or (mined >= 20 and len(recs) > 0.25 * mined):
            continue
        age = (today() - recent[p]).days if recent[p] != dt.date.min else 999
        score = len(recs) * 0.5 + (1.0 if age <= 30 else 0)
        themes.append((score, p, sorted(recs)))
    themes.sort(key=lambda x: (-x[0], x[1]))
    reports = v.of("report")
    clusters = []                         # phrases found in the same records are one theme
    for score, p, recs in themes:
        c = next((c for c in clusters if len(set(recs) & set(c[2])) >= 0.8 * min(len(recs), len(c[2]))), None)
        if c:
            c[3].append(p)
        else:
            clusters.append([score, p, recs, [p]])
    kept = []
    for score, p, recs, members in clusters:
        if any(m in covered for m in members):
            continue                      # a note or map already holds this theme
        rep = next((r for r in reports for m in members if m in fold(r.title).lower() or m in r.slug.replace("-", " ")), None)
        kept.append((score, p, recs, rep))
        if len(kept) == 5:
            break
    for score, p, recs, rep in kept:
        where = f"report [[{rep.slug}]] covers it; distill notes from it" if rep else "no note or report covers it"
        items.append((min(score, 6), "theme", p, f"in {len(recs)} records; {where}: " + ", ".join(recs[:4])))
    items.sort(key=lambda x: -x[0])
    per, out = Counter(), []
    for it in items:                       # at most 4 of a kind, so one backlog cannot hide the rest
        if per[it[1]] < 4:
            per[it[1]] += 1
            out.append(it)
    return out[:limit]


# ---------------------------------------------------------------- context packet for an agent
def context(v, slug, k=4):
    r = v.get(slug)
    if r is None:
        raise SystemExit(f"no record {slug}")
    parts, cur, buf = [], r.title, []
    for ln in r.body.split("\n"):
        if ln.startswith("## "):
            if buf:
                parts.append((cur, "\n".join(buf)))
            cur, buf = ln[3:].strip(), []
        else:
            buf.append(ln)
    if buf:
        parts.append((cur, "\n".join(buf)))
    already = [n.slug for n in v.of("note") if any(link_target(x) == r.slug for x in re.findall(r"\[\[[^\]]+\]\]", "\n".join(evidence_lines(n.body))))]
    sections = []
    for h, text in parts:
        if words(text) < 30:
            continue
        hits = same_idea(v, h + "\n" + text[:4000], k=k)
        sections.append({"heading": h, "words": words(text),
                         "existing_notes": [{"slug": x.slug, "title": x.title, "kind": x.fm.get("kind"), "score": round(s, 1)} for s, x in hits]})
    nt = v.types["note"]
    return {"record": r.slug, "path": r.rel, "type": r.type, "title": r.title,
            "notes_already_citing_this": already,
            "sections": sections,
            "maps": [{"slug": m.slug, "title": m.title} for m in v.of("map") if m.fm.get("kind") == "topic"],
            "note_contract": {"kinds": nt.kinds, "max_words": nt.max_words, "volatility": list(WINDOWS), "rules": nt.description},
            "ops": list(OPS)}


# ---------------------------------------------------------------- catalog, workflows
def catalog(v):
    out = v.root / ".pk" / "catalog.jsonl"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for r in sorted(v.recs.values(), key=lambda x: x.rel):
            f.write(json.dumps({"slug": r.slug, "id": r.fm.get("id"), "type": r.type, "kind": r.fm.get("kind"),
                                "path": r.rel, "title": r.title, "description": r.fm.get("description"),
                                "status": r.fm.get("status"), "checked": r.fm.get("checked"),
                                "projects": [link_target(x) for x in as_list(r.fm.get("projects"))],
                                "links": sorted(set(r.links()))}, ensure_ascii=False) + "\n")
    return out


DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def last_slot(schedule, at):
    s = schedule.split()
    if s[0] == "hourly":
        return at.replace(minute=0)
    hh, mm = map(int, s[-1].split(":"))
    slot = at.replace(hour=hh, minute=mm)
    if s[0] == "daily":
        return slot if slot <= at else slot - dt.timedelta(days=1)
    if s[0] == "weekly":
        back = (at.weekday() - DAYS.index(s[1][:3].lower())) % 7
        slot -= dt.timedelta(days=back)
        return slot if slot <= at else slot - dt.timedelta(days=7)
    raise ValueError(schedule)


def run_workflows(v, name=None, due_only=False, out=print):
    state_p = v.root / ".pk" / "state.json"
    state = json.loads(state_p.read_text()) if state_p.exists() else {}
    at, ran = now(), []
    for w in v.of("workflow"):
        if name and w.slug != name or w.fm.get("status") == "paused":
            continue
        last = state.get(w.slug)
        if due_only and last and dt.datetime.fromisoformat(last) >= last_slot(w.fm["schedule"], at):
            continue
        for step in as_list(w.fm.get("steps")):
            if step.startswith("agent:"):
                qp = v.root / ".pk" / "queue.jsonl"
                qp.parent.mkdir(exist_ok=True)
                with qp.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"at": at.isoformat(), "workflow": w.slug, "task": step[6:].strip()}) + "\n")
                out(f"[{w.slug}] queued for an agent session: {step[6:].strip()}")
            elif step in ("catalog", "lint", "review"):
                res = {"catalog": lambda: str(catalog(v)), "lint": lambda: "%d errors, %d warnings" % tuple(map(len, lint(v))),
                       "review": lambda: f"{len(review(v))} items"}[step]()
                out(f"[{w.slug}] {step}: {res}")
            else:
                out(f"[{w.slug}] refused step '{step}': only catalog, lint, review or agent: run on a schedule")
        state[w.slug] = at.isoformat()
        ran.append(w.slug)
    state_p.parent.mkdir(exist_ok=True)
    state_p.write_text(json.dumps(state, indent=1))
    return ran


# ---------------------------------------------------------------- init, capture, ingest
def init(root):
    root = Path(root)
    (root / "types").mkdir(parents=True, exist_ok=True)
    for p in (HERE / "types").glob("*.md"):
        (root / "types" / p.name).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    v = Vault(root)
    cols = sorted({t.collection for t in v.types.values()} - {"journal"}) + ["journal"]
    for c in cols:
        (root / c).mkdir(exist_ok=True)
        if c != "maps" and not (root / "maps" / f"{c}.md").exists():
            (root / "maps").mkdir(exist_ok=True)
            (root / "maps" / f"{c}.md").write_text(dump_fm({"type": "map", "kind": "collection", "title": c.capitalize()}) +
                f"\n# {c.capitalize()}\n\nEvery record in `{c}/`.\n\n```base\nfilters:\n  and:\n    - file.inFolder(\"{c}\")\nviews:\n  - type: table\n    name: All\n```\n", encoding="utf-8")
    if not (root / "Home.md").exists():
        (root / "Home.md").write_text(dump_fm({"type": "map", "kind": "home", "title": "Home"}) + "\n# Home\n\n## Collections\n" +
            "\n".join(f"- [[{c}]]" for c in cols if c != "maps") + "\n\n## Topic maps\n", encoding="utf-8")
    (root / ".gitignore").write_text(".pk/\n", encoding="utf-8")
    return root


def capture(v, text):
    slug = f"{now().strftime('%Y-%m-%d-%H%M')}-{slugify(text, 40)}"
    p = v.root / "inbox" / f"{slug}.md"
    p.parent.mkdir(exist_ok=True)
    p.write_text(dump_fm({"type": "capture", "created": today().isoformat()}) + "\n" + text.strip() + "\n", encoding="utf-8")
    return p


def ingest(v, path, kind, title=None, origin=None):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    fm0, body = split_doc(text)
    title = title or fm0.get("title") or (re.search(r"^# (.+)$", body, re.M) or [None, Path(path).stem])[1]
    slug = slugify(title)
    if v.get(slug):
        raise SystemExit(f"'{slug}' exists; a source is captured once")
    fm = {"id": "pk-" + sha(body)[:10], "type": "source", "kind": kind, "title": title,
          "origin": origin or str(path), "captured": today().isoformat(), "sha256": sha(body.strip())}
    rel = v.compute_path("source", slug, fm)
    r = Rec(v.root / rel, rel, fm, body)
    v.save(r)
    v.recs[slug] = r
    log_line(v, "ingest", slug, kind)
    v.save(v.get(today().isoformat()))
    return rel


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="pk2", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-C", dest="vault", default=os.environ.get("PK_VAULT", "."))
    ap.add_argument("--json", action="store_true")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("init").add_argument("dir")
    s = sp.add_parser("search"); s.add_argument("query"); s.add_argument("--type", action="append")
    sp.add_parser("context").add_argument("slug")
    sp.add_parser("apply").add_argument("plan")
    sp.add_parser("capture").add_argument("text")
    i = sp.add_parser("ingest"); i.add_argument("file"); i.add_argument("--kind", default="article")
    i.add_argument("--title"); i.add_argument("--origin")
    li = sp.add_parser("lint"); li.add_argument("slugs", nargs="*", help="limit to these records")
    sp.add_parser("review")
    sp.add_parser("catalog")
    sp.add_parser("help")
    sp.add_parser("backlinks").add_argument("slug")
    rn = sp.add_parser("run"); rn.add_argument("name", nargs="?"); rn.add_argument("--due", action="store_true")
    qu = sp.add_parser("queue"); qu.add_argument("--clear", action="store_true")
    a = ap.parse_args(argv)
    J = lambda x: print(json.dumps(x, ensure_ascii=False, indent=1))

    if a.cmd == "help":
        ap.print_help()
        return 0
    if a.cmd == "init":
        print(f"created {init(a.dir)}")
        return 0
    v = Vault(a.vault)
    if a.cmd == "search":
        pool = v.of(*a.type) if a.type else list(v.recs.values())
        res = [{"slug": r.slug, "type": r.type, "title": r.title, "score": round(s, 2)} for s, r in Index(pool).search(a.query)]
        J(res) if a.json else [print(f"{x['score']:6.2f}  {x['type']:<8} {x['slug']}") for x in res]
    elif a.cmd == "context":
        J(context(v, a.slug))
    elif a.cmd == "apply":
        plan = json.loads(Path(a.plan).read_text() if a.plan != "-" else sys.stdin.read())
        try:
            done = apply_plan(v, plan)
        except PlanError as e:
            print(f"refused, nothing written: {e}", file=sys.stderr)
            return 2
        for op, slug in done:
            print(f"{op:<12} {slug}")
        E, W = touched_findings(v.root, done)
        for lvl, xs in (("E", E), ("W", W)):
            for code, rel, d in xs:
                print(f"  {lvl} {code} {rel} {d}")
    elif a.cmd == "capture":
        print(capture(v, a.text).relative_to(v.root))
    elif a.cmd == "ingest":
        print(ingest(v, a.file, a.kind, a.title, a.origin))
    elif a.cmd == "lint":
        E, W = lint(v, only=[x.lower() for x in a.slugs] if a.slugs else None)
        if a.json:
            J({"errors": E, "warnings": W})
        else:
            for lvl, xs in (("E", E), ("W", W)):
                for code, rel, d in xs:
                    print(f"{lvl} {code:<16} {rel}  {d}")
            print(f"{len(E)} errors, {len(W)} warnings")
        return 1 if E else 0
    elif a.cmd == "review":
        res = review(v)
        J(res) if a.json else [print(f"{s:5.1f}  {kind:<10} {x}  — {d}") for s, kind, x, d in res]
    elif a.cmd == "catalog":
        print(catalog(v))
    elif a.cmd == "backlinks":
        for r in v.recs.values():
            if a.slug.lower() in r.links():
                print(f"{r.type:<8} {r.slug}")
    elif a.cmd == "run":
        run_workflows(v, a.name, a.due)
    elif a.cmd == "queue":
        qp = v.root / ".pk" / "queue.jsonl"
        tasks = [json.loads(x) for x in qp.read_text().splitlines()] if qp.exists() else []
        latest = {}
        for t in tasks:                    # one pending entry per workflow task, newest wins
            latest[(t["workflow"], t["task"])] = t
        for t in latest.values():
            print(f"{t['at']}  [{t['workflow']}] {t['task']}")
        if a.clear and qp.exists():
            qp.unlink()
    return 0


if __name__ == "__main__":
    sys.exit(main())
