use sandbox_guests::*;
// run-job: mode=ping,n=N calls host::now N times; otherwise returns immediately.
fn ev(_e: Event) {}
guest!(|_j, _k, input| {
    if arg(&input, "mode").as_deref() == Some("ping") {
        let mut s = 0u64; for _ in 0..arg_u64(&input, "n", 1000) { s = s.wrapping_add(host::now().unwrap_or(0)); }
        return Ok(s.to_string());
    }
    Ok(String::new())
}, on_event = ev);
