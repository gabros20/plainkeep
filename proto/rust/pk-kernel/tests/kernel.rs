//! Port of test_kernel.py's Commit tests, run against the Rust kernel: a real process is killed at
//! every checkpoint of a mixed commit and of relocation in both directions, then recovered twice.
use pk_kernel::durable::Durability;
use pk_kernel::model::*;
use pk_kernel::Kernel;
use pkf_codec::{self as codec, Header, Value};
use std::path::{Path, PathBuf};
use std::process::Command;

fn hdr(pairs: Vec<(&str, Value)>) -> Header {
    Header(pairs.into_iter().map(|(k, v)| (k.to_string(), v)).collect())
}
fn s(x: &str) -> Value {
    Value::Str(x.to_string())
}

fn write(root: &Path, path: &str, h: Header, body: &str) {
    let p = root.join(path);
    std::fs::create_dir_all(p.parent().unwrap()).unwrap();
    std::fs::write(p, codec::canonical(&h, body).unwrap()).unwrap();
}

fn make_vault() -> PathBuf {
    let d = std::env::temp_dir().join(format!("pk-kernel-test-{}-{}", std::process::id(), rand_id()));
    let root = d.join("vault");
    write(&root, "vault.md", hdr(vec![("type", s("vault")), ("id", s("pk_vault")), ("format", s("0.3"))]), "Test vault.");
    write(&root, "types/note.md", hdr(vec![("type", s("type")), ("id", s("pk_t_note")), ("name", s("note")), ("collection", s("notes"))]), "One idea.");
    write(
        &root,
        "types/bookmark.md",
        hdr(vec![("type", s("type")), ("id", s("pk_t_bm")), ("name", s("bookmark")), ("collection", s("bookmarks")), ("properties", Value::List(vec![s("origin: url"), s("price: number")]))]),
        "A saved link.",
    );
    write(&root, "notes/first-idea.md", hdr(vec![("type", s("note")), ("id", s("pk_n1")), ("title", s("First idea"))]), "# First idea\n\nSee [[post-1]].\n\n## Evidence\n\n- 2026-11-25 · [[post-2]] · shows it\n");
    for i in 1..=3 {
        write(
            &root,
            &format!("bookmarks/post-{i}.md"),
            hdr(vec![
                ("type", s("bookmark")),
                ("id", s(&format!("pk_b{i}"))),
                ("title", s(&format!("Post {i}"))),
                ("origin", s(&format!("https://x.com/a/{i}"))),
                ("price", Value::Num("9007199254740993".into())),
                ("tags", Value::List(vec![s("ai")])),
            ]),
            &format!("# Post {i}\n\nText {i}.\n"),
        );
    }
    root
}

fn rand_id() -> u64 {
    use std::time::{SystemTime, UNIX_EPOCH};
    static N: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    SystemTime::now().duration_since(UNIX_EPOCH).unwrap().subsec_nanos() as u64 * 1000 + N.fetch_add(1, std::sync::atomic::Ordering::SeqCst)
}

fn kernel(root: &Path) -> Kernel {
    Kernel::open(root, Durability::NONE).unwrap()
}

type Snap = std::collections::BTreeMap<String, (String, String, String)>;
fn snapshot(root: &Path) -> (Snap, Vec<(String, String, String)>) {
    let v = kernel(root).scan_all().unwrap();
    let mut m = Snap::new();
    for (id, c) in &v.recs {
        m.insert(id.clone(), (c.store.as_str().to_string(), c.path.clone(), codec::content_hash(&c.header, &c.body).unwrap()));
    }
    (m, v.errors)
}

fn crash(root: &Path, args: &[&str], point: &str) -> i32 {
    let bin = env!("CARGO_BIN_EXE_pk-kernel");
    let st = Command::new(bin).arg(root).args(args).env("PK_CRASH_AT", point).env("PK_DURABILITY", "none").status().unwrap();
    st.code().unwrap_or(-1)
}

fn is_refused(r: Result<pk_kernel::kernel::View, KError>) -> bool {
    matches!(r, Err(KError::Refused(_)))
}

#[test]
fn a_stale_base_writes_nothing() {
    let root = make_vault();
    let mut k = kernel(&root);
    let v = k.scan_all().unwrap();
    let n = &v.recs["pk_n1"];
    let mut stale = Kernel::put(n, "pk_n1", n.header.clone(), "changed");
    stale.base = Some("0".repeat(64));
    let b = &v.recs["pk_b1"];
    let good = Kernel::put(b, "pk_b1", b.header.clone(), "also changed");
    let before = snapshot(&root);
    assert!(matches!(k.commit(vec![good, stale]), Err(KError::Refused(_))));
    assert_eq!(snapshot(&root), before);
}

#[test]
fn mixed_changeset_survives_a_crash_at_every_point() {
    for point in ["after-intent", "after-table", "after-file-1"] {
        let root = make_vault();
        kernel(&root).relocate("bookmark", Store::Table).unwrap();
        assert_eq!(crash(&root, &["commit-demo"], point), 137, "{point}");
        assert!(is_refused(kernel(&root).scan_all()), "readers see the interruption, not half of it ({point})");
        assert_eq!(kernel(&root).recover().unwrap(), 1, "{point}");
        let first = snapshot(&root);
        assert_eq!(kernel(&root).recover().unwrap(), 0, "{point}");
        assert_eq!(snapshot(&root), first, "{point}: recovery is idempotent");
        assert!(first.1.is_empty(), "{point}: no duplicates/errors: {:?}", first.1);
        let v = kernel(&root).scan_all().unwrap();
        assert!(v.recs["pk_n1"].body.ends_with("Added line.\n"), "{point}");
        assert_eq!(v.recs["pk_b1"].header.get_str("title"), Some("Post 1, renamed"), "{point}");
        assert_eq!(v.recs["pk_b1"].store, Store::Table, "{point}");
    }
}

#[test]
fn relocation_survives_a_crash_at_every_point_both_ways() {
    let points = ["after-intent", "after-table", "after-file-1", "after-file-2", "after-file-3", "after-file-4"];
    for to in ["table", "files"] {
        for point in points {
            let root = make_vault();
            if to == "files" {
                kernel(&root).relocate("bookmark", Store::Table).unwrap();
            }
            let before = snapshot(&root);
            assert_eq!(crash(&root, &["relocate", "bookmark", to], point), 137, "{to} {point}");
            kernel(&root).recover().unwrap();
            let (after, errors) = snapshot(&root);
            assert!(errors.is_empty(), "{to} {point}: {errors:?}");
            assert_eq!(kernel(&root).storage("bookmark").unwrap(), Store::parse(to), "{to} {point}");
            for rid in ["pk_b1", "pk_b2", "pk_b3"] {
                assert_eq!(after[rid].0, to, "{to} {point}");
                assert_eq!(after[rid].2, before.0[rid].2, "{to} {point}: content unchanged");
            }
            assert_eq!(kernel(&root).recover().unwrap(), 0);
            assert_eq!(snapshot(&root).0, after, "{to} {point}: second recovery is a no-op");
        }
    }
}

#[test]
fn an_editor_saving_mid_commit_keeps_both_versions() {
    let root = make_vault();
    let editor = "# First idea\n\nTyped in the editor.\n";
    let mut k = kernel(&root);
    let r2 = root.clone();
    k.set_hook(move |point, ch| {
        if point == "before-rename" {
            if let Some(ch) = ch {
                if ch.id == "pk_n1" {
                    write(&r2, "notes/first-idea.md", ch.header.clone().unwrap(), editor);
                }
            }
        }
    });
    let v = k.scan_all().unwrap();
    let n = &v.recs["pk_n1"];
    k.commit(vec![Kernel::put(n, "pk_n1", n.header.clone(), "# First idea\n\nWritten by the agent.\n")]).unwrap();
    let v = kernel(&root).scan_all().unwrap();
    assert!(v.errors.is_empty(), "{:?}", v.errors);
    assert_eq!(v.recs["pk_n1"].body.trim(), editor.trim());
    let copies: Vec<_> = v.recs.values().filter(|c| c.header.get_str("conflict_of") == Some("[[first-idea]]")).collect();
    assert_eq!(copies.len(), 1);
    assert!(copies[0].body.contains("Written by the agent."));
}

#[test]
fn a_sql_tool_writing_mid_commit_keeps_both_versions() {
    let root = make_vault();
    kernel(&root).relocate("bookmark", Store::Table).unwrap();
    let mut k = kernel(&root);
    let r2 = root.clone();
    k.set_hook(move |point, _| {
        if point == "before-table" {
            let con = rusqlite::Connection::open(r2.join("vault.sqlite")).unwrap();
            con.execute("UPDATE records SET body = 'From a SQL tool.\n' WHERE id = 'pk_b1'", []).unwrap();
        }
    });
    let v = k.scan_all().unwrap();
    let b = &v.recs["pk_b1"];
    k.commit(vec![Kernel::put(b, "pk_b1", b.header.clone(), "From the engine.\n")]).unwrap();
    let v = kernel(&root).scan_all().unwrap();
    assert_eq!(v.recs["pk_b1"].body, "From a SQL tool.\n");
    assert!(v.recs.values().any(|c| c.body == "From the engine.\n" && c.store == Store::Table));
}

#[test]
fn an_edit_made_in_sql_is_noticed_and_old_bases_are_refused() {
    let root = make_vault();
    kernel(&root).relocate("bookmark", Store::Table).unwrap();
    let mut k = kernel(&root);
    let v = k.scan_all().unwrap();
    let con = rusqlite::Connection::open(root.join("vault.sqlite")).unwrap();
    con.execute("UPDATE records SET header = json_set(header, '$.title', 'Edited in SQL') WHERE id = 'pk_b2'", []).unwrap();
    let v2 = kernel(&root).scan_all().unwrap();
    assert_eq!(v2.errors.iter().map(|e| e.0.as_str()).collect::<Vec<_>>(), vec!["external-edit"]);
    let b2 = &v.recs["pk_b2"];
    assert!(matches!(k.commit(vec![Kernel::put(b2, "pk_b2", b2.header.clone(), "stale")]), Err(KError::Refused(_))));
}

#[test]
fn the_same_id_in_both_stores_is_reported_not_hidden() {
    let root = make_vault();
    let k = kernel(&root);
    let v = k.scan_all().unwrap();
    let b = &v.recs["pk_b1"];
    let ch = Change { op: Op::Put, id: "pk_b1".into(), slug: "post-1-copy".into(), path: "bookmarks/post-1-copy.md".into(), header: Some(b.header.clone()), body: Some(b.body.clone()), base: None, store: Some(Store::Table) };
    assert!(k.table.cas(&ch).unwrap());
    let v = kernel(&root).scan_all().unwrap();
    assert!(v.errors.iter().any(|e| e.0 == "duplicate-id"));
}

#[test]
fn two_writers_on_the_same_base() {
    let root = make_vault();
    let barrier = std::sync::Arc::new(std::sync::Barrier::new(2));
    let handles: Vec<_> = ["A", "B"]
        .into_iter()
        .map(|t| {
            let (root, barrier) = (root.clone(), barrier.clone());
            std::thread::spawn(move || {
                let mut k = kernel(&root);
                let v = k.scan_all().unwrap();
                let n = &v.recs["pk_n1"];
                let ch = Kernel::put(n, "pk_n1", n.header.clone(), t);
                barrier.wait();
                k.commit(vec![ch]).is_ok()
            })
        })
        .collect();
    let mut r: Vec<bool> = handles.into_iter().map(|h| h.join().unwrap()).collect();
    r.sort();
    assert_eq!(r, vec![false, true]);
}

#[test]
fn the_index_follows_commits_and_matches_a_full_rebuild() {
    let root = make_vault();
    let mut k = kernel(&root);
    k.rebuild_index().unwrap();
    assert_eq!(k.index.count("records").unwrap(), 7);
    assert_eq!(k.index.backlinks("pk_b1").unwrap(), vec!["notes/first-idea.md"]);
    let v = k.scan_all().unwrap();
    let n = &v.recs["pk_n1"];
    k.commit(vec![Kernel::put(n, "pk_n1", n.header.clone(), "# First idea\n\nNow about [[post-3]] and [[missing-note]] #rust.\n")]).unwrap();
    assert_eq!(k.index.backlinks("pk_b1").unwrap(), Vec::<String>::new());
    assert_eq!(k.index.backlinks("pk_b3").unwrap(), vec!["notes/first-idea.md"]);
    assert_eq!(k.index.unresolved(10).unwrap(), vec![("notes/first-idea.md".to_string(), "missing-note".to_string())]);
    assert_eq!(k.index.search("rust", None, 5).unwrap().len(), 1);
    // relocating a collection keeps the index consistent
    k.relocate("bookmark", Store::Table).unwrap();
    let live = k.index.stats().unwrap();
    let mut k2 = kernel(&root);
    k2.rebuild_index().unwrap();
    assert_eq!(live, k2.index.stats().unwrap(), "live index == full rebuild");
    // a conformance check on every row
    let a: Vec<String> = k.index.con.prepare("SELECT id||path||store||rev FROM records ORDER BY id").unwrap().query_map([], |r| r.get(0)).unwrap().map(|x| x.unwrap()).collect();
    let b: Vec<String> = k2.index.con.prepare("SELECT id||path||store||rev FROM records ORDER BY id").unwrap().query_map([], |r| r.get(0)).unwrap().map(|x| x.unwrap()).collect();
    assert_eq!(a, b);
}

#[test]
fn reconcile_picks_up_outside_edits() {
    let root = make_vault();
    let mut k = kernel(&root);
    k.rebuild_index().unwrap();
    let st = k.reconcile().unwrap();
    assert_eq!((st.reindexed, st.removed), (0, 0));
    write(&root, "notes/new.md", hdr(vec![("type", s("note")), ("id", s("pk_new")), ("title", s("New"))]), "Hello [[first-idea]].");
    std::fs::remove_file(root.join("bookmarks/post-3.md")).unwrap();
    let st = k.reconcile().unwrap();
    assert_eq!((st.reindexed, st.removed), (1, 1));
    assert_eq!(k.index.count("records").unwrap(), 7);
}

// ---------------------------------------------------------------- Python <-> Rust interchange
// The txlog format and the SQLite schema are shared, so a process of one implementation can die
// mid-commit and the other can finish the job.
const PY_RUNNER: &str = r#"
import sys; sys.path.insert(0, sys.argv[1])
from kernel import Kernel
k = Kernel(sys.argv[2])
what = sys.argv[3]
if what.startswith("relocate:"):
    k.relocate("bookmark", what.split(":")[1])
elif what == "recover":
    print(k.recover())
else:
    recs, _ = k.index()
    n, b = recs["pk_n1"], recs["pk_b1"]
    k.commit([k.put(n, n["header"], n["body"] + "\nAdded line.\n"),
              k.put(b, dict(b["header"], title="Post 1, renamed"), b["body"])])
"#;

fn py_dir() -> String {
    format!("{}/../../kernel", env!("CARGO_MANIFEST_DIR"))
}
fn have_python() -> bool {
    Command::new("python3").arg("--version").output().map(|o| o.status.success()).unwrap_or(false)
}
fn py(root: &Path, what: &str, point: Option<&str>) -> i32 {
    let mut c = Command::new("python3");
    c.args(["-c", PY_RUNNER, &py_dir(), root.to_str().unwrap(), what]).env("PATH", "/usr/bin:/bin:/opt/homebrew/bin:/usr/local/bin");
    if let Some(p) = point {
        c.env("PK_CRASH_AT", p);
    }
    c.status().unwrap().code().unwrap_or(-1)
}

#[test]
fn python_dies_mid_commit_and_rust_recovers() {
    if !have_python() {
        return;
    }
    for point in ["after-intent", "after-table", "after-file-1"] {
        let root = make_vault();
        kernel(&root).relocate("bookmark", Store::Table).unwrap();
        assert_eq!(py(&root, "commit", Some(point)), 137, "{point}");
        assert!(is_refused(kernel(&root).scan_all()));
        assert_eq!(kernel(&root).recover().unwrap(), 1, "{point}");
        let (snap, errors) = snapshot(&root);
        assert!(errors.is_empty(), "{point}: {errors:?}");
        let v = kernel(&root).scan_all().unwrap();
        assert!(v.recs["pk_n1"].body.ends_with("Added line.\n"), "{point}");
        assert_eq!(v.recs["pk_b1"].header.get_str("title"), Some("Post 1, renamed"), "{point}");
        assert_eq!(kernel(&root).recover().unwrap(), 0);
        assert_eq!(snapshot(&root).0, snap);
    }
}

#[test]
fn rust_dies_mid_commit_and_python_recovers() {
    if !have_python() {
        return;
    }
    for point in ["after-intent", "after-table", "after-file-1"] {
        let root = make_vault();
        kernel(&root).relocate("bookmark", Store::Table).unwrap();
        assert_eq!(crash(&root, &["commit-demo"], point), 137, "{point}");
        assert_eq!(py(&root, "recover", None), 0, "{point}");
        let (snap, errors) = snapshot(&root);
        assert!(errors.is_empty(), "{point}: {errors:?}");
        let v = kernel(&root).scan_all().unwrap();
        assert!(v.recs["pk_n1"].body.ends_with("Added line.\n"), "{point}");
        assert_eq!(v.recs["pk_b1"].header.get_str("title"), Some("Post 1, renamed"), "{point}");
        assert_eq!(kernel(&root).recover().unwrap(), 0);
        assert_eq!(snapshot(&root).0, snap);
    }
}

#[test]
fn python_and_rust_relocation_agree_on_every_hash() {
    if !have_python() {
        return;
    }
    let (a, b) = (make_vault(), make_vault());
    assert_eq!(py(&a, "relocate:table", None), 0);
    kernel(&b).relocate("bookmark", Store::Table).unwrap();
    assert_eq!(snapshot(&a), snapshot(&b));
    assert_eq!(py(&a, "relocate:files", None), 0);
    kernel(&b).relocate("bookmark", Store::Files).unwrap();
    assert_eq!(snapshot(&a), snapshot(&b));
    // the Rust process dies in a relocation the Python kernel started... and vice versa
    let c = make_vault();
    assert_eq!(crash(&c, &["relocate", "bookmark", "table"], "after-table"), 137);
    assert_eq!(py(&c, "recover", None), 0);
    assert_eq!(snapshot(&c).0.get("pk_b1").map(|x| x.0.clone()), Some("table".to_string()));
}
