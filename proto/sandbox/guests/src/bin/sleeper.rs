use sandbox_guests::*;
guest!(|_j, _k, input| { std::thread::sleep(std::time::Duration::from_millis(arg_u64(&input, "ms", 3000))); Ok("woke".into()) });
