//! The third implementation: every vector in proto/kernel/vectors/codec.json.
use pkf_codec::*;
use serde_json::Value as J;

fn vectors() -> Vec<J> {
    let p = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../kernel/vectors/codec.json");
    serde_json::from_str(&std::fs::read_to_string(p).unwrap()).unwrap()
}

#[test]
fn all_vectors() {
    let vs = vectors();
    assert!(vs.len() >= 24, "expected at least 24 vectors, got {}", vs.len());
    let (mut ok, mut errs) = (0, 0);
    for c in &vs {
        let name = c["name"].as_str().unwrap();
        let input = c["input"].as_str().unwrap();
        if c.get("error").and_then(|e| e.as_bool()) == Some(true) {
            assert!(parse(input.as_bytes()).is_err(), "{name}: should be rejected");
            errs += 1;
            continue;
        }
        let (h, b) = parse(input.as_bytes()).unwrap_or_else(|e| panic!("{name}: {e}"));
        let can = canonical(&h, &b).unwrap();
        assert_eq!(can, c["canonical"].as_str().unwrap(), "{name}: canonical");
        assert_eq!(content_hash(&h, &b).unwrap(), c["hash"].as_str().unwrap(), "{name}: hash");
        assert_eq!(to_json(&h), c["row_header"].as_str().unwrap(), "{name}: row_header");
        let back = from_json(&to_json(&h)).unwrap();
        assert_eq!(canonical(&back, &b).unwrap(), can, "{name}: row round trip");
        // idempotent
        let (h2, b2) = parse(can.as_bytes()).unwrap();
        assert_eq!(canonical(&h2, &b2).unwrap(), can, "{name}: idempotent");
        ok += 1;
    }
    eprintln!("vectors: {ok} accepted + {errs} rejected = {}", ok + errs);
    assert_eq!(ok + errs, vs.len());
}

/// new-vectors.json: the edge cases where the JavaScript port or the Python reference itself misbehaves.
/// The expectation is the Python reference's output; Rust must reproduce it (errors included).
#[test]
fn new_vector_candidates() {
    let p = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../new-vectors.json");
    let Ok(text) = std::fs::read_to_string(p) else { return };
    let vs: Vec<J> = serde_json::from_str(&text).unwrap();
    for c in &vs {
        let name = c["name"].as_str().unwrap();
        let r = parse(c["input"].as_str().unwrap().as_bytes()).and_then(|(h, b)| Ok((canonical(&h, &b)?, content_hash(&h, &b)?, to_json(&h))));
        if c.get("error").is_some() {
            assert!(r.is_err(), "{name}: should be rejected");
        } else {
            let (can, hash, row) = r.unwrap_or_else(|e| panic!("{name}: {e}"));
            assert_eq!(can, c["canonical"].as_str().unwrap(), "{name}");
            assert_eq!(hash, c["hash"].as_str().unwrap(), "{name}");
            assert_eq!(row, c["row_header"].as_str().unwrap(), "{name}");
        }
    }
    eprintln!("new vector candidates reproduced by Rust: {}", vs.len());
}
