//! Keeps the lamps of a model that is unloaded for some frames more.
//!
//! The game lists the lamps to draw early in a frame, unloads models later in it, and may draw the lamps only after that. A lamp on the
//! list whose model was unloaded is then drawn from data that is gone, and that crashes the game. It takes a model with lamps that
//! goes while the player is beside it, as VI Interiors has at its doorways: the hotel has six spots, and appearing next to it crashed
//! VODKA one time in ten. So what the game would throw away at once waits here until no list can have it any more.
//! Most of the things that show a model's lamps go with it, but not always in the same frame; it waits for those too.
//!
//! The other end of a lamp's life has the same fault. Each lamp has a profile, a small file that the game loads by itself. Beside a building that
//! has just appeared the profiles are not there for up to some seconds, longer when the people of the houses around load too, and the game
//! reads a lamp's profile without a look whether it has one. So a thing whose lamps are not complete is left out until they are. Two small
//! functions do the same for one lamp, on their own way there; they get the look that is missing. Everywhere else the game has it.

use std::cell::Cell;
use std::collections::VecDeque;
use std::sync::Mutex;
use std::sync::atomic::{AtomicUsize, Ordering};

use crate::NOT_THIS_GAME;
use crate::hooks::{Hooks, Regs};

/// The game's function that throws away the lamps of a model: `(lamps)`.
const THROW_AWAY: usize = 0xE1_6740;
const START: [u8; 6] = [0x41, 0x57, 0x41, 0x56, 0x41, 0x55];
/// All lamps in the world: a lock, then how many there are, and the list of them.
const LAMPS_LOCK: usize = 0x849_BC68;
const LAMP_COUNT: usize = 0x849_BC8C;
const LAMPS: usize = 0x849_BC90;
/// The functions that take and give back such a lock: `(lock)`.
const LOCK: usize = 0x4B40;
const UNLOCK: usize = 0x4D9_DAB0;
/// In a lamp in the world: which of a model's lamps it is.
const LAMP_OF: usize = 0xE0;
/// The things that show all lamps of one model: the game's store of them, and in one the list that it shows.
const SHOWN: usize = 0xA9E_C960;
const SHOWN_LIST: usize = 0xE8;

/// The game's function that brings the lamps that a thing shows up to date, every frame and on any thread: `(thing)`.
const BRING_UP_TO_DATE: usize = 0x50B_A4E0;
const ITS_START: [u8; 8] = [0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x55, 0x53];
/// In a thing that shows lamps: how many; and in a lamp of a model: its profile.
const SHOWN_COUNT: usize = 0xE4;
const PROFILE: usize = 0x48;
/// A thing that shows the lamps of nothing (it has no owner, at 0x100): the function does nothing for it.
static NOTHING: [u64; 0x120 / 8] = [0; 0x120 / 8];

/// `(count, lamps, index)`: whether a lamp may be drawn, by a mark in its profile. A lamp beyond the count may.
const MAY_DRAW: usize = 0x4F8_1800;
const MAY_DRAW_CODE: [u8; 32] = [
    0x44, 0x39, 0xC1, 0x76, 0x13, 0x44, 0x89, 0xC0, 0x48, 0x8B, 0x04, 0xC2, 0x48, 0x8B, 0x40, 0x48, 0x8A, 0x40, 0x34, 0x34,
    0x01, 0x24, 0x01, 0xC3, 0xB0, 0x01, 0xEB, 0xF9, 0xCC, 0xCC, 0xCC, 0xCC,
];
/// The same, but a lamp without a profile may not.
const MAY_DRAW_LOOKS: [u8; 32] = [
    0x44, 0x39, 0xC1, 0x76, 0x18, 0x44, 0x89, 0xC0, 0x48, 0x8B, 0x04, 0xC2, 0x48, 0x8B, 0x40, 0x48, 0x48, 0x85, 0xC0, 0x74,
    0x07, 0x8A, 0x40, 0x34, 0x34, 0x01, 0x24, 0x01, 0xC3, 0xB0, 0x01, 0xC3,
];
/// `(thing, out, index)`: the middle of a lamp, from its profile. For a lamp beyond the count it goes on to another function, which takes the
/// middle from the thing itself.
const MIDDLE: usize = 0x56A_6600;
const MIDDLE_CODE: [u8; 64] = [
    0x44, 0x89, 0xC0, 0x44, 0x39, 0x81, 0xE4, 0x00, 0x00, 0x00, 0x76, 0x19, 0x48, 0x8B, 0x89, 0xE8, 0x00, 0x00, 0x00, 0x48,
    0x8B, 0x04, 0xC1, 0x48, 0x8B, 0x40, 0x48, 0xC5, 0xF8, 0x28, 0x40, 0x20, 0xC5, 0xF8, 0x29, 0x02, 0xC3, 0x48, 0x8D, 0x04,
    0x80, 0x48, 0xC1, 0xE0, 0x04, 0x48, 0x03, 0x81, 0xF8, 0x00, 0x00, 0x00, 0x48, 0x89, 0xC1, 0xE9, 0xE4, 0x3E, 0x7F, 0xFF,
    0xCC, 0xCC, 0xCC, 0xCC,
];
/// The same, but a lamp without a profile goes the other way too.
const MIDDLE_LOOKS: [u8; 64] = [
    0x45, 0x89, 0xC0, 0x44, 0x39, 0x81, 0xE4, 0x00, 0x00, 0x00, 0x76, 0x1E, 0x4C, 0x8B, 0x89, 0xE8, 0x00, 0x00, 0x00, 0x4B,
    0x8B, 0x04, 0xC1, 0x48, 0x8B, 0x40, 0x48, 0x48, 0x85, 0xC0, 0x74, 0x0A, 0xC5, 0xF8, 0x28, 0x40, 0x20, 0xC5, 0xF8, 0x29,
    0x02, 0xC3, 0x4B, 0x8D, 0x04, 0x80, 0x48, 0xC1, 0xE0, 0x04, 0x48, 0x03, 0x81, 0xF8, 0x00, 0x00, 0x00, 0x48, 0x91, 0xE9,
    0xE0, 0x3E, 0x7F, 0xFF,
];

/// The frame that is being drawn, the one that is being made ready, and one to be sure.
const FRAMES: u32 = 3;
/// With more lamps than this waiting, as when no frames come, the game throws them away at once, as it always did.
const MOST: usize = 32_768;

/// The lamps of a model, as the game has them.
#[repr(C)]
#[derive(Debug)]
struct Lamps {
    kind: usize,
    room: u32,
    count: u32,
    list: usize,
}

/// A store of the game's with room for a fixed number of things, each of which is in use or not.
#[repr(C)]
struct Store {
    first: usize,
    size: u32,
    room: u32,
    _used: [usize; 3],
    marks: *const u32,
    in_use: u32,
}

struct Waiting {
    frames: u32,
    lamps: Lamps,
}

static TITLE: AtomicUsize = AtomicUsize::new(0);
static WAITING: Mutex<VecDeque<Waiting>> = Mutex::new(VecDeque::new());
/// How many models' lamps were held, and how many were not for want of room.
static HELD: AtomicUsize = AtomicUsize::new(0);
static REFUSED: AtomicUsize = AtomicUsize::new(0);
/// How many times a thing was left out because its lamps were not complete.
static EARLY: AtomicUsize = AtomicUsize::new(0);
/// Microseconds that `frame` took at most.
static SLOWEST: AtomicUsize = AtomicUsize::new(0);

thread_local! {
    static IS_OURS: Cell<bool> = const { Cell::new(false) };
}

/// Runs before the game throws lamps away: takes them out, so that nothing is left to throw away.
unsafe extern "C" fn hold(_user: usize, regs: *mut Regs) {
    if IS_OURS.get() {
        return;
    }
    // SAFETY: rcx is the function's argument, and the game has given it up to this function.
    let lamps = unsafe { &mut *((*regs).rcx as *mut Lamps) };
    if lamps.count == 0 || lamps.list == 0 {
        return;
    }
    let mut waiting = WAITING.lock().unwrap_or_else(|broken| broken.into_inner());
    if waiting.iter().map(|one| one.lamps.count as usize).sum::<usize>() + lamps.count as usize > MOST {
        if REFUSED.fetch_add(1, Ordering::Relaxed) == 0 {
            crate::log::write(crate::LogLevel::Warn, "too many lamps wait to be thrown away: the game does it itself, as without the mod");
        }
        return;
    }
    HELD.fetch_add(1, Ordering::Relaxed);
    let taken = std::mem::replace(lamps, Lamps { kind: lamps.kind, room: 0, count: 0, list: 0 });
    waiting.push_back(Waiting { frames: 0, lamps: taken });
}

/// Whether each lamp that this thing shows has a profile.
///
/// # Safety
/// A thing of the game's that shows lamps, which stays while this looks.
unsafe fn is_complete(thing: usize) -> bool {
    // SAFETY: the caller's; the list has as many lamps as the thing says.
    unsafe {
        let count = ((thing + SHOWN_COUNT) as *const u32).read() as usize;
        let list = ((thing + SHOWN_LIST) as *const *const usize).read();
        list.is_null() || (0..count).all(|index| {
            let lamp = list.add(index).read();
            lamp != 0 && ((lamp + PROFILE) as *const usize).read_volatile() != 0
        })
    }
}

/// Runs before the game brings a thing's lamps up to date: gives it nothing to do as long as they are not complete.
unsafe extern "C" fn wait_for_profiles(_user: usize, regs: *mut Regs) {
    // SAFETY: rcx is the function's argument.
    unsafe {
        let thing = (*regs).rcx as usize;
        if thing != 0 && !is_complete(thing) {
            (*regs).rcx = NOTHING.as_ptr() as u64;
            if EARLY.fetch_add(1, Ordering::Relaxed) == 0 {
                crate::log::debug("lamps without a profile yet are left out until they have one");
            }
        }
    }
}

/// Whether something in the world still has these lamps.
unsafe fn is_shown(title: usize, lamps: &Lamps) -> bool {
    // SAFETY: the places of build 1.0.2.1. The lock keeps the list, and the lamps in it, from changing; the store stays where it is.
    unsafe {
        let store = ((title + SHOWN) as *const *const Store).read();
        if let Some(store) = store.as_ref() {
            let used = (0..store.room as usize).filter(|index| store.first != 0 && !store.marks.add(*index).read() & store.in_use == 0);
            if used.map(|index| store.first + index * store.size as usize).any(|one| ((one + SHOWN_LIST) as *const usize).read() == lamps.list) {
                return true;
            }
        }
        let theirs = std::slice::from_raw_parts(lamps.list as *const usize, lamps.count as usize);
        let lock: extern "win64" fn(usize) = std::mem::transmute(title + LOCK);
        let unlock: extern "win64" fn(usize) = std::mem::transmute(title + UNLOCK);
        lock(title + LAMPS_LOCK);
        let count = ((title + LAMP_COUNT) as *const u32).read() as usize;
        let list = ((title + LAMPS) as *const *const usize).read();
        let found = !list.is_null() && (0..count).any(|index| theirs.contains(&((list.add(index).read() + LAMP_OF) as *const usize).read()));
        unlock(title + LAMPS_LOCK);
        found
    }
}

/// What has waited long enough and is not shown any more.
fn ready(waiting: &mut VecDeque<Waiting>, is_shown: impl Fn(&Lamps) -> bool) -> Vec<Lamps> {
    let mut ready = Vec::new();
    for mut one in std::mem::take(waiting) {
        if one.frames < FRAMES || is_shown(&one.lamps) {
            one.frames += 1;
            waiting.push_back(one);
        } else {
            ready.push(one.lamps);
        }
    }
    ready
}

/// For the log, since the last time: the longest it took in a frame. And of how many models the lamps were held so far, and of how many they still are.
pub fn told() -> String {
    let waiting = WAITING.lock().unwrap_or_else(|broken| broken.into_inner()).len();
    let (held, refused) = (HELD.load(Ordering::Relaxed), REFUSED.load(Ordering::Relaxed));
    let slowest = SLOWEST.swap(0, Ordering::Relaxed) as f64 / 1000.0;
    format!("lamps held of {held} models, of {waiting} still, {refused} refused, {} times without a profile yet, at most {slowest:.1} ms a frame", EARLY.load(Ordering::Relaxed))
}

/// Every frame: throws away what nothing uses any more.
///
/// # Safety
/// Only from the game's script thread.
pub unsafe fn frame() {
    let title = TITLE.load(Ordering::Relaxed);
    if title == 0 {
        return;
    }
    let started = std::time::Instant::now();
    // Not looked at under our lock: the game may throw lamps away, and so want ours, while it has the lock on its own list.
    let queue = || WAITING.lock().unwrap_or_else(|broken| broken.into_inner());
    let mut waiting = std::mem::take(&mut *queue());
    // SAFETY: the game that `stage` was called for; it has given these lamps up to its function.
    let ready = ready(&mut waiting, |lamps| unsafe { is_shown(title, lamps) });
    queue().extend(waiting);
    // SAFETY: the game's function, which was compared before it was hooked.
    let throw_away: extern "win64" fn(*mut Lamps) = unsafe { std::mem::transmute(title + THROW_AWAY) };
    IS_OURS.set(true);
    ready.into_iter().for_each(|mut lamps| throw_away(&mut lamps));
    IS_OURS.set(false);
    SLOWEST.fetch_max(started.elapsed().as_micros() as usize, Ordering::Relaxed);
}

/// Stages the hook.
pub fn stage(title_base: usize) -> Result<(), String> {
    // SAFETY: whole instructions of build 1.0.2.1, compared before anything is written.
    if !unsafe { Hooks.stage_before(title_base + THROW_AWAY, &START, hold, 0, false) } {
        return Err(NOT_THIS_GAME.into());
    }
    // SAFETY: the same.
    if !unsafe { Hooks.stage_before(title_base + BRING_UP_TO_DATE, &ITS_START, wait_for_profiles, 0, false) } {
        return Err(NOT_THIS_GAME.into());
    }
    for (place, code, looks) in [(MAY_DRAW, &MAY_DRAW_CODE[..], &MAY_DRAW_LOOKS[..]), (MIDDLE, &MIDDLE_CODE[..], &MIDDLE_LOOKS[..])] {
        // SAFETY: both are whole functions, up to the filling after them, and are compared before anything is written.
        if !unsafe { Hooks.stage_patch(title_base + place, code, looks) } {
            return Err(NOT_THIS_GAME.into());
        }
    }
    TITLE.store(title_base, Ordering::Relaxed);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    /// What the game's function would find after the hook in it.
    fn after_hook(count: u32, list: usize) -> (usize, u32, usize) {
        let mut lamps = Lamps { kind: 1, room: 8, count, list };
        unsafe { hold(0, &mut Regs { rcx: &raw mut lamps as u64, ..Regs::default() }) };
        (lamps.kind, lamps.count, lamps.list)
    }

    #[test]
    fn a_thing_waits_until_all_its_lamps_have_a_profile() {
        let mut lamps = [[7u64; 0x20]; 2];
        let list = [lamps[0].as_ptr() as usize, lamps[1].as_ptr() as usize];
        let mut thing = [1u64; 0x120 / 8];
        thing[0xE0 / 8] = 2 << 32;
        thing[SHOWN_LIST / 8] = list.as_ptr() as u64;
        let given = |thing: &[u64; 0x120 / 8]| {
            let mut regs = Regs { rcx: thing.as_ptr() as u64, ..Regs::default() };
            unsafe { wait_for_profiles(0, &mut regs) };
            regs.rcx
        };
        assert_eq!(given(&thing), thing.as_ptr() as u64);
        unsafe { (&raw mut lamps[1][PROFILE / 8]).write_volatile(0) };
        assert_eq!(given(&thing), NOTHING.as_ptr() as u64);
        assert_eq!(NOTHING[0x100 / 8], 0, "the function stops at a thing without an owner");
        thing[0xE0 / 8] = 0;
        assert_eq!(given(&thing), thing.as_ptr() as u64, "it shows no lamps");
    }

    /// Code in memory of its own. `far` is where a jump at the end goes, as a place in the same memory with that code.
    fn runnable(code: &[u8], far: Option<&[u8]>) -> usize {
        use windows_sys::Win32::System::Memory::{MEM_COMMIT, MEM_RESERVE, PAGE_EXECUTE_READWRITE, VirtualAlloc};
        unsafe {
            let room = VirtualAlloc(std::ptr::null(), 0x1000, MEM_RESERVE | MEM_COMMIT, PAGE_EXECUTE_READWRITE).cast::<u8>();
            assert!(!room.is_null());
            code.as_ptr().copy_to(room, code.len());
            if let Some(far) = far {
                far.as_ptr().copy_to(room.add(0x100), far.len());
                room.add(code.len() - 4).cast::<i32>().write_unaligned(0x100 - code.len() as i32);
            }
            room as usize
        }
    }

    /// Lamps of a model, the second without a profile. The first's says in its mark whether it may be drawn, and has its middle.
    #[test]
    fn the_two_small_functions_look_for_a_profile() {
        for mark in [0u32, 1] {
            let mut profile = [0u32; 0x10];
            profile[8..12].copy_from_slice(&[5, 6, 7, 8]);
            profile[0x34 / 4] = mark;
            let (mut with, without) = ([1u64; 0x10], [0u64; 0x10]);
            with[PROFILE / 8] = profile.as_ptr() as u64;
            let list = [with.as_ptr() as usize, without.as_ptr() as usize];
            let may_draw: extern "win64" fn(u32, *const usize, u32) -> u8 = unsafe { std::mem::transmute(runnable(&MAY_DRAW_LOOKS, None)) };
            let as_it_was: extern "win64" fn(u32, *const usize, u32) -> u8 = unsafe { std::mem::transmute(runnable(&MAY_DRAW_CODE, None)) };
            assert_eq!(may_draw(2, list.as_ptr(), 0), as_it_was(2, list.as_ptr(), 0));
            assert_eq!(may_draw(2, list.as_ptr(), 0), 1 - mark as u8);
            assert_eq!((may_draw(2, list.as_ptr(), 2), as_it_was(2, list.as_ptr(), 2)), (1, 1), "beyond the count");
            assert_eq!(may_draw(2, list.as_ptr(), 1), 0, "without a profile");

            let own = [0u8; 0x50 * 3];
            let mut thing = [0u64; 0x120 / 8];
            thing[0xE0 / 8] = 2 << 32;
            thing[SHOWN_LIST / 8] = list.as_ptr() as u64;
            thing[0xF8 / 8] = own.as_ptr() as u64;
            // mov [rdx], rcx; ret: it tells which of the thing's own it was given.
            let far = [0x48, 0x89, 0x0A, 0xC3];
            let middle: extern "win64" fn(*const u64, *mut [u32; 4], u32) = unsafe { std::mem::transmute(runnable(&MIDDLE_LOOKS, Some(&far))) };
            #[repr(align(16))]
            struct Out([u32; 4]);
            let ask = |index| {
                let mut out = Out([0; 4]);
                middle(thing.as_ptr(), &mut out.0, index);
                out.0
            };
            let its_own = |index: usize| {
                let place = own.as_ptr() as u64 + 0x50 * index as u64;
                [place as u32, (place >> 32) as u32, 0, 0]
            };
            assert_eq!(ask(1), its_own(1), "without a profile");
            assert_eq!(ask(2), its_own(2), "beyond the count");
            let aligned = Out(profile[8..12].try_into().unwrap());
            let whole = [[0u32; 4], [0; 4], aligned.0, [0, mark, 0, 0]];
            #[repr(align(16))]
            struct Profile([[u32; 4]; 4]);
            let whole = Profile(whole);
            let mut with = [1u64; 0x10];
            with[PROFILE / 8] = whole.0.as_ptr() as u64;
            let list = [with.as_ptr() as usize];
            thing[SHOWN_LIST / 8] = list.as_ptr() as u64;
            let mut out = Out([0; 4]);
            middle(thing.as_ptr(), &mut out.0, 0);
            assert_eq!(out.0, [5, 6, 7, 8]);
        }
    }

    #[test]
    fn lamps_wait_until_nothing_shows_them() {
        assert_eq!(after_hook(6, 77), (1, 0, 0), "nothing is left for the game");
        assert_eq!(after_hook(0, 0), (1, 0, 0), "a model without lamps");
        let mut waiting = WAITING.lock().unwrap();
        assert_eq!(waiting.len(), 1);
        for _ in 0..FRAMES {
            assert!(ready(&mut waiting, |_| false).is_empty());
        }
        assert!(ready(&mut waiting, |lamps| lamps.list == 77).is_empty());
        let thrown = ready(&mut waiting, |_| false);
        assert_eq!((thrown.len(), thrown[0].count, thrown[0].list), (1, 6, 77));
        assert!(waiting.is_empty());
        drop(waiting);

        assert_eq!(after_hook(MOST as u32, 78), (1, 0, 0));
        assert_eq!(after_hook(1, 79), (1, 1, 79), "too many are waiting: the game throws them away itself");
        WAITING.lock().unwrap().clear();
    }
}
