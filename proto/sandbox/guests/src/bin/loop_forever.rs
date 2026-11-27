use sandbox_guests::*;
guest!(|_j, _k, _i| { let mut x = 0u64; loop { x = std::hint::black_box(x.wrapping_add(1)); } });
