//! What other mods can ask this one, as exports of `addon-packs.asi`. `windows/sdk/vi_interiors.h` tells how to use them from C or C++.
//!
//! They only read or change what the mod itself keeps, so any thread may call them. A function that is there keeps its name and what it takes; what is new
//! comes beside it, and then `ViInteriorsApi` gives a higher number.

use std::ffi::{CString, c_char};

use crate::{diary, locked, markers, people};

const API: i32 = 6;

/// Copies a text with its end to where there is room for `size` bytes. Gives how long it is without the end, also when it did not fit.
///
/// # Safety
/// `out` is null or has room for `size` bytes.
unsafe fn put(text: &str, out: *mut c_char, size: i32) -> i32 {
    let text = CString::new(text).unwrap_or_default();
    let bytes = text.as_bytes_with_nul();
    if !out.is_null() && size as usize >= bytes.len() && size > 0 {
        // SAFETY: the caller's; it fits.
        unsafe { std::ptr::copy_nonoverlapping(bytes.as_ptr().cast(), out, bytes.len()) };
    }
    bytes.len() as i32 - 1
}

/// Which of these functions there are.
#[unsafe(no_mangle)]
pub extern "system" fn ViInteriorsApi() -> i32 {
    API
}

/// How many interiors there are. They keep their numbers, from 0, until the game stops; next time a building may have another.
#[unsafe(no_mangle)]
pub extern "system" fn ViInteriorCount() -> i32 {
    diary::with(|rooms, _| rooms.len() as i32)
}

/// The interior's name, which stays the same between versions: `int_church`. Gives its length, or -1 when there is no such interior.
///
/// # Safety
/// `out` is null or has room for `size` bytes.
#[unsafe(no_mangle)]
pub unsafe extern "system" fn ViInteriorName(index: i32, out: *mut c_char, size: i32) -> i32 {
    let name = diary::with(|rooms, _| rooms.get(index as usize).map(|room| room.name.clone()));
    // SAFETY: the caller's.
    name.map_or(-1, |name| unsafe { put(&name, out, size) })
}

/// A place on its floor, a step inside. Gives 1, or 0 when there is no such interior.
///
/// # Safety
/// `out` has room for three numbers.
#[unsafe(no_mangle)]
pub unsafe extern "system" fn ViInteriorPlace(index: i32, out: *mut [f32; 3]) -> i32 {
    let place = diary::with(|rooms, _| rooms.get(index as usize).map(|room| room.inside));
    let (Some(place), false) = (place, out.is_null()) else { return 0 };
    // SAFETY: the caller's.
    unsafe { out.write_unaligned(place) };
    1
}

/// The interior that the player is in, or -1: outside, or in one of the game's own.
#[unsafe(no_mangle)]
pub extern "system" fn ViPlayerInterior() -> i32 {
    diary::with(|rooms, now| now.and_then(|now| rooms.iter().position(|room| room.name == now)).map_or(-1, |at| at as i32))
}

/// Who of the mod's people is there now, each as the game's own 16-byte handle. Gives how many there are, also when there was no room for all.
/// They are only there while the player is near.
///
/// # Safety
/// `out` is null or has room for `most` handles.
#[unsafe(no_mangle)]
pub unsafe extern "system" fn ViInteriorPeople(index: i32, out: *mut [u64; 2], most: i32) -> i32 {
    let Some(name) = diary::with(|rooms, _| rooms.get(index as usize).map(|room| room.name.clone())) else { return 0 };
    let there = people::there(&name);
    if !out.is_null() {
        for (at, ped) in there.iter().take(most.max(0) as usize).enumerate() {
            // SAFETY: the caller's; no further than there is room.
            unsafe { out.add(at).write_unaligned(*ped) };
        }
    }
    there.len() as i32
}

/// Takes the mod's markers off the map (0) and keeps them off until the game stops, or brings them back (1), within a few seconds. With `map_markers = 0`
/// in `settings.ini` there are none in either case; that file is not changed. It can be called before the markers are made. `reserved` is 0. Gives 1.
/// Since `ViInteriorsApi` 6.
#[unsafe(no_mangle)]
pub extern "system" fn ViInteriorMarkers(show: i32, _reserved: i32) -> i32 {
    markers::hide(show == 0);
    1
}

/// Says that who lives in an interior is out (1) or at home (0), until the game stops. It holds from the next time that the player comes near: who is there
/// already stays until the player is far away, and nobody comes in while the player is near. Gives 1, or 0 when there is no such interior. Since
/// `ViInteriorsApi` 4.
#[unsafe(no_mangle)]
pub extern "system" fn ViInteriorPeopleAway(index: i32, away: i32) -> i32 {
    let name = diary::with(|rooms, _| rooms.get(index as usize).map(|room| room.name.clone()));
    if let Some(name) = &name {
        people::send_out(name, away != 0);
    }
    i32::from(name.is_some())
}

/// Gives the people of an interior to your mod (1), or back to this one (0): it then gives them nothing to do, and does not take them out of what you let
/// them do. They still come and go with the player. Holds until the game stops. Gives 1, or 0 when there is no such interior. Since `ViInteriorsApi` 5.
#[unsafe(no_mangle)]
pub extern "system" fn ViInteriorPeopleYours(index: i32, yours: i32) -> i32 {
    let name = diary::with(|rooms, _| rooms.get(index as usize).map(|room| room.name.clone()));
    if let Some(name) = &name {
        people::give_away(name, yours != 0);
    }
    i32::from(name.is_some())
}

/// Whether the building is locked: 1 until the player breaks in or a mod unlocks it. Since `ViInteriorsApi` 2.
#[unsafe(no_mangle)]
pub extern "system" fn ViInteriorLocked(index: i32) -> i32 {
    let name = diary::with(|rooms, _| rooms.get(index as usize).map(|room| room.name.clone()));
    i32::from(name.is_some_and(|name| locked::is_locked(&name)))
}

/// Locks any building, a shop or a church too, until the player breaks in, a mod unlocks it or the game stops. Gives 1, or 0 when the mod knows
/// no door of it. Since `ViInteriorsApi` 2.
#[unsafe(no_mangle)]
pub extern "system" fn ViInteriorLock(index: i32) -> i32 {
    let name = diary::with(|rooms, _| rooms.get(index as usize).map(|room| room.name.clone()));
    i32::from(name.is_some_and(|name| locked::lock(&name, locked::Kind::Breakable)))
}

/// As `ViInteriorLock`, and how: 1 as that one does, 2 so that the player cannot break the door open and needs a snap gun. Can change how a
/// locked building is locked. Gives 1, or 0 for another number or when the mod knows no door of it. Since `ViInteriorsApi` 3.
#[unsafe(no_mangle)]
pub extern "system" fn ViInteriorLockAs(index: i32, kind: i32) -> i32 {
    let kind = match kind {
        1 => locked::Kind::Breakable,
        2 => locked::Kind::Picked,
        _ => return 0,
    };
    let name = diary::with(|rooms, _| rooms.get(index as usize).map(|room| room.name.clone()));
    i32::from(name.is_some_and(|name| locked::lock(&name, kind)))
}

/// Unlocks a building for as long as the game runs. Gives 1, or 0 when it was not locked. Since `ViInteriorsApi` 2.
#[unsafe(no_mangle)]
pub extern "system" fn ViInteriorUnlock(index: i32) -> i32 {
    let name = diary::with(|rooms, _| rooms.get(index as usize).map(|room| room.name.clone()));
    i32::from(name.is_some_and(|name| locked::unlock(&name)))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_text_goes_out_whole_or_not_at_all() {
        let mut out = [1 as c_char; 8];
        // SAFETY: as much room as is told.
        unsafe {
            assert_eq!((put("church", out.as_mut_ptr(), 6), out[0]), (6, 1));
            assert_eq!((put("church", out.as_mut_ptr(), 7), out[0], out[6], out[7]), (6, b'c' as c_char, 0, 1));
            assert_eq!((put("church", std::ptr::null_mut(), 0), put("church", out.as_mut_ptr(), -1)), (6, 6));
        }
    }

    #[test]
    fn what_is_not_there_gives_no_answer() {
        // SAFETY: nothing is written for an interior that is not there.
        unsafe {
            assert_eq!((ViInteriorName(-1, std::ptr::null_mut(), 0), ViInteriorName(9999, std::ptr::null_mut(), 0)), (-1, -1));
            assert_eq!((ViInteriorPlace(9999, std::ptr::null_mut()), ViInteriorPeople(9999, std::ptr::null_mut(), 5)), (0, 0));
            assert_eq!((ViInteriorPeopleAway(9999, 1), ViInteriorPeopleAway(-1, 0)), (0, 0));
            assert_eq!((ViInteriorPeopleYours(9999, 1), ViInteriorPeopleYours(-1, 0)), (0, 0));
            assert_eq!((ViInteriorLockAs(9999, 2), ViInteriorLockAs(0, 3)), (0, 0));
            assert_eq!((ViInteriorLocked(9999), ViInteriorLock(9999), ViInteriorUnlock(-1)), (0, 0, 0));
        }
    }
}
