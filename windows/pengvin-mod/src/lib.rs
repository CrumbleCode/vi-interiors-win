//! A stand-in for PengVIn's `pengvin-mod` crate that lets its mods build and run on Windows, unchanged.
//!
//! PengVIn gives a mod a [`Host`]: hooks placed before the game starts, the game's natives, a tick on the script thread and a log.
//! Here the same comes from:
//!
//! - our own patches in the mapped game ([`hooks`]), placed as soon as a runner has mapped it, long before the game reads its packs;
//! - ViceHook, or VISE's copy of it, for natives and the tick ([`vicehook`]). LMB, VODKA and VIctory all run one of the two.
//!
//! Only what VI Interiors uses is here. If a new version uses more, it does not compile, and says which name is missing.

mod after_load;
mod borrow;
mod diary;
mod emptied;
mod fake_doors;
mod held_lights;
pub mod hooks;
mod image;
mod kept_whole;
mod locked;
mod log;
mod made;
mod markers;
mod packs;
mod people;
#[doc(hidden)]
mod recipe;
pub mod runtime;
mod settings;
mod share;
mod vicehook;

pub use hooks::{Hooks, Natives};

/// Why the mod is off when the game's code is not as expected.
const NOT_THIS_GAME: &str = "not game build 1.0.2.1, or another mod changed the same code";

/// How much a line of the log matters.
#[repr(u8)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum LogLevel {
    Error = 0,
    Warn = 1,
    #[default]
    Info = 2,
    Debug = 3,
}

/// What a mod gets to work with.
#[derive(Clone, Copy)]
pub struct Host {
    title_base: usize,
    mod_dir: &'static str,
}

impl Host {
    /// Where the game's image is in memory.
    pub fn title_base(&self) -> usize {
        self.title_base
    }

    /// The mod's own folder: the one with `interiors` in it.
    pub fn mod_dir(&self) -> &str {
        self.mod_dir
    }

    pub fn log(&self, level: LogLevel, message: &str) {
        log::write(level, message);
    }

    pub fn natives(&self) -> Natives {
        Natives
    }

    pub fn hooks(&self) -> Hooks {
        Hooks
    }

    /// Whether an interior's building is to be left as it is, shut.
    pub fn is_locked(&self, pack: &str) -> bool {
        locked::is_locked(pack)
    }
}

/// A mod, as PengVIn's trait of this name.
pub trait NativeMod: Sized + Send + Sync + 'static {
    /// Makes the mod, before the game runs the code it hooks. Nothing it staged is placed if this fails.
    fn init(host: Host) -> Result<Self, String>;

    fn register(&self, _host: Host) -> Result<(), String> {
        Ok(())
    }

    /// Every frame, on the game's script thread. player_ready: the player is in the world.
    fn tick(&self, _frame: u32, _dt: f64, _player_ready: bool) {}

    fn shutdown(&self) {}
}

/// Makes the library a plugin that starts the mod.
#[macro_export]
macro_rules! declare_mod {
    ($ty:ty) => {
        #[cfg(not(test))]
        #[unsafe(no_mangle)]
        extern "system" fn DllMain(module: *mut ::core::ffi::c_void, reason: u32, _: *mut ::core::ffi::c_void) -> i32 {
            $crate::runtime::dll_main::<$ty>(module, reason)
        }

        // A test program has no use for it, but must still see that the mod fits.
        #[cfg(test)]
        const _: fn(*mut ::core::ffi::c_void, u32) -> i32 = $crate::runtime::dll_main::<$ty>;
    };
}
