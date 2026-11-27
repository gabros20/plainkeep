use sandbox_guests::*;
guest!(|_j, _k, input| { let mb = arg_u64(&input, "mb", 300) as usize; Ok("x".repeat(mb << 20)) });
