use sandbox_guests::*;
#[inline(never)]
fn rec(n: u64, pad: [u8; 64]) -> u64 { let mut p = pad; p[(n % 64) as usize] = n as u8; std::hint::black_box(rec(n + 1, p)) + p[0] as u64 }
guest!(|_j, _k, _i| { Ok(rec(0, [0; 64]).to_string()) });
