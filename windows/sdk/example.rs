//! A whole mod that uses VI Interiors: it writes in `vi_example.log`, beside itself, into which interior the player goes and who is there.
//!
//!     rustc --crate-type cdylib -O -C target-feature=+crt-static -o vi_example.asi example.rs
//!
//! Put `vi_example.asi` where the other mods of your build are. This file may be used in any mod, whatever its licence.
#![allow(non_snake_case)]
use std::ffi::{CString, c_char, c_void};
use std::io::Write;
use std::time::Duration;

unsafe extern "system" {
    fn GetModuleHandleA(name: *const c_char) -> *mut c_void;
    fn GetProcAddress(module: *mut c_void, name: *const c_char) -> *const c_void;
}

struct Interiors {
    name: unsafe extern "system" fn(i32, *mut c_char, i32) -> i32,
    player: unsafe extern "system" fn() -> i32,
    people: unsafe extern "system" fn(i32, *mut [u64; 2], i32) -> i32,
}

/// The functions, when VI Interiors is there and new enough.
fn find() -> Option<Interiors> {
    let text = |text: &str| CString::new(text).unwrap();
    // SAFETY: names that end; each function is what windows/sdk/vi_interiors.h says.
    unsafe {
        let module = GetModuleHandleA(text("addon-packs.asi").as_ptr());
        let function = |name: &str| Some(GetProcAddress(module, text(name).as_ptr())).filter(|found| !module.is_null() && !found.is_null());
        Some(Interiors {
            name: std::mem::transmute::<*const c_void, _>(function("ViInteriorName")?),
            player: std::mem::transmute::<*const c_void, _>(function("ViPlayerInterior")?),
            people: std::mem::transmute::<*const c_void, _>(function("ViInteriorPeople")?),
        })
    }
}

fn watch() {
    let Ok(mut log) = std::fs::File::create(std::env::current_dir().unwrap_or_default().join("vi_example.log")) else { return };
    let interiors = loop {
        match find() {
            Some(found) => break found,
            None => std::thread::sleep(Duration::from_secs(5)),
        }
    };
    let _ = writeln!(log, "VI Interiors is there");
    let mut before = (-1, 0);
    loop {
        // SAFETY: as the header says; there is as much room as is told.
        unsafe {
            let now = (interiors.player)();
            let people = if now < 0 { 0 } else { (interiors.people)(now, std::ptr::null_mut(), 0) };
            if (now, people) != before {
                let mut name = [0u8; 64];
                let length = (interiors.name)(now, name.as_mut_ptr().cast(), 64).clamp(0, 63) as usize;
                let place = if now < 0 { "outside".into() } else { String::from_utf8_lossy(&name[..length]) };
                let _ = writeln!(log, "{place}: {people} people");
                before = (now, people);
            }
        }
        std::thread::sleep(Duration::from_millis(500));
    }
}

#[unsafe(no_mangle)]
extern "system" fn DllMain(_: *mut c_void, reason: u32, _: *mut c_void) -> i32 {
    if reason == 1 {
        std::thread::spawn(watch);
    }
    1
}
