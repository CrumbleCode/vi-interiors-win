//! `addon-packs-early.dll`: has the build itself load `addon-packs.asi`, before the game begins.
//!
//! Builds leave the `.asi` files beside ViceHook to ViceHook, which loads them some time after its own start. On some computers the game has read its list
//! of packs by then, and no interior is loaded. A `.dll` in the same folder they load themselves, and wait for it. This one only loads the mod beside it.
//! ViceHook comes by later as before, and the mod sees to it that it runs once.

use std::ffi::c_void;

const DLL_PROCESS_ATTACH: u32 = 1;
const ROOM: usize = 32_768;
const MOD: &str = "addon-packs.asi";

#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetModuleFileNameW(module: *mut c_void, name: *mut u16, size: u32) -> u32;
    fn LoadLibraryW(name: *const u16) -> *mut c_void;
}

/// # Safety
/// Windows calls it.
#[unsafe(no_mangle)]
pub unsafe extern "system" fn DllMain(module: *mut c_void, reason: u32, _: *mut c_void) -> i32 {
    if reason == DLL_PROCESS_ATTACH {
        let mut name = vec![0u16; ROOM];
        // SAFETY: writes at most as much as there is room for; the name ends in zero. What the mod does as it is loaded is start a thread, which is allowed here.
        unsafe {
            let length = GetModuleFileNameW(module, name.as_mut_ptr(), ROOM as u32) as usize;
            if let Some(slash) = name[..length].iter().rposition(|&c| c == u16::from(b'\\')) {
                name.truncate(slash + 1);
                name.extend(MOD.encode_utf16().chain([0]));
                LoadLibraryW(name.as_ptr());
            }
        }
    }
    1
}
