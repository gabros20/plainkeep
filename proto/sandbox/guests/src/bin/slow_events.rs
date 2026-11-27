use sandbox_guests::*;
fn ev(_e: Event) { std::hint::black_box(busy(30_000)); }
guest!(|_j, _k, _i| { Ok("n/a".into()) }, on_event = ev);
