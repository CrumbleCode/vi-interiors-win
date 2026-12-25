//! `addon-packs.log` in the mod's folder, new at each start of the game. The one before is kept: after a crash one often starts the
//! game again before looking at it.

use std::fs::File;
use std::io::Write;
use std::path::Path;
use std::sync::Mutex;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Instant;

use crate::LogLevel;

struct Log {
    file: File,
    started: Instant,
}

static LOG: Mutex<Option<Log>> = Mutex::new(None);
static FULL: AtomicBool = AtomicBool::new(false);

pub fn open(path: &Path) {
    let _ = std::fs::rename(path, path.with_extension("previous.log"));
    if let Ok(file) = File::create(path) {
        *LOG.lock().unwrap_or_else(|poisoned| poisoned.into_inner()) = Some(Log { file, started: Instant::now() });
    }
}

/// Whether to write the details too.
pub fn set_full(full: bool) {
    FULL.store(full, Ordering::Relaxed);
}

pub fn is_full() -> bool {
    FULL.load(Ordering::Relaxed)
}

pub fn write(level: LogLevel, message: &str) {
    if matches!(level, LogLevel::Debug) && !is_full() {
        return;
    }
    let mut log = LOG.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    if let Some(log) = log.as_mut() {
        let name = match level {
            LogLevel::Error => "ERROR",
            LogLevel::Warn => "WARN ",
            LogLevel::Info => "INFO ",
            LogLevel::Debug => "DEBUG",
        };
        let _ = writeln!(log.file, "[{:9.3}] {name} {message}", log.started.elapsed().as_secs_f64());
    }
}

pub fn info(message: &str) {
    write(LogLevel::Info, message);
}

pub fn warn(message: &str) {
    write(LogLevel::Warn, message);
}

/// For the full log only.
pub fn debug(message: &str) {
    write(LogLevel::Debug, message);
}

pub fn error(message: &str) {
    write(LogLevel::Error, message);
}
