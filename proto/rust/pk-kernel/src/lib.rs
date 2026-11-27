//! pk-kernel: the Rust port of proto/kernel/kernel.py plus the index (design §4.3, §4.4, §4.7).
pub mod durable;
pub mod extract;
pub mod index;
pub mod kernel;
pub mod model;
pub mod store;

pub use kernel::Kernel;
pub use model::{Change, KError, Op, Rec, Store};
