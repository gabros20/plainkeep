//! Emits, for every Unicode scalar value, the three properties the codec leans on, so that
//! diff/unicode_sweep.py can compare them with Python 3's str.isspace, re `\d`, str.lower and re.I folding.
use pkf_codec::{fold, py_digit, py_space};
use std::io::Write;
fn main() {
    let mut out = std::io::BufWriter::new(std::io::stdout());
    for cp in 0..=0x10FFFFu32 {
        if let Some(c) = char::from_u32(cp) {
            let low: String = c.to_ascii_lowercase().to_string();
            let lower = if low.chars().count() == 1 && low.chars().next() == Some(c) { String::new() } else { low.chars().map(|x| format!("{:x}", x as u32)).collect::<Vec<_>>().join(",") };
            writeln!(out, "{:x} {} {} {} {:x}", cp, py_space(c) as u8, py_digit(c) as u8, lower, fold(c) as u32).unwrap();
        }
    }
}
