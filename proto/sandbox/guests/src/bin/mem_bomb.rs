use sandbox_guests::*;
// mode=vec: grow a Vec until the allocator fails (Rust aborts -> trap).
// mode=grow: raw memory.grow in 1 MiB steps; the guest SEES the failure and returns it.
guest!(|_j, _k, input| {
    match arg(&input, "mode").as_deref() {
        Some("grow") => {
            let mut pages = 0usize;
            loop {
                let r = core::arch::wasm32::memory_grow(0, 16); // 16 pages = 1 MiB
                if r == usize::MAX { return Err(format!("memory.grow refused after {} MiB", pages)); }
                pages += 1;
                if pages > 100_000 { return Ok("never refused".into()); }
            }
        }
        _ => {
            let mut v: Vec<Vec<u8>> = Vec::new();
            loop { let mut c = vec![1u8; 1 << 20]; c[0] = 7; v.push(std::hint::black_box(c)); if v.len() > 100_000 { return Ok("never failed".into()); } }
        }
    }
});
