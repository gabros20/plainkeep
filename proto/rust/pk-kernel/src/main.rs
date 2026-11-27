//! `pk-kernel <root> <verb>`: a thin CLI over the library, used by the crash tests (the process is
//! killed from outside via PK_CRASH_AT) and for poking at a vault by hand.
use pk_kernel::durable::Durability;
use pk_kernel::model::{KError, Store};
use pk_kernel::Kernel;
use pkf_codec as codec;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.len() < 3 {
        eprintln!("usage: pk-kernel ROOT snapshot|recover|commit-demo|relocate TYPE files|table|index|search Q");
        std::process::exit(2);
    }
    match run(&a) {
        Ok(()) => {}
        Err(KError::Refused(m)) => {
            println!("REFUSED: {m}");
            std::process::exit(3);
        }
        Err(e) => {
            eprintln!("error: {e}");
            std::process::exit(1);
        }
    }
}

fn run(a: &[String]) -> Result<(), KError> {
    let mut k = Kernel::open(std::path::Path::new(&a[1]), Durability::from_env())?;
    match a[2].as_str() {
        "snapshot" => {
            let v = k.scan_all()?;
            let mut recs = serde_json::Map::new();
            for (id, c) in &v.recs {
                recs.insert(id.clone(), serde_json::json!([c.store.as_str(), c.path, codec::content_hash(&c.header, &c.body)?]));
            }
            println!("{}", serde_json::json!({"recs": recs, "errors": v.errors}));
        }
        "recover" => println!("{}", k.recover()?),
        "commit-demo" => {
            // the same mixed changeset as test_kernel.py's CRASH_RUNNER
            let v = k.scan_all()?;
            let (n, b) = (&v.recs["pk_n1"], &v.recs["pk_b1"]);
            let mut nh = n.header.clone();
            nh.set("id", codec::Value::Str("pk_n1".into()));
            let mut bh = b.header.clone();
            bh.set("title", codec::Value::Str("Post 1, renamed".into()));
            let c1 = Kernel::put(n, "pk_n1", nh, &format!("{}\nAdded line.\n", n.body));
            let c2 = Kernel::put(b, "pk_b1", bh, &b.body);
            k.commit(vec![c1, c2])?;
        }
        "relocate" => {
            let to = Store::parse(&a[4]);
            println!("{}", k.relocate(&a[3], to)?);
        }
        "index" => {
            let st = k.rebuild_index()?;
            println!("{}", serde_json::to_string(&st)?);
            println!("{}", k.index.stats()?);
        }
        "search" => {
            for h in k.index.search(&a[3], None, 20)? {
                println!("{:.3}\t{}\t{}", h.rank, h.path, h.title.unwrap_or_default());
            }
        }
        v => {
            eprintln!("unknown verb {v}");
            std::process::exit(2);
        }
    }
    Ok(())
}
