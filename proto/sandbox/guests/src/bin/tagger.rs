use sandbox_guests::*;
// Reads every note via query+read, stages a tag proposal per record in batches.
guest!(|_j, key, input| {
    let batch = arg_u64(&input, "batch", 100) as usize;
    let ids = host::query("note", "").map_err(|e| format!("{e:?}"))?;
    let mut pending: Vec<Change> = Vec::new();
    let (mut n, mut b) = (0u64, 0u64);
    for id in ids {
        let r = host::read("note", &id).map_err(|e| format!("{e:?}"))?;
        let words = r.body.split_whitespace().count();
        let tag = if r.body.contains("rust") { "lang/rust" } else if words > 20 { "long" } else { "short" };
        pending.push(Change { rtype: "tag".into(), id: format!("tag-{id}"), base: None, body: format!("{id} -> {tag}") });
        n += 1;
        if pending.len() >= batch {
            host::stage_write(&format!("{key}:b{b}"), &pending).map_err(|e| format!("{e:?}"))?; pending.clear(); b += 1;
        }
    }
    if !pending.is_empty() { host::stage_write(&format!("{key}:b{b}"), &pending).map_err(|e| format!("{e:?}"))?; }
    Ok(n.to_string())
});
