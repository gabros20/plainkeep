pub mod bindings {
    wit_bindgen::generate!({
        world: "module",
        path: "../wit",
        pub_export_macro: true,
    });
}
pub use bindings::Guest;
pub use bindings::plainkeep::module::host;
pub use bindings::plainkeep::module::types::*;

/// Parse "k=v,k=v" input.
pub fn arg(input: &str, key: &str) -> Option<String> {
    input.split(',').find_map(|kv| {
        let (k, v) = kv.split_once('=')?;
        (k.trim() == key).then(|| v.trim().to_string())
    })
}
pub fn arg_u64(input: &str, key: &str, default: u64) -> u64 {
    arg(input, key).and_then(|v| v.parse().ok()).unwrap_or(default)
}

pub fn busy(iters: u64) -> u64 {
    let mut x: u64 = 0x9E3779B97F4A7C15;
    for i in 0..iters {
        x = std::hint::black_box(x.rotate_left(5) ^ i).wrapping_mul(0x100000001B3);
    }
    x
}

/// Default no-op on-event.
pub fn noop_event(_: Event) {}

/// `guest!(|job, key, input| body)` or `guest!(|job, key, input| body, on_event = path)`.
#[macro_export]
macro_rules! guest {
    (|$j:ident, $k:ident, $i:ident| $body:block) => {
        $crate::guest!(|$j, $k, $i| $body, on_event = $crate::noop_event);
    };
    (|$j:ident, $k:ident, $i:ident| $body:block, on_event = $ev:path) => {
        struct G;
        impl $crate::Guest for G {
            fn run_job($j: String, $k: String, $i: String) -> Result<String, String> {
                let _ = (&$j, &$k, &$i);
                $body
            }
            fn on_event(e: $crate::Event) { $ev(e) }
        }
        $crate::bindings::export!(G with_types_in $crate::bindings);
        fn main() {}
    };
}
