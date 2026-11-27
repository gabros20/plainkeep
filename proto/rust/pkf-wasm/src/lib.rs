//! The PKF codec as a raw WebAssembly module (no wasm-bindgen): what an Obsidian plugin would load.
//!
//! ABI: `pk_alloc(len) -> ptr`, `pk_free(ptr, len)`, `pk_process(ptr, len, slug_ptr, slug_len) -> u64`.
//! `pk_process` parses the document bytes and returns a packed `(ptr << 32) | len` of a result buffer:
//!   ok:    "O" u32le(canonical_len) u32le(row_len) canonical row_json hash(64) revision(64)
//!   error: "E" error-code
//! The caller frees the result with `pk_free`.
use pkf_codec as codec;

#[unsafe(no_mangle)]
pub extern "C" fn pk_alloc(len: usize) -> *mut u8 {
    let mut v = Vec::<u8>::with_capacity(len.max(1));
    let p = v.as_mut_ptr();
    std::mem::forget(v);
    p
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn pk_free(ptr: *mut u8, len: usize) {
    drop(unsafe { Vec::from_raw_parts(ptr, 0, len.max(1)) });
}

fn process(data: &[u8], slug: &str) -> Vec<u8> {
    match codec::parse(data).and_then(|(h, b)| {
        let can = codec::canonical(&h, &b)?;
        let hash = codec::sha256_hex(can.as_bytes());
        let rev = codec::revision_from_hash(slug, &hash);
        Ok((can, hash, rev, codec::to_json(&h)))
    }) {
        Ok((can, hash, rev, row)) => {
            let mut out = Vec::with_capacity(can.len() + row.len() + 140);
            out.push(b'O');
            out.extend_from_slice(&(can.len() as u32).to_le_bytes());
            out.extend_from_slice(&(row.len() as u32).to_le_bytes());
            out.extend_from_slice(can.as_bytes());
            out.extend_from_slice(row.as_bytes());
            out.extend_from_slice(hash.as_bytes());
            out.extend_from_slice(rev.as_bytes());
            out
        }
        Err(e) => {
            let mut out = vec![b'E'];
            out.extend_from_slice(e.kind.code().as_bytes());
            out
        }
    }
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn pk_process(ptr: *const u8, len: usize, slug_ptr: *const u8, slug_len: usize) -> u64 {
    let data = unsafe { std::slice::from_raw_parts(ptr, len) };
    let slug = std::str::from_utf8(unsafe { std::slice::from_raw_parts(slug_ptr, slug_len) }).unwrap_or("");
    let mut out = process(data, slug);
    out.shrink_to_fit();
    let (p, n) = (out.as_mut_ptr() as usize, out.len());
    std::mem::forget(out);
    ((p as u64) << 32) | n as u64
}
