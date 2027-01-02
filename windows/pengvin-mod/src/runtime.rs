//! Starts a mod in the game's process, and runs its tick.
//!
//! The library is an `.asi` that ViceHook or VISE loads while the runner is still setting the game up. All work is done on a
//! thread of our own, as Windows allows little while a library loads:
//!
//! 1. wait until the game is mapped, let the mod stage its changes, and place them;
//! 2. wait for ViceHook, and register the script that calls the mod's tick.
//!
//! ViceHook's reload key unloads every plugin and loads it again. The changes to the game cannot be undone by then, so this library
//! stays in memory, and the new copy only has ViceHook run the first one's script again.

use std::ffi::c_void;
use std::panic::{AssertUnwindSafe, catch_unwind};
use std::path::{Path, PathBuf};
use std::sync::OnceLock;
use std::sync::atomic::{AtomicBool, AtomicU32, AtomicUsize, Ordering};
use std::time::{Duration, Instant};

use windows_sys::Win32::Foundation::{ERROR_ALREADY_EXISTS, GetLastError, INVALID_HANDLE_VALUE, SetLastError};
use windows_sys::Win32::System::LibraryLoader::{
    DisableThreadLibraryCalls, GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, GET_MODULE_HANDLE_EX_FLAG_PIN, GetModuleFileNameW, GetModuleHandleExW,
};
use windows_sys::Win32::System::Memory::{CreateFileMappingW, FILE_MAP_ALL_ACCESS, MapViewOfFile, PAGE_READWRITE};
use windows_sys::Win32::System::SystemServices::DLL_PROCESS_ATTACH;
use windows_sys::Win32::System::Threading::{CreateThread, GetCurrentProcessId};

use crate::settings::Settings;
use crate::{Host, LogLevel, NativeMod, after_load, diary, emptied, fake_doors, held_lights, hooks, image, kept_whole, locked, log, made, map_shapes, markers, packs, people, room, seats, vicehook};

/// The mod's folder beside the `.asi`, named as in upstream's releases, so that what is in one can be put here as it is.
const FOLDER: &str = "addon-packs";
const PLAYER_PED_ID: u64 = 0x6471_F11F_F69D_8A77;

/// The game's main function: whatever a build does before, the game itself begins here.
const WIN_MAIN: usize = 0x5A9_1BD0;
const WIN_MAIN_BYTES: [u8; 8] = [0x56, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x89, 0xCE];

const PATIENCE: Duration = Duration::from_secs(600);
const FRAMES_BETWEEN_MARKER_CHECKS: u32 = 120;
const LOOK_AGAIN: Duration = Duration::from_millis(5);
/// After this long without ViceHook, the log says that it is missing.
const HOOK_IS_LATE: Duration = Duration::from_secs(60);

type Tick = Box<dyn Fn(u32, f64, bool) + Send + Sync>;
static TICK: OnceLock<Tick> = OnceLock::new();
static MODULE: AtomicUsize = AtomicUsize::new(0);
static FRAME: AtomicU32 = AtomicU32::new(0);
static STOPPED: AtomicBool = AtomicBool::new(false);
static IN_WORLD: AtomicBool = AtomicBool::new(false);

pub fn dll_main<T: NativeMod>(module: *mut c_void, reason: u32) -> i32 {
    if reason == DLL_PROCESS_ATTACH {
        MODULE.store(module as usize, Ordering::Relaxed);
        // SAFETY: our own module; a new thread starts only once this library is loaded.
        unsafe {
            DisableThreadLibraryCalls(module);
            CreateThread(std::ptr::null(), 0, Some(start::<T>), std::ptr::null(), 0, std::ptr::null_mut());
        }
    }
    1
}

unsafe extern "system" fn start<T: NativeMod>(_: *mut c_void) -> u32 {
    if let Err(panic) = catch_unwind(AssertUnwindSafe(run::<T>)) {
        log::error(&format!("the mod stopped as it started: {}", reason(&panic)));
    }
    0
}

fn reason(panic: &Box<dyn std::any::Any + Send>) -> &str {
    let text = panic.downcast_ref::<String>().map(String::as_str);
    text.or_else(|| panic.downcast_ref::<&str>().copied()).unwrap_or("for no known reason")
}

/// The script of the copy that came first in this process, or none if this is it.
fn first_copy() -> Option<unsafe extern "C" fn()> {
    // SAFETY: eight bytes of memory by a name of this process's own; it starts as zeros.
    unsafe {
        let name: Vec<u16> = format!("Local\\vi-interiors-{}\0", GetCurrentProcessId()).encode_utf16().collect();
        SetLastError(0);
        let memory = CreateFileMappingW(INVALID_HANDLE_VALUE, std::ptr::null(), PAGE_READWRITE, 0, 8, name.as_ptr());
        let there = GetLastError() == ERROR_ALREADY_EXISTS;
        let shared = MapViewOfFile(memory, FILE_MAP_ALL_ACCESS, 0, 0, 8).Value as *const AtomicUsize;
        if shared.is_null() {
            return None;
        }
        if there {
            let script = (*shared).load(Ordering::Acquire);
            return (script != 0).then(|| std::mem::transmute::<usize, unsafe extern "C" fn()>(script));
        }
        // Only the first copy stays in memory; the later ones have nothing that anyone still calls.
        let mut kept = std::ptr::null_mut();
        GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, script as *const () as *const u16, &mut kept);
        (*shared).store(script as *const () as usize, Ordering::Release);
        None
    }
}

fn file_of(module: *mut c_void) -> PathBuf {
    let mut name = vec![0u16; 32_768];
    // SAFETY: writes at most as many characters as there is room for.
    let length = unsafe { GetModuleFileNameW(module, name.as_mut_ptr(), name.len() as u32) };
    PathBuf::from(String::from_utf16_lossy(&name[..length as usize]))
}

/// Where the mod's folder can be: beside the `.asi`, or in one of the folders that builds have for mods. A mod manager may put
/// the `.asi` in VISE's `plugins` and the rest in `mods`.
fn places(library: &Path, program: &Path) -> Vec<PathBuf> {
    let program = program.parent().unwrap_or(Path::new(""));
    let mut places: Vec<PathBuf> = library.parent().map(|folder| folder.join(FOLDER)).into_iter().collect();
    places.extend(["mods", "plugins", "../mods"].map(|folder| program.join(folder).join(FOLDER)));
    places
}

fn mod_dir(module: *mut c_void) -> PathBuf {
    let places = places(&file_of(module), &file_of(std::ptr::null_mut()));
    places.iter().find(|place| ["recipes", "interiors"].iter().any(|folder| place.join(folder).is_dir())).unwrap_or(&places[0]).clone()
}

fn wait_for<R>(patience: Duration, mut look: impl FnMut(Duration) -> Option<R>) -> Option<R> {
    let started = Instant::now();
    while started.elapsed() < patience {
        if let Some(found) = look(started.elapsed()) {
            return Some(found);
        }
        std::thread::sleep(LOOK_AGAIN);
    }
    None
}

fn run<T: NativeMod>() {
    let module = MODULE.load(Ordering::Relaxed) as *mut c_void;
    if let Some(script) = first_copy() {
        if let Some(Ok(_)) = wait_for(PATIENCE, |_| vicehook::find()) {
            vicehook::register(module as usize, script);
        }
        return;
    }
    let folder = mod_dir(module);
    let _ = std::fs::create_dir_all(&folder);
    log::open(&folder.join("addon-packs.log"));
    log::info(&format!("VI Interiors {}-{} for Windows, in {}", env!("VI_INTERIORS_VERSION"), env!("VI_INTERIORS_OURS"), folder.display()));
    let settings = Settings::read(&folder);
    log::set_full(settings.full_log());
    let Some(folder) = folder.to_str() else {
        return log::error("the folder's name is not text: put the build in another folder");
    };

    let Some(title_base) = wait_for(PATIENCE, |_| image::find()) else {
        return log::error("no game of build 1.0.2.1 (Xbox) was started in ten minutes: the mod works with no other");
    };
    log::info(&format!("the game is at {title_base:#x}"));
    let host = Host { title_base, mod_dir: Box::leak(folder.to_owned().into_boxed_str()) };
    // New packs are put in their place first, which can take seconds, and so does only looking at all packs when nothing of them is in memory yet,
    // as after the computer has started: a build that has nothing else to wait for would have the game read its packs meanwhile.
    let gate = hold_the_game(title_base);
    room::stage(title_base);
    let made = made::stage(title_base, folder).and_then(|()| packs::stage(title_base, folder)).and_then(|()| kept_whole::stage(title_base)).and_then(|()| held_lights::stage(title_base)).and_then(|()| fake_doors::stage(title_base, folder)).and_then(|()| {
        if settings.map_buildings() {
            map_shapes::stage(title_base, folder);
        }
        T::init(host)
    }).and_then(|made| {
        // SAFETY: the runner has only just mapped the game; it does not run this code before its files are open.
        unsafe { hooks::place_staged() }.map(|count| (made, count))
    });
    drop(gate);
    let state = match made {
        Ok((state, count)) => {
            log::info(&format!("{count} changes to the game's code are in place"));
            state
        }
        Err(problem) => {
            hooks::discard();
            log::error(&format!("the mod is off: {problem}"));
            return tell_player();
        }
    };
    if let Err(problem) = state.register(host) {
        return log::error(&format!("the mod is off: {problem}"));
    }
    diary::prepare(Path::new(folder));
    locked::prepare(title_base, Path::new(folder), settings.locked_homes(), &diary::with(|rooms, _| rooms.iter().map(|room| room.name.clone()).collect::<Vec<_>>()));
    if settings.people() {
        people::prepare(Path::new(folder));
    }
    if settings.map_markers() {
        markers::prepare(Path::new(folder), settings.map_markers_within());
    }
    let _ = TICK.set(Box::new(move |frame, seconds, ready| state.tick(frame, seconds, ready)));
    if find_vicehook() {
        vicehook::register(module as usize, script);
    }
}

/// Has the game wait at its main function, if it is not past that yet.
fn hold_the_game(title_base: usize) -> Option<hooks::Gate> {
    let mut there = [0; WIN_MAIN_BYTES.len()];
    if !image::read(title_base + WIN_MAIN, &mut there) || there != WIN_MAIN_BYTES {
        return None;
    }
    // SAFETY: the start of a function of the game, at a multiple of sixteen.
    unsafe { hooks::Gate::place(title_base + WIN_MAIN) }.ok()
}

fn find_vicehook() -> bool {
    let mut told = false;
    let found = wait_for(PATIENCE, |waited| {
        if waited > HOOK_IS_LATE && !told {
            told = true;
            log::error("there is no ViceHook.dll: the doorways stay shut. Install ViceHook or VISE");
        }
        vicehook::find()
    });
    match found {
        Some(Ok((major, minor, patch))) => log::info(&format!("ViceHook {major}.{minor}.{patch}")),
        Some(Err(ref problem)) => log::error(problem),
        None => {}
    }
    matches!(found, Some(Ok(_)))
}

fn tell_player() {
    if find_vicehook() {
        vicehook::notify("VI Interiors is off: see addon-packs.log in its folder");
    }
}

/// The script. ViceHook runs it from the game's own scripts, and it gives every frame back at once. Only the one that began last does anything: when the
/// build and ViceHook have each loaded the library, both have it run.
unsafe extern "C" fn script() {
    static LAST: AtomicU32 = AtomicU32::new(0);
    let own = LAST.fetch_add(1, Ordering::Relaxed) + 1;
    let mut last = Instant::now();
    let mut known = [0, 0];
    loop {
        if LAST.load(Ordering::Relaxed) != own {
            vicehook::next_frame();
            continue;
        }
        let seconds = last.elapsed().as_secs_f64();
        last = Instant::now();
        // SAFETY: this is the script thread.
        unsafe { held_lights::frame() }
        if !STOPPED.load(Ordering::Relaxed)
            && let Some(tick) = TICK.get()
        {
            // SAFETY: this is the script thread; the native takes nothing.
            let player = unsafe { hooks::Natives.call::<2>(PLAYER_PED_ID, &[]) };
            let ready = player.is_some_and(|player| player != [0, 0]);
            if ready && !IN_WORLD.swap(true, Ordering::Relaxed) {
                in_world();
            }
            if ready && player != Some(known) {
                // Another player character: a save was loaded, or Jason and Lucia changed places.
                known = player.unwrap_or(known);
                // SAFETY: as above.
                unsafe { people::start_over() }
                let count = after_load::again(|native, values| {
                    // SAFETY: as above; these are the calls that the mod made before.
                    unsafe { vicehook::call(native, values) };
                });
                if count > 0 {
                    log::info(&format!("another player character, as after loading a save: {count} changes of the world made again"));
                }
            }
            let frame = FRAME.fetch_add(1, Ordering::Relaxed);
            // SAFETY: as above.
            unsafe { made::frame(frame, seconds, ready) }
            if ready && frame % FRAMES_BETWEEN_MARKER_CHECKS == 0 {
                // SAFETY: as above.
                unsafe { markers::keep(player.filter(|_| markers::by_distance()).and_then(|player| markers::place_of(player))) }
            }
            if ready {
                // SAFETY: as above; `call_void` keeps in mind what has to be made again after a load.
                emptied::keep(|native, values| unsafe {
                    if native == emptied::HAS_MODEL_LOADED {
                        return hooks::Natives.call::<1>(native, values).map_or(0, |[loaded]| loaded);
                    }
                    hooks::Natives.call_void(native, values);
                    0
                });
            }
            if let (true, Some(player)) = (ready, player) {
                // SAFETY: as above.
                unsafe {
                    diary::keep(player, frame, seconds);
                    locked::keep();
                    people::keep(player, seconds);
                    seats::keep(player, seconds);
                    map_shapes::keep(frame);
                }
            }
            if let Err(panic) = catch_unwind(AssertUnwindSafe(|| tick(frame, seconds, ready))) {
                STOPPED.store(true, Ordering::Relaxed);
                log::error(&format!("the mod stopped: {}", reason(&panic)));
            }
        }
        vicehook::next_frame();
    }
}

fn in_world() {
    log::write(LogLevel::Info, "the player is in the world");
    log::info(&diary::build());
    made::in_world();
    let missed = hooks::never_called();
    let base = image::find();
    if hooks::no_room_for_models() && packs::are_there() {
        log::error("the build loads the mod too late. With cnf: install cnf-loader, and put addon-packs.asi in bin/mods, also if you have VISE. With another build: see README.md");
        vicehook::notify("VI Interiors is loaded too late and stays off. With cnf: see addon-packs.log");
    } else if base.is_some_and(packs::none_found) {
        log::error("the game does not find the files of the packs, so no interior is loaded. Is there another mod that changes how the game opens files?");
        vicehook::notify("VI Interiors: the game does not find its files, see addon-packs.log");
    } else if !missed.is_empty() || base.is_some_and(packs::came_late) {
        log::error("the game read its packs before the mod was in place, so no interior is loaded. Start the game again");
        if base.is_some_and(|base| hooks::calls_at(base + WIN_MAIN) == Some(0)) {
            log::error("the game ran already when the build loaded the mod: with this build it may be too late every time");
        }
        vicehook::notify("VI Interiors came too late: start the game again");
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_folder_beside_the_library_comes_first() {
        let places = places(Path::new(r"D:\lmb\bin\plugins\addon-packs.asi"), Path::new(r"D:\lmb\bin\larp.exe"));
        assert_eq!(places[0], Path::new(r"D:\lmb\bin\plugins\addon-packs"));
        assert!(places.contains(&PathBuf::from(r"D:\lmb\bin\mods\addon-packs")));
    }

    #[test]
    fn waiting_ends() {
        assert_eq!(wait_for(Duration::from_millis(20), |_| None::<()>), None);
        let mut looks = 0;
        let third = |_| {
            looks += 1;
            (looks == 3).then_some(looks)
        };
        assert_eq!(wait_for(Duration::from_secs(5), third), Some(3));
    }
}
