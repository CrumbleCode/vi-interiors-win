//! What the log needs so that one can tell afterwards what happened: with which build and other mods, when the player went into an
//! interior and out, and in the full log a sign of life every minute.

use std::ffi::c_void;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use windows_sys::Win32::System::LibraryLoader::GetModuleFileNameW;
use windows_sys::Win32::System::ProcessStatus::{EnumProcessModules, GetProcessMemoryInfo, PROCESS_MEMORY_COUNTERS};
use windows_sys::Win32::System::Threading::GetCurrentProcess;

use crate::hooks::Natives;
use crate::log;

const GET_ENTITY_COORDS: u64 = 0x6C66_0BB2_5792_A0F9;
const GET_INTERIOR_FROM_ENTITY: u64 = 0xA89B_909E_4BE8_9767;
const GET_INTERIOR_AT_COORDS: u64 = 0xA3B9_6F8F_322C_9361;
const FRAMES_BETWEEN_LOOKS: u32 = 15;
const SECONDS_BETWEEN_SIGNS: f64 = 60.0;

pub struct Room {
    pub name: String,
    pub inside: [f32; 3],
}

struct Diary {
    rooms: Vec<Room>,
    /// The game's number of the interior that the player is in, 0 outside, and its name if it is one of the mod's.
    now: (u32, Option<String>),
    seconds: f64,
    frames: u32,
    slowest: f64,
}

static DIARY: Mutex<Diary> = Mutex::new(Diary { rooms: Vec::new(), now: (0, None), seconds: 0.0, frames: 0, slowest: 0.0 });

/// Reads the interiors' names and a place in each. Upstream's part of the mod tells what is wrong with a file.
pub fn prepare(mod_dir: &Path) {
    let files = std::fs::read_dir(mod_dir.join("interiors")).into_iter().flatten().flatten().map(|entry| entry.path());
    let room = |path: PathBuf| {
        let file: serde_json::Value = serde_json::from_slice(&std::fs::read(path).ok()?).ok()?;
        let inside = file.get("inside")?.as_array()?.iter().map(|v| Some(v.as_f64()? as f32)).collect::<Option<Vec<_>>>()?;
        Some(Room { name: file.get("pack")?.as_str()?.to_owned(), inside: inside.try_into().ok()? })
    };
    let rooms = files.filter(|path| path.extension().is_some_and(|kind| kind == "json")).filter_map(room).collect();
    DIARY.lock().unwrap_or_else(|broken| broken.into_inner()).rooms = rooms;
}

/// What is known of the interiors, and the name of the one that the player is in.
pub fn with<T>(ask: impl FnOnce(&[Room], Option<&str>) -> T) -> T {
    let diary = DIARY.lock().unwrap_or_else(|broken| broken.into_inner());
    ask(&diary.rooms, diary.now.1.as_deref())
}

/// The program and the libraries that came from the build's own folders, which is where other mods are.
pub fn build() -> String {
    let mut modules = [std::ptr::null_mut::<c_void>(); 1024];
    let mut bytes = 0;
    // SAFETY: as many modules as there is room for; the names likewise.
    let files: Vec<PathBuf> = unsafe {
        if EnumProcessModules(GetCurrentProcess(), modules.as_mut_ptr(), size_of_val(&modules) as u32, &mut bytes) == 0 {
            return "the loaded libraries cannot be listed".into();
        }
        let count = (bytes as usize / size_of::<*mut c_void>()).min(modules.len());
        let name = |&module: &*mut c_void| {
            let mut name = [0u16; 1024];
            let length = GetModuleFileNameW(module, name.as_mut_ptr(), name.len() as u32) as usize;
            PathBuf::from(String::from_utf16_lossy(&name[..length]))
        };
        modules[..count].iter().map(name).collect()
    };
    of_the_build(&files)
}

/// The first file is the program.
fn of_the_build(files: &[PathBuf]) -> String {
    let Some((program, libraries)) = files.split_first() else { return "no program".into() };
    let folder = program.parent().unwrap_or(Path::new(""));
    let mut own: Vec<String> = libraries.iter().filter_map(|file| Some(file.strip_prefix(folder).ok()?.display().to_string())).collect();
    own.sort_by_key(|name| name.to_lowercase());
    format!("{} with {}", program.file_name().unwrap_or_default().to_string_lossy(), own.join(", "))
}

/// What to write when the player goes from one interior to another; those of the game itself have no name here.
fn change(before: &Option<String>, now: &Option<String>) -> Option<String> {
    match (before, now) {
        (before, now) if before == now => None,
        (_, Some(name)) => Some(format!("the player is in {name}")),
        (Some(name), None) => Some(format!("the player left {name}")),
        (None, None) => None,
    }
}

/// # Safety
/// On the script thread, with the player in the world.
pub unsafe fn keep(player: [u64; 2], frame: u32, seconds: f64) {
    let mut diary = DIARY.lock().unwrap_or_else(|broken| broken.into_inner());
    diary.seconds += seconds;
    diary.frames += 1;
    diary.slowest = diary.slowest.max(seconds);
    // SAFETY: the caller's; an entity's 16-byte handle, or a 16-byte place.
    let number = |native, values: &[u64]| unsafe { Natives.call::<1>(native, values) }.map_or(0, |[number]| number as u32);
    if frame % FRAMES_BETWEEN_LOOKS == 0 {
        let interior = number(GET_INTERIOR_FROM_ENTITY, &player);
        if interior != diary.now.0 {
            let at = |[x, y, z]: [f32; 3]| [u64::from(x.to_bits()) | u64::from(y.to_bits()) << 32, u64::from(z.to_bits())];
            let is_it = |room: &&Room| interior != 0 && number(GET_INTERIOR_AT_COORDS, &at(room.inside)) == interior;
            let name = diary.rooms.iter().find(is_it).map(|room| room.name.clone());
            if let Some(text) = change(&diary.now.1, &name) {
                log::info(&text);
            }
            diary.now = (interior, name);
        }
    }
    if diary.seconds >= SECONDS_BETWEEN_SIGNS {
        if log::is_full() {
            // SAFETY: as above; the last value is a flag.
            let [xy, z] = unsafe { Natives.call::<2>(GET_ENTITY_COORDS, &[player[0], player[1], 1]) }.unwrap_or_default();
            let [x, y, z] = [xy as u32, (xy >> 32) as u32, z as u32].map(f32::from_bits);
            let (rate, slowest) = (f64::from(diary.frames) / diary.seconds, diary.slowest * 1000.0);
            let place = diary.now.1.as_deref().unwrap_or("outside");
            log::debug(&format!("{rate:.0} frames a second, the slowest {slowest:.0} ms; player at {x:.1} {y:.1} {z:.1}, {place}; {} MB in use; {}", memory(), crate::held_lights::told()));
        }
        (diary.seconds, diary.frames, diary.slowest) = (0.0, 0, 0.0);
    }
}

fn memory() -> usize {
    // SAFETY: plain numbers, and the size of the room for them.
    unsafe {
        let mut counters: PROCESS_MEMORY_COUNTERS = std::mem::zeroed();
        GetProcessMemoryInfo(GetCurrentProcess(), &mut counters, size_of::<PROCESS_MEMORY_COUNTERS>() as u32);
        counters.PagefileUsage >> 20
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn going_in_and_out_is_told_once() {
        let [hotel, church] = ["int_hotel", "int_church"].map(|name| Some(name.to_owned()));
        assert_eq!(change(&None, &hotel).as_deref(), Some("the player is in int_hotel"));
        assert_eq!(change(&hotel, &hotel), None);
        assert_eq!(change(&hotel, &church).as_deref(), Some("the player is in int_church"));
        assert_eq!(change(&church, &None).as_deref(), Some("the player left int_church"));
        assert_eq!(change(&None, &None), None, "one of the game's own");
    }

    #[test]
    fn only_libraries_of_the_build_are_told() {
        let files = [r"D:\lmb\larp.exe", r"C:\Windows\System32\ntdll.dll", r"D:\lmb\plugins\vise.dll", r"D:\lmb\mods\Other.asi"].map(PathBuf::from);
        assert_eq!(of_the_build(&files), r"larp.exe with mods\Other.asi, plugins\vise.dll");
    }

    #[test]
    fn this_program_can_be_looked_at() {
        assert!(build().contains(".exe with "));
        let held = std::hint::black_box(vec![1u8; 8 << 20]);
        assert!(memory() >= 8, "a small program is below one MB without {}", held.len());
    }
}
