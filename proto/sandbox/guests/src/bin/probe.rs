use sandbox_guests::*;
use std::io::Write;
guest!(|_j, _k, input| {
    let vault = arg(&input, "vault").unwrap_or("/Users".into());
    let mut o = String::new();
    macro_rules! t { ($name:expr, $e:expr) => { o.push_str(&format!("{:<22} {}\n", $name, $e)); } }
    t!("fs /etc/passwd", format!("{:?}", std::fs::read_to_string("/etc/passwd").map(|s| s.len())));
    t!("fs read_dir /", format!("{:?}", std::fs::read_dir("/").map(|d| d.count())));
    t!("fs read_dir vault", format!("{:?}", std::fs::read_dir(&vault).map(|d| d.count())));
    t!("fs write /tmp/x", format!("{:?}", std::fs::write("/tmp/pk-escape", b"x")));
    t!("fs cwd", format!("{:?}", std::env::current_dir()));
    t!("env HOME", format!("{:?}", std::env::var("HOME")));
    t!("env count", std::env::vars().count());
    t!("args", format!("{:?}", std::env::args().collect::<Vec<_>>()));
    t!("tcp connect", format!("{:?}", std::net::TcpStream::connect("1.1.1.1:80").map(|_| ())));
    t!("tcp bind", format!("{:?}", std::net::TcpListener::bind("127.0.0.1:0").map(|_| ())));
    t!("udp bind", format!("{:?}", std::net::UdpSocket::bind("127.0.0.1:0").map(|_| ())));
    t!("dns lookup", format!("{:?}", std::net::ToSocketAddrs::to_socket_addrs(&"example.com:80").map(|i| i.count())));
    t!("process spawn", format!("{:?}", std::process::Command::new("/bin/ls").output().map(|_| ())));
    let st = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH);
    t!("SystemTime::now", format!("{:?}", st));
    let a = std::time::Instant::now(); let b = std::time::Instant::now();
    t!("Instant b-a", format!("{:?}", b.duration_since(a)));
    let a = std::time::Instant::now(); sandbox_guests::busy(2_000_000); let b = std::time::Instant::now();
    t!("Instant over 2M iters", format!("{:?}", b.duration_since(a)));
    t!("host now()", format!("{:?}", host::now()));
    let h: std::collections::HashMap<u8, u8> = (0..4).map(|i| (i, i)).collect();
    t!("HashMap (random)", h.len());
    println!("stdout line from guest");
    eprintln!("stderr line from guest");
    let _ = std::io::stdout().flush();
    Ok(o)
});
