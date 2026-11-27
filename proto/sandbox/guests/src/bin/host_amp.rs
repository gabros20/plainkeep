use sandbox_guests::*;
// mode=read|query|write|now ; loops forever (bounded only by the host's budgets)
guest!(|_j, key, input| {
    let mode = arg(&input, "mode").unwrap_or("read".into());
    let mut n = 0u64;
    loop {
        match mode.as_str() {
            "read" => { let _ = host::read("note", "n1"); }
            "query" => { let _ = host::query("note", "zzz-no-match"); }
            "write" => { let c = Change { rtype: "note".into(), id: format!("amp-{}", n % 64), base: None, body: "x".into() }; let _ = host::stage_write(&format!("{key}:{n}"), &[c]); }
            _ => { let _ = host::now(); }
        }
        n += 1;
        if n == u64::MAX { break; }
    }
    Ok(n.to_string())
});
