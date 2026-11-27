use sandbox_guests::*;
// 1000-item job. cursor persisted every `ckpt` items; every item staged with key "<job-key>" (host appends #i via changes index,
// so we pass a per-item key to keep the dedupe key stable across restarts).
guest!(|_j, key, input| {
    let n = arg_u64(&input, "n", 1000);
    let ckpt = arg_u64(&input, "ckpt", 50);
    let work = arg_u64(&input, "work", 2000);
    let prefix = arg(&input, "prefix").unwrap_or("out".into());
    let start = host::state_get("cursor").map(|b| String::from_utf8_lossy(&b).parse::<u64>().unwrap_or(0)).unwrap_or(0);
    host::log(1, &format!("resuming at {start}"));
    for i in start..n {
        busy(work);
        let c = Change { rtype: "note".into(), id: format!("{prefix}-{i}"), base: None, body: format!("item {i}") };
        host::stage_write(&format!("{key}:{i}"), &[c]).map_err(|e| format!("{e:?}"))?;
        if (i + 1) % ckpt == 0 { host::state_put("cursor", (i + 1).to_string().as_bytes()).map_err(|e| format!("{e:?}"))?; }
    }
    host::state_put("cursor", n.to_string().as_bytes()).map_err(|e| format!("{e:?}"))?;
    Ok(format!("done from {start}"))
});
