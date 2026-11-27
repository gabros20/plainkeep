//! fsync policy. On macOS `fsync()` only pushes data to the drive; `F_FULLFSYNC` also flushes the
//! drive's write cache (what Rust's `File::sync_all` does on Apple targets, and what SQLite does only
//! with `PRAGMA fullfsync=ON`). The three levels are measured by `pk-bench fsync`.
use std::fs::File;
use std::io;
use std::os::fd::AsRawFd;
use std::path::Path;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum FileSync {
    /// No fsync at all (benchmark baseline; not crash-safe against power loss).
    None,
    /// POSIX `fsync()`: what Python's `os.fsync` does. On macOS this does NOT flush the drive cache.
    Fsync,
    /// `fcntl(F_FULLFSYNC)`: flushes through the drive cache. What `File::sync_all` does on macOS.
    Full,
}

#[derive(Clone, Copy, Debug)]
pub struct Durability {
    /// Sync of a temp file's data before it is renamed into place.
    pub file: FileSync,
    /// Sync of the folder after the rename.
    pub dir: FileSync,
    /// Write the 'done' mark of an intent without a sync: recovery is idempotent, so a lost mark only
    /// means one harmless replay.
    pub done_unsynced: bool,
    /// SQLite `PRAGMA synchronous` for vault.sqlite and txlog.sqlite.
    pub sqlite_synchronous: &'static str,
    /// SQLite `PRAGMA fullfsync` (and checkpoint_fullfsync).
    pub sqlite_fullfsync: bool,
}

impl Durability {
    /// What kernel.py does: os.fsync on files, synchronous=FULL without fullfsync.
    pub const PYTHON: Durability = Durability { file: FileSync::Fsync, dir: FileSync::Fsync, done_unsynced: false, sqlite_synchronous: "FULL", sqlite_fullfsync: false };
    /// Everything flushed through the drive cache.
    pub const FULL: Durability = Durability { file: FileSync::Full, dir: FileSync::Full, done_unsynced: false, sqlite_synchronous: "FULL", sqlite_fullfsync: true };
    /// No syncs anywhere (measures the work without the flushes).
    pub const NONE: Durability = Durability { file: FileSync::None, dir: FileSync::None, done_unsynced: true, sqlite_synchronous: "OFF", sqlite_fullfsync: false };

    /// What the design needs and no more: the intent is flushed through the drive cache (it is the one
    /// record every other step can be replayed from); file data gets a plain fsync, the folder sync and
    /// the 'done' mark are skipped because recovery re-applies from the durable intent.
    pub const TUNED: Durability = Durability { file: FileSync::Fsync, dir: FileSync::None, done_unsynced: true, sqlite_synchronous: "FULL", sqlite_fullfsync: true };

    pub fn named(name: &str) -> Durability {
        match name {
            "none" => Self::NONE,
            "python" | "fsync" => Self::PYTHON,
            "tuned" => Self::TUNED,
            _ => Self::FULL,
        }
    }
    pub fn from_env() -> Durability {
        std::env::var("PK_DURABILITY").map(|v| Self::named(&v)).unwrap_or(Self::FULL)
    }
    pub fn label(&self) -> &'static str {
        match (self.file, self.dir, self.sqlite_fullfsync, self.done_unsynced) {
            (FileSync::None, ..) => "none",
            (FileSync::Fsync, FileSync::Fsync, false, false) => "fsync",
            (FileSync::Full, FileSync::Full, true, false) => "full",
            (FileSync::Fsync, FileSync::None, true, true) => "tuned",
            _ => "mixed",
        }
    }
}

pub fn fullfsync(fd: i32) -> io::Result<()> {
    #[cfg(target_os = "macos")]
    {
        if unsafe { libc::fcntl(fd, libc::F_FULLFSYNC) } == -1 {
            // some file systems do not support it: fall back to fsync like SQLite does
            return plain_fsync(fd);
        }
        Ok(())
    }
    #[cfg(not(target_os = "macos"))]
    {
        plain_fsync(fd)
    }
}

pub fn plain_fsync(fd: i32) -> io::Result<()> {
    if unsafe { libc::fsync(fd) } == -1 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

pub fn sync_file(f: &File, mode: FileSync) -> io::Result<()> {
    match mode {
        FileSync::None => Ok(()),
        FileSync::Fsync => plain_fsync(f.as_raw_fd()),
        FileSync::Full => fullfsync(f.as_raw_fd()),
    }
}

pub fn sync_dir(p: &Path, mode: FileSync) -> io::Result<()> {
    if mode == FileSync::None {
        return Ok(());
    }
    let f = File::open(p)?;
    sync_file(&f, mode)
}

/// Writer lock: `flock(LOCK_EX)` on a file; released when dropped.
pub struct FileLock(File);

impl FileLock {
    pub fn acquire(path: &Path) -> io::Result<FileLock> {
        let f = std::fs::OpenOptions::new().create(true).read(true).write(true).truncate(false).open(path)?;
        if unsafe { libc::flock(f.as_raw_fd(), libc::LOCK_EX) } == -1 {
            return Err(io::Error::last_os_error());
        }
        Ok(FileLock(f))
    }
}

impl Drop for FileLock {
    fn drop(&mut self) {
        unsafe { libc::flock(self.0.as_raw_fd(), libc::LOCK_UN) };
    }
}

/// Exit hard (no destructors, no flushing) when `PK_CRASH_AT` names this point.
pub fn crash_point(name: &str) {
    if std::env::var("PK_CRASH_AT").map(|v| v == name).unwrap_or(false) {
        unsafe { libc::_exit(137) };
    }
}
