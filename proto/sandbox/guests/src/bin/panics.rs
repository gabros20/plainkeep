use sandbox_guests::*;
guest!(|_j, _k, _i| { eprintln!("about to panic"); let v: Vec<u8> = Vec::new(); let i = std::hint::black_box(3); if i > 2 { panic!("boom: {}", v.len()); } Ok("unreachable".into()) });
