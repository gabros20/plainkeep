//! A realistic synthetic vault: long-tail note sizes, Zipf vocabulary, ~5 links per note (some
//! unresolved, some ambiguous), tags, headings, ^anchors and some unicode. Deterministic from a seed.
use pkf_codec::{canonical, Header, Value};
use std::path::Path;

pub struct Rng(u64);
impl Rng {
    pub fn new(seed: u64) -> Rng {
        Rng(seed.wrapping_mul(0x9E3779B97F4A7C15) ^ 0xD1B54A32D192ED03)
    }
    pub fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    pub fn f(&mut self) -> f64 {
        (self.next() >> 11) as f64 / (1u64 << 53) as f64
    }
    pub fn below(&mut self, n: usize) -> usize {
        (self.next() % n.max(1) as u64) as usize
    }
    pub fn range(&mut self, lo: usize, hi: usize) -> usize {
        lo + self.below(hi - lo + 1)
    }
    pub fn chance(&mut self, p: f64) -> bool {
        self.f() < p
    }
    pub fn normal(&mut self) -> f64 {
        let (u1, u2) = (self.f().max(1e-12), self.f());
        (-2.0 * u1.ln()).sqrt() * (2.0 * std::f64::consts::PI * u2).cos()
    }
}

const COMMON: &str = "the of and to in is that for it as with was on be by this are or from at an but not have had which one you all can their more has were been would there when who will we they about into than them other some time could these two may first then do any like my now over such our only its new out also after use many most made even well because people how work part where much should year back make";

pub struct Vocab {
    pub words: Vec<String>,
    cdf: Vec<f64>,
}

impl Vocab {
    pub fn new(size: usize, seed: u64) -> Vocab {
        let mut rng = Rng::new(seed ^ 0xABCDEF);
        let mut words: Vec<String> = COMMON.split(' ').map(String::from).collect();
        let cons = ["b", "c", "d", "f", "g", "h", "j", "k", "l", "m", "n", "p", "r", "s", "t", "v", "w", "z", "", "", "", "st", "tr", "ch", "sh"];
        let vows = ["a", "e", "i", "o", "u", "ea", "ou", "io", "ai"];
        let tail = ["", "", "", "n", "r", "s", "t", "l", "nd", "m"];
        let mut seen: std::collections::HashSet<String> = words.iter().cloned().collect();
        while words.len() < size {
            let syl = if rng.chance(0.45) { 1 } else if rng.chance(0.65) { 2 } else { 3 };
            let mut w = String::new();
            for _ in 0..syl {
                w.push_str(cons[rng.below(cons.len())]);
                w.push_str(vows[rng.below(vows.len())]);
                w.push_str(tail[rng.below(tail.len())]);
            }
            if seen.insert(w.clone()) {
                words.push(w);
            }
        }
        let mut cdf = Vec::with_capacity(size);
        let mut acc = 0.0;
        for r in 1..=size {
            acc += 1.0 / (r as f64).powf(1.05);
            cdf.push(acc);
        }
        let tot = acc;
        for c in cdf.iter_mut() {
            *c /= tot;
        }
        Vocab { words, cdf }
    }
    pub fn pick(&self, rng: &mut Rng) -> &str {
        let u = rng.f();
        let i = self.cdf.partition_point(|&c| c < u).min(self.words.len() - 1);
        &self.words[i]
    }
    pub fn at(&self, rank: usize) -> &str {
        &self.words[rank.min(self.words.len() - 1)]
    }
}

const GENERIC: [&str; 7] = ["index", "readme", "notes", "todo", "summary", "overview", "meeting"];
const AREAS: [&str; 24] = [
    "projects/alpha", "projects/beta", "projects/gamma", "projects/delta", "areas/health", "areas/finance", "areas/career",
    "areas/home", "reading/books", "reading/papers", "reading/articles", "ideas", "journal/2025", "journal/2026", "meetings/weekly",
    "meetings/1on1", "people", "tools", "recipes", "travel", "learning/rust", "learning/ml", "learning/design", "inbox",
];
const UNI: [&str; 12] = ["café au lait", "naïve approach", "日本語のメモ", "Über-Konzept", "résumé", "🙂 works", "straße", "Ελληνικά", "mañana", "东京", "façade", "☕ break"];
const STATUS: [&str; 5] = ["draft", "active", "done", "archived", "someday"];
const KIND: [&str; 6] = ["idea", "reference", "log", "project", "meeting", "person"];
const AUTHORS: [&str; 8] = ["Ada Quill", "Bo Marren", "Chen Li", "Dara O'Neil", "Eli Stroud", "Fay Norris", "Gus Pell", "Hana Ito"];

pub struct NoteSpec {
    pub slug: String,
    pub folder: &'static str,
    pub title: String,
}

fn sentence(v: &Vocab, rng: &mut Rng, out: &mut String) {
    let n = rng.range(7, 22);
    for i in 0..n {
        let w = v.pick(rng);
        if i == 0 {
            let mut cs = w.chars();
            if let Some(c) = cs.next() {
                out.extend(c.to_uppercase());
                out.push_str(cs.as_str());
            }
        } else {
            out.push(' ');
            out.push_str(w);
        }
    }
    out.push('.');
}

fn link_text(rng: &mut Rng, target: &str, v: &Vocab) -> String {
    let k = rng.f();
    if k < 0.70 {
        format!("[[{target}]]")
    } else if k < 0.82 {
        format!("[[{target}|{}]]", v.pick(rng))
    } else if k < 0.92 {
        format!("[[{target}#{} {}]]", v.pick(rng), v.pick(rng))
    } else {
        format!("[[{target}#^{:06x}]]", rng.next() & 0xFFFFFF)
    }
}

/// Plan the note names first so links can point at real (and unreal) targets.
pub fn plan(n: usize, v: &Vocab, rng: &mut Rng) -> Vec<NoteSpec> {
    let mut used = std::collections::HashSet::new();
    let mut specs = Vec::with_capacity(n);
    for i in 0..n {
        let folder = AREAS[rng.below(AREAS.len())];
        let (slug, title) = if rng.chance(0.03) {
            let g = GENERIC[rng.below(GENERIC.len())];
            (g.to_string(), format!("{} {}", g, v.pick(rng)))
        } else {
            let k = rng.range(2, 4);
            let words: Vec<&str> = (0..k).map(|_| v.pick(rng)).collect();
            (format!("{}-{:05}", words.join("-"), i), words.join(" "))
        };
        let mut folder = folder;
        let mut tries = 0;
        while !used.insert((folder, slug.clone())) {
            folder = AREAS[rng.below(AREAS.len())];
            tries += 1;
            if tries > 40 {
                break;
            }
        }
        if tries > 40 {
            // give up on this generic name: make it unique instead
            let s2 = format!("{slug}-{i}");
            used.insert((folder, s2.clone()));
            specs.push(NoteSpec { slug: s2, folder, title });
            continue;
        }
        specs.push(NoteSpec { slug, folder, title });
    }
    specs
}

pub struct NoteOut {
    pub path: String,
    pub header: Header,
    pub body: String,
}

pub fn make_note(i: usize, specs: &[NoteSpec], v: &Vocab, rng: &mut Rng) -> NoteOut {
    let spec = &specs[i];
    // size: log-normal, median ~2.3 KB, clamped to 0.5 .. 20 KB
    let target = (2300.0 * (0.95 * rng.normal()).exp()).clamp(500.0, 20_000.0) as usize;
    let n_links = ((target as f64 / 2300.0) * 2.7 * (0.6 + 0.8 * rng.f())).round() as usize;
    let link_to = |rng: &mut Rng| -> String {
        if rng.chance(0.08) {
            format!("ghost-{}-{}", v.at(500 + rng.below(8000)), rng.below(2000))
        } else {
            // preferential attachment: low indices are hubs
            let u = rng.f();
            let j = ((specs.len() as f64) * u.powf(2.2)) as usize % specs.len();
            specs[j].slug.clone()
        }
    };
    let mut body = String::with_capacity(target + 512);
    body.push_str(&format!("# {}\n\n", spec.title));
    let mut links_left = n_links;
    let mut sections = 0;
    let est_blocks = (target / 380).max(1);
    let mut block = 0;
    while body.len() < target {
        block += 1;
        let k = rng.f();
        if k < 0.12 && block > 1 {
            sections += 1;
            body.push_str(&format!("## {} {}\n\n", v.pick(rng), v.pick(rng)));
            continue;
        }
        if k < 0.22 {
            for _ in 0..rng.range(3, 6) {
                body.push_str("- ");
                sentence(v, rng, &mut body);
                if links_left > 0 && rng.chance(0.3) {
                    body.push(' ');
                    body.push_str(&{ let t = link_to(rng); link_text(rng, &t, v) });
                    links_left -= 1;
                }
                body.push('\n');
            }
            body.push('\n');
            continue;
        }
        if k < 0.26 {
            for j in 1..=rng.range(3, 5) {
                body.push_str(&format!("{j}. "));
                sentence(v, rng, &mut body);
                body.push('\n');
            }
            body.push('\n');
            continue;
        }
        if k < 0.29 {
            body.push_str("> ");
            sentence(v, rng, &mut body);
            body.push_str("\n\n");
            continue;
        }
        if k < 0.32 {
            body.push_str("```rust\nfn ");
            body.push_str(v.at(300 + rng.below(100)));
            body.push_str("() { let x = vec![1, 2, 3]; /* [[not-a-link]] #notatag */ }\n```\n\n");
            continue;
        }
        // paragraph
        for _ in 0..rng.range(3, 6) {
            sentence(v, rng, &mut body);
            body.push(' ');
            if links_left > 0 && rng.chance((links_left as f64 / (est_blocks.saturating_sub(block)).max(1) as f64).min(0.9)) {
                body.push_str("See ");
                body.push_str(&{ let t = link_to(rng); link_text(rng, &t, v) });
                body.push_str(". ");
                links_left -= 1;
            }
        }
        if rng.chance(0.08) {
            body.push_str(UNI[rng.below(UNI.len())]);
            body.push_str(". ");
        }
        if rng.chance(0.06) {
            body.push_str(&format!("#{} ", v.at(100 + rng.below(300))));
        }
        while body.ends_with(' ') {
            body.pop();
        }
        if rng.chance(0.10) {
            body.push_str(&format!(" ^{:06x}", rng.next() & 0xFFFFFF));
        }
        body.push_str("\n\n");
    }
    while links_left > 0 {
        body.push_str(&format!("- Related: {}\n", { let t = link_to(rng); link_text(rng, &t, v) }));
        links_left -= 1;
    }
    let _ = sections;

    // header: 6 .. 15 keys
    let mut h = Header::new();
    h.set("type", Value::Str("note".into()));
    h.set("id", Value::Str(format!("pk_{:012x}", i)));
    h.set("title", Value::Str(spec.title.clone()));
    let y = 2024 + rng.below(3);
    let (m, d) = (1 + rng.below(12), 1 + rng.below(28));
    h.set("created", Value::Str(format!("{y}-{m:02}-{d:02}")));
    h.set("updated", Value::Str(format!("{y}-{m:02}-{d:02}T{:02}:{:02}:00Z", rng.below(24), rng.below(60))));
    let extra = rng.range(1, 10);
    let mut pool: Vec<usize> = (0..15).collect();
    for _ in 0..extra {
        let pick = pool.swap_remove(rng.below(pool.len()));
        match pick {
            0 => h.set("status", Value::Str(STATUS[rng.below(5)].into())),
            1 => h.set("kind", Value::Str(KIND[rng.below(6)].into())),
            2 => {
                let k = rng.range(1, 5);
                let tags: Vec<Value> = (0..k).map(|_| Value::Str(v.at(100 + rng.below(300)).to_string())).collect();
                h.set("tags", Value::List(tags))
            }
            3 => h.set("aliases", Value::List(vec![Value::Str(format!("{} {}", v.pick(rng), v.pick(rng)))])),
            4 => h.set("source", Value::Str(format!("https://example.com/{}/{}?ref={}#s{}", v.pick(rng), rng.below(100000), v.pick(rng), rng.below(9)))),
            5 => h.set("author", Value::Str(AUTHORS[rng.below(8)].into())),
            6 => h.set("rating", Value::Num(format!("{}.{}", rng.range(1, 4), rng.below(10)).trim_end_matches(".0").to_string())),
            7 => h.set("priority", Value::Num(rng.range(1, 5).to_string())),
            8 => h.set("project", Value::Str(format!("[[{}]]", specs[rng.below(specs.len().min(300))].slug))),
            9 => h.set("up", Value::Str(format!("[[{}]]", specs[rng.below(specs.len().min(300))].slug))),
            10 => h.set("related", Value::List((0..rng.range(1, 3)).map(|_| Value::Str(format!("[[{}]]", link_to(rng)))).collect())),
            11 => h.set("due", Value::Str(format!("{}-{:02}-{:02}", y + 1, 1 + rng.below(12), 1 + rng.below(28)))),
            12 => {
                let mut s = String::new();
                sentence(v, rng, &mut s);
                h.set("summary", Value::Str(format!("{s} (draft: {})", v.pick(rng))))
            }
            13 => h.set("area", Value::Str(spec.folder.split('/').next().unwrap().into())),
            _ => h.set("version", Value::Str(format!("{}.{}.{}", rng.below(3), rng.below(10), rng.below(20)))),
        }
    }
    NoteOut { path: format!("notes/{}/{}.md", spec.folder, spec.slug), header: h, body }
}

pub fn write_vault_basics(root: &Path, extra_types: &[(&str, &str)]) {
    let mk = |p: &str, h: Header, b: &str| {
        let path = root.join(p);
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        std::fs::write(path, canonical(&h, b).unwrap()).unwrap();
    };
    let s = |x: &str| Value::Str(x.to_string());
    let hd = |v: Vec<(&str, Value)>| Header(v.into_iter().map(|(k, v)| (k.to_string(), v)).collect());
    mk("vault.md", hd(vec![("type", s("vault")), ("id", s("pk_vault")), ("format", s("0.3"))]), "Benchmark vault.");
    mk("types/note.md", hd(vec![("type", s("type")), ("id", s("pk_t_note")), ("name", s("note")), ("collection", s("notes"))]), "A note.");
    for (name, storage) in extra_types {
        let mut v = vec![("type", s("type")), ("id", s(&format!("pk_t_{name}"))), ("name", s(name)), ("collection", s(&format!("{name}s")))];
        if !storage.is_empty() {
            v.push(("storage", s(storage)));
        }
        mk(&format!("types/{name}.md"), hd(v), "Bench type.");
    }
}

pub fn gen_notes(root: &Path, n: usize, seed: u64) -> usize {
    let v = Vocab::new(30_000, seed);
    let mut rng = Rng::new(seed);
    let specs = plan(n, &v, &mut rng);
    write_vault_basics(root, &[]);
    let mut bytes = 0;
    for i in 0..n {
        let note = make_note(i, &specs, &v, &mut rng);
        let text = canonical(&note.header, &note.body).unwrap();
        bytes += text.len();
        let p = root.join(&note.path);
        std::fs::create_dir_all(p.parent().unwrap()).unwrap();
        std::fs::write(p, text).unwrap();
    }
    bytes
}
