//! Writes 10k note bodies (~4 KB) as JSONL plus a query list, for the FTS probe (a separate workspace: it needs turso 0.9 pre-release).
use pk_turso::*;
use std::io::Write;

fn main() {
    let n = 10_000;
    let v = Vocab::new(20_000);
    let out = scratch("t7/notes.jsonl");
    let mut f = std::io::BufWriter::new(std::fs::File::create(&out).unwrap());
    let mut rng = Rng::new(5);
    for i in 0..n {
        let words = rng.range(300, 1000);
        let mut body = String::new();
        for k in 0..words { body.push_str(v.pick(&mut rng)); body.push(if k % 14 == 13 { '\n' } else { ' ' }); }
        let title = format!("Note {i} {} {}", v.pick(&mut rng), v.pick(&mut rng));
        writeln!(f, "{}", serde_json::json!({"i": i, "title": title, "body": body})).unwrap();
    }
    // queries: by frequency rank (rank 0 is the commonest), AND, OR, phrase, prefix
    let w = |r: usize| v.0[r].clone();
    let mut q = vec![];
    for r in [3, 30, 300, 3000, 9000, 15000] { q.push(("term", w(r))); }
    for (a, b) in [(5, 50), (40, 400), (500, 5000)] { q.push(("and", format!("{} AND {}", w(a), w(b)))); }
    for (a, b) in [(5, 50), (400, 4000)] { q.push(("or", format!("{} OR {}", w(a), w(b)))); }
    for r in [7, 70, 700] { q.push(("prefix", format!("{}*", &w(r)[..2.min(w(r).len())]))); }
    q.push(("phrase", format!("\"{} {}\"", w(2), w(9))));
    let lines: Vec<String> = q.iter().map(|(k, s)| format!("{k}\t{s}")).collect();
    std::fs::write(scratch("t7/queries.tsv"), lines.join("\n")).unwrap();
    println!("wrote {} notes, {} queries", n, q.len());
}
