//! ViceHook's exports, found in the copy that is loaded: its own `ViceHook.dll` or the one VISE brings, which has the same.

use std::ffi::{CStr, c_char, c_void};
use std::sync::OnceLock;

use windows_sys::Win32::Foundation::HMODULE;
use windows_sys::Win32::System::LibraryLoader::{GetModuleHandleW, GetProcAddress};

/// A model, the address of a 16-byte place, the direction, and where the 16-byte handle goes.
type SpawnPed = unsafe extern "C" fn(u64, *const Place, f32, *mut [u64; 2]) -> i32;

#[repr(C, align(16))]
struct Place([f32; 4]);

const TOAST: i32 = 11;
const NOTICE_SECONDS: f32 = 8.0;

struct ViceHook {
    register: unsafe extern "C" fn(HMODULE, unsafe extern "C" fn()),
    wait: unsafe extern "C" fn(u32),
    native: unsafe extern "C" fn(u64),
    push: unsafe extern "C" fn(u64),
    call: unsafe extern "C" fn() -> *const u64,
    exists: unsafe extern "C" fn(u64) -> i32,
    notify: unsafe extern "C" fn(*const std::ffi::c_char),
    /// Not in the oldest versions.
    spawn_ped: Option<SpawnPed>,
    /// These are newer: a line on the screen, and a button with words.
    notice: Option<unsafe extern "C" fn(i32, *const c_char, f32) -> i32>,
    prompt: Option<unsafe extern "C" fn(*const c_char, u32) -> i32>,
    prompt_delete: Option<unsafe extern "C" fn(i32)>,
    version: u32,
}

static VICEHOOK: OnceLock<ViceHook> = OnceLock::new();

/// Finds ViceHook if it is loaded. Its version, or what is wrong.
pub fn find() -> Option<Result<(u32, u32, u32), String>> {
    let name: Vec<u16> = "ViceHook.dll\0".encode_utf16().collect();
    // SAFETY: a name that ends in zero.
    let module = unsafe { GetModuleHandleW(name.as_ptr()) };
    if module.is_null() {
        return None;
    }
    Some(load(module).map(|found| {
        let version = VICEHOOK.get_or_init(|| found).version;
        (version >> 16, version >> 8 & 0xFF, version & 0xFF)
    }))
}

fn load(module: HMODULE) -> Result<ViceHook, String> {
    let export = |name: &CStr| {
        // SAFETY: a loaded module and a name that ends in zero.
        let found = unsafe { GetProcAddress(module, name.as_ptr().cast()) };
        found.map(|function| function as *const c_void).ok_or_else(|| format!("ViceHook.dll has no {}", name.to_string_lossy()))
    };
    // SAFETY: the signatures in ViceHook's main.h, which it promises to keep.
    unsafe {
        let version: unsafe extern "C" fn() -> u32 = std::mem::transmute(export(c"getHookVersion")?);
        Ok(ViceHook {
            register: std::mem::transmute::<*const c_void, _>(export(c"scriptRegister")?),
            wait: std::mem::transmute::<*const c_void, _>(export(c"scriptWait")?),
            native: std::mem::transmute::<*const c_void, _>(export(c"nativeInit")?),
            push: std::mem::transmute::<*const c_void, _>(export(c"nativePush64")?),
            call: std::mem::transmute::<*const c_void, _>(export(c"nativeCall")?),
            exists: std::mem::transmute::<*const c_void, _>(export(c"nativeExists")?),
            notify: std::mem::transmute::<*const c_void, _>(export(c"showNotification")?),
            spawn_ped: export(c"spawnPed").ok().map(|found| std::mem::transmute::<*const c_void, SpawnPed>(found)),
            notice: export(c"hudNotice").ok().map(|found| std::mem::transmute::<*const c_void, unsafe extern "C" fn(i32, *const c_char, f32) -> i32>(found)),
            prompt: export(c"hudPromptFor").ok().map(|found| std::mem::transmute::<*const c_void, unsafe extern "C" fn(*const c_char, u32) -> i32>(found)),
            prompt_delete: export(c"hudPromptDelete").ok().map(|found| std::mem::transmute::<*const c_void, unsafe extern "C" fn(i32)>(found)),
            version: version(),
        })
    }
}

/// Has ViceHook run `main` as a script of ours. Call after [`find`].
pub fn register(module: usize, main: unsafe extern "C" fn()) {
    if let Some(hook) = VICEHOOK.get() {
        // SAFETY: `main` is in this library, which never unloads.
        unsafe { (hook.register)(module as HMODULE, main) }
    }
}

/// Gives the frame back to the game, from a script.
pub fn next_frame() {
    if let Some(hook) = VICEHOOK.get() {
        // SAFETY: outside a script it does nothing.
        unsafe { (hook.wait)(0) }
    }
}

/// A line of the game's own on the screen, from a script. VISE's ViceHook only writes what the older `showNotification` is given in its log.
pub fn notify(message: &str) {
    if let (Some(hook), Ok(message)) = (VICEHOOK.get(), std::ffi::CString::new(message)) {
        // SAFETY: ViceHook copies the text.
        unsafe {
            if hook.notice.is_none_or(|notice| notice(TOAST, message.as_ptr(), NOTICE_SECONDS) == 0) {
                (hook.notify)(message.as_ptr());
            }
        }
    }
}

/// The game's own sign of the button for an action, with these words, until [`prompt_off`]. Its number, if there is one.
///
/// # Safety
/// On the script thread.
pub unsafe fn prompt(words: &CStr, action: u32) -> Option<i32> {
    // SAFETY: the caller's; ViceHook copies the text.
    Some(unsafe { (VICEHOOK.get()?.prompt?)(words.as_ptr(), action) }).filter(|number| *number != 0)
}

/// # Safety
/// On the script thread, for a number that [`prompt`] gave.
pub unsafe fn prompt_off(number: i32) {
    if let Some(delete) = VICEHOOK.get().and_then(|hook| hook.prompt_delete) {
        // SAFETY: the caller's.
        unsafe { delete(number) }
    }
}

/// Makes a person, which takes a few frames.
///
/// # Safety
/// On the script thread, for a model of a person that is loaded.
pub unsafe fn spawn_ped(model: u64, [x, y, z]: [f32; 3], heading: f32) -> Option<[u64; 2]> {
    let spawn = VICEHOOK.get()?.spawn_ped?;
    let mut made = [0; 2];
    // SAFETY: the caller's; a C++ function takes a 16-byte value by its address.
    let there = unsafe { spawn(model, &Place([x, y, z, 0.0]), heading, &mut made) };
    (there != 0 && made != [0; 2]).then_some(made)
}

/// # Safety
/// On the script thread; the arguments must be what the native takes.
pub unsafe fn call(native: u64, arguments: &[u64]) -> Option<*const u64> {
    let hook = VICEHOOK.get()?;
    // SAFETY: the caller's.
    unsafe {
        if (hook.exists)(native) == 0 {
            return None;
        }
        (hook.native)(native);
        arguments.iter().for_each(|&argument| (hook.push)(argument));
        let results = (hook.call)();
        (!results.is_null()).then_some(results)
    }
}
