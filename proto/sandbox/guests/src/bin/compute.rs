use sandbox_guests::*;
guest!(|_j, _k, input| { Ok(busy(arg_u64(&input, "iters", 1000)).to_string()) });
