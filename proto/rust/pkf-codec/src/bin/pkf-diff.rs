//! Differential check: Rust vs the Python reference over a JSONL corpus made by diff/gen_cases.py.
//!
//!     pkf-diff CASES.jsonl [--out new-vectors.json]
//!
//! Compares accept/reject, the error KIND, canonical bytes, content hash, revision and row JSON for
//! every document, and accept/reject + canonical + hash + row JSON for every row-form input.
use pkf_codec::*;
use serde_json::{json, Value as J};
use std::collections::BTreeMap;
use std::io::{BufRead, BufReader};

fn unhex(s: &str) -> Vec<u8> {
    (0..s.len() / 2).map(|i| u8::from_str_radix(&s[2 * i..2 * i + 2], 16).unwrap()).collect()
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let path = &args[1];
    let out_path = args.iter().position(|a| a == "--out").map(|i| args[i + 1].clone());
    let rd = BufReader::new(std::fs::File::open(path).unwrap());
    let (mut docs, mut rows, mut doc_ok, mut doc_err, mut row_ok, mut row_err) = (0u64, 0u64, 0u64, 0u64, 0u64, 0u64);
    let mut kinds: BTreeMap<String, u64> = BTreeMap::new();
    let mut bad: Vec<J> = Vec::new();
    let mut candidates: Vec<J> = Vec::new();
    for line in rd.lines() {
        let c: J = serde_json::from_str(&line.unwrap()).unwrap();
        let data = unhex(c["in"].as_str().unwrap());
        let py = &c["py"];
        let py_ok = py["ok"].as_bool().unwrap();
        let mut why: Option<String> = None;
        if c["kind"] == "doc" {
            docs += 1;
            let slug = c["slug"].as_str().unwrap();
            let r = parse(&data).and_then(|(h, b)| {
                let can = canonical(&h, &b)?;
                let hs = sha256_hex(can.as_bytes());
                let rev = revision_from_hash(slug, &hs);
                let row = to_json(&h);
                let (h2, b2) = parse(can.as_bytes())?;
                let idem = canonical(&h2, &b2)? == can;
                let rt = canonical(&from_json(&row)?, &b)? == can;
                Ok((can, hs, rev, row, idem, rt))
            });
            match (&r, py_ok) {
                (Ok((can, hs, rev, row, idem, rt)), true) => {
                    doc_ok += 1;
                    if hex(can.as_bytes()) != py["canonical"].as_str().unwrap() {
                        why = Some("canonical bytes differ".into());
                    } else if hs != py["hash"].as_str().unwrap() {
                        why = Some("hash differs".into());
                    } else if rev != py["rev"].as_str().unwrap() {
                        why = Some("revision differs (slug lowercasing?)".into());
                    } else if row != py["row"].as_str().unwrap() {
                        why = Some("row json differs".into());
                    } else if *idem != py["idem"].as_bool().unwrap() || *rt != py["rt"].as_bool().unwrap() {
                        why = Some("idempotence/round-trip differs".into());
                    }
                }
                (Err(e), false) => {
                    doc_err += 1;
                    *kinds.entry(e.kind.code().to_string()).or_default() += 1;
                    let pk = py["err"].as_str().unwrap();
                    if e.kind.code() != pk {
                        why = Some(format!("error kind: rust {} vs python {}", e.kind.code(), pk));
                    }
                }
                (Ok(_), false) => {
                    doc_ok += 1;
                    why = Some(format!("rust accepts, python rejects ({})", py["err"]));
                }
                (Err(e), true) => {
                    doc_err += 1;
                    why = Some(format!("rust rejects ({}), python accepts", e));
                }
            }
        } else {
            rows += 1;
            let text = String::from_utf8_lossy(&data).to_string();
            let r = from_json(&text).and_then(|h| {
                let can = canonical(&h, "")?;
                Ok((can.clone(), sha256_hex(can.as_bytes()), to_json(&h)))
            });
            match (&r, py_ok) {
                (Ok((can, hs, row)), true) => {
                    row_ok += 1;
                    if hex(can.as_bytes()) != py["canonical"].as_str().unwrap()
                        || hs != py["hash"].as_str().unwrap()
                        || row != py["row"].as_str().unwrap()
                    {
                        why = Some("row: canonical/hash/row differ".into());
                    }
                }
                (Err(_), false) => row_err += 1,
                (Ok(_), false) => {
                    row_ok += 1;
                    why = Some("row: rust accepts, python rejects".into())
                }
                (Err(e), true) => {
                    row_err += 1;
                    why = Some(format!("row: rust rejects ({e}), python accepts"))
                }
            }
        }
        if let Some(w) = why {
            if bad.len() < 200 {
                bad.push(json!({"why": w, "kind": c["kind"], "in": String::from_utf8_lossy(&data), "slug": c["slug"], "python": py}));
            }
            if c["kind"] == "doc" {
                if let Ok(s) = String::from_utf8(data.clone()) {
                    let mut v = json!({"name": format!("DISAGREEMENT: {w}"), "input": s});
                    if py_ok {
                        v["canonical"] = json!(String::from_utf8(unhex(py["canonical"].as_str().unwrap())).unwrap());
                        v["hash"] = py["hash"].clone();
                        v["row_header"] = py["row"].clone();
                    } else {
                        v["error"] = json!(true);
                        v["reason"] = py["err"].clone();
                    }
                    candidates.push(v);
                }
            }
        }
    }
    let total_bad = bad.len();
    println!(
        "{}",
        serde_json::to_string_pretty(&json!({
            "documents_compared": docs, "documents_accepted": doc_ok, "documents_rejected": doc_err,
            "rows_compared": rows, "rows_accepted": row_ok, "rows_rejected": row_err,
            "rust_error_kinds": kinds, "disagreements": total_bad
        }))
        .unwrap()
    );
    for b in bad.iter().take(10) {
        eprintln!("DISAGREE: {}", serde_json::to_string(b).unwrap());
    }
    if let Some(p) = out_path {
        std::fs::write(&p, serde_json::to_string_pretty(&candidates).unwrap() + "\n").unwrap();
    }
    if total_bad > 0 {
        std::process::exit(1);
    }
}
