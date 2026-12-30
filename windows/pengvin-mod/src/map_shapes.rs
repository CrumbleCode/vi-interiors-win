//! Draws our buildings on the game's map as it draws its own that one can enter: darker than the others. `map_buildings = 0` in `settings.ini`
//! leaves them as they were.
//!
//! The game has a drawing of each of its own such buildings, in a dictionary per square of the map. Whenever it draws the map it makes a list
//! of those that are in sight, and draws that list in the darker colour. The drawings of ours are in packs whose names begin with `vi_map`,
//! each with a dictionary of that same name (map_shapes.py makes them). The game's own functions load it, through a square of the map that only
//! we have; then, just before the list is drawn, ours are added to it. Nothing of the game's is replaced.

use std::collections::HashSet;
use std::ffi::c_void;
use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Mutex, OnceLock};

use crate::hooks::{Hooks, Regs};
use crate::locked::hash;
use crate::{image, log};

/// What comes after the name of a building: some have a second drawing, as the game's map has them in two parts.
const PARTS: [&str; 2] = ["", "_2"];
/// What the names of the packs begin with.
pub const PACK: &str = "vi_map";

/// In the function that draws the map: the list is made, `ax` is how many are in it, and it is not looked at yet.
const LIST_IS_MADE: usize = 0x2A6_C038;
const LIST_IS_MADE_BYTES: [u8; 7] = [0x48, 0x8B, 0x8E, 0x58, 0x07, 0, 0];
/// `(list, room, count)`: makes the list larger, and keeps the `count` that are in it.
const MAKE_ROOM: usize = 0x1FB_E9E0;
const MAKE_ROOM_BYTES: [u8; 8] = [0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57];
type MakeRoom = unsafe extern "win64" fn(*mut List, u32, u32);
/// The list in what `rsi` points to there.
const LIST_AT: usize = 0x7E0;

/// The functions of a square with buildings: finds its dictionary by the name's 64-bit hash, says whether somebody wants it, and puts the
/// drawings with the buildings once it is there, giving whether it is still on its way.
const FIND: usize = 0x2A5_8D30;
const FIND_BYTES: [u8; 7] = [0x44, 0x8B, 0x15, 0x61, 0x5A, 0xED, 0x07];
const WANT: usize = 0x2A5_8EB0;
const WANT_BYTES: [u8; 8] = [0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54];
const IS_COMING: usize = 0x2A5_9190;
const IS_COMING_BYTES: [u8; 8] = [0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57];
type Find = unsafe extern "win64" fn(*mut Square, u64) -> u8;
type Want = unsafe extern "win64" fn(*mut Square, u8, u32) -> u8;
type IsComing = unsafe extern "win64" fn(*mut Square) -> u8;
/// Who wants it: any number.
const US: u32 = 0x5649_4D50;

const FRAMES_BETWEEN_TRIES: u32 = 30;
/// After so many tries a dictionary that the game does not know is given up.
const TRIES: u32 = 40;

/// A list of the game's.
#[repr(C)]
struct List {
    items: *mut Drawn,
    count: u16,
    room: u16,
}

/// One of that list. `look` 0 and `shown` 0 are those of a building that the player is not in.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq)]
struct Drawn {
    look: i32,
    name: u32,
    building: u32,
    _none: u32,
    drawing: usize,
    distance_squared: f32,
    shown: f32,
}

/// A building of a square, as the game has it.
#[repr(C, align(16))]
#[derive(Clone, Copy, Debug)]
struct Building {
    name: u32,
    kind: u32,
    number: u32,
    parent: u32,
    more: [u32; 4],
    middle: [f32; 4],
    drawing: usize,
    _none: usize,
}

/// A square of the map with buildings, as the game makes it before it knows its name. No other code of the game's gets to see ours.
#[repr(C, align(16))]
struct Square {
    functions: usize,
    kind: u32,
    dictionary: u32,
    wanted_by: [u64; 2],
    place: u32,
    _none: u32,
    column_and_row: u32,
    is_there: u8,
    _padding: [u8; 3],
    contents: usize,
    buildings: *mut Building,
    count: u16,
    room: u16,
    _end: u32,
}

const _: () = assert!(size_of::<Drawn>() == 0x20 && size_of::<Building>() == 0x40 && size_of::<Square>() == 0x50);
const _: () = assert!(std::mem::offset_of!(Building, drawing) == 0x30 && std::mem::offset_of!(Square, wanted_by) == 0x10);
const _: () = assert!(std::mem::offset_of!(Square, is_there) == 0x2C && std::mem::offset_of!(Square, contents) == 0x30);
const _: () = assert!(std::mem::offset_of!(Square, buildings) == 0x38 && std::mem::offset_of!(Square, room) == 0x42);

enum State {
    Unknown { tries: u32 },
    Coming,
    Done,
}

struct Dictionary {
    name: String,
    /// Never freed: the game may hold on to it.
    square: &'static mut Square,
    state: State,
}

// SAFETY: only the script thread uses the pointers in it.
unsafe impl Send for Dictionary {}

/// A drawing that is there, for the list.
#[derive(Clone, Copy)]
struct Ours {
    name: u32,
    drawing: usize,
    middle: [f32; 3],
}

static TITLE_BASE: OnceLock<usize> = OnceLock::new();
static DICTIONARIES: Mutex<Vec<Dictionary>> = Mutex::new(Vec::new());
static OURS: Mutex<Vec<Ours>> = Mutex::new(Vec::new());
static DRAWN: AtomicBool = AtomicBool::new(false);

/// The game's 64-bit hash of a file's name: the first half of MurmurHash3's 128 bits, of the name in small letters.
fn name64(name: &str) -> u64 {
    const C1: u64 = 0x87C3_7B91_1142_53D5;
    const C2: u64 = 0x4CF5_AD43_2745_937F;
    let last = |mut k: u64| {
        k = (k ^ k >> 33).wrapping_mul(0xFF51_AFD7_ED55_8CCD);
        k = (k ^ k >> 33).wrapping_mul(0xC4CE_B9FE_1A85_EC53);
        k ^ k >> 33
    };
    let first = |k: u64| k.wrapping_mul(C1).rotate_left(31).wrapping_mul(C2);
    let second = |k: u64| k.wrapping_mul(C2).rotate_left(33).wrapping_mul(C1);
    let number = |bytes: &[u8]| bytes.iter().rev().fold(0, |sum, byte| sum << 8 | u64::from(*byte));
    let name = name.to_ascii_lowercase().into_bytes();
    let (mut a, mut b) = (0u64, 0u64);
    let mut blocks = name.chunks_exact(16);
    for block in &mut blocks {
        a = (a ^ first(number(&block[..8]))).rotate_left(27).wrapping_add(b).wrapping_mul(5).wrapping_add(0x52DC_E729);
        b = (b ^ second(number(&block[8..]))).rotate_left(31).wrapping_add(a).wrapping_mul(5).wrapping_add(0x3849_5AB5);
    }
    let rest = blocks.remainder();
    if rest.len() > 8 {
        b ^= second(number(&rest[8..]));
    }
    if !rest.is_empty() {
        a ^= first(number(&rest[..rest.len().min(8)]));
    }
    a ^= name.len() as u64;
    b ^= name.len() as u64;
    a = a.wrapping_add(b);
    b = b.wrapping_add(a);
    last(a).wrapping_add(last(b))
}

/// The names of the drawings of the interiors that are there, and their places. The names are those of their packs without `int_`.
fn drawings(mod_dir: &Path) -> Vec<(u32, [f32; 3])> {
    let files = std::fs::read_dir(mod_dir.join("interiors")).into_iter().flatten().flatten().map(|entry| entry.path());
    let one = |path: std::path::PathBuf| {
        let interior: serde_json::Value = serde_json::from_slice(&std::fs::read(path).ok()?).ok()?;
        let name = interior.get("pack")?.as_str()?;
        let inside = interior.get("inside")?.as_array()?.iter().map(|v| Some(v.as_f64()? as f32)).collect::<Option<Vec<_>>>()?;
        mod_dir.join("pack").join(name).join("setup2.xml").is_file().then_some(())?;
        let (name, inside) = (name.strip_prefix("int_").unwrap_or(name), inside.try_into().ok()?);
        Some(PARTS.map(|part| (hash(&format!("{name}{part}")), inside)))
    };
    let mut known = HashSet::new();
    files.filter(|path| path.extension().is_some_and(|kind| kind == "json")).filter_map(one).flatten().filter(|(name, _)| known.insert(*name)).collect()
}

/// The packs with drawings.
fn dictionaries(mod_dir: &Path) -> Vec<String> {
    let packs = std::fs::read_dir(mod_dir.join("pack")).into_iter().flatten().flatten().filter(|entry| entry.path().join("setup2.xml").is_file());
    let mut names: Vec<String> = packs.map(|entry| entry.file_name().to_string_lossy().into_owned()).filter(|name| name.starts_with(PACK)).collect();
    names.sort();
    names
}

fn square(buildings: &[(u32, [f32; 3])]) -> &'static mut Square {
    let rows: Vec<Building> = buildings.iter().map(|&(name, [x, y, z])| Building {
        name, kind: 0, number: 0, parent: 0, more: [0; 4], middle: [x, y, z, 0.0], drawing: 0, _none: 0,
    }).collect();
    let rows = Box::leak(rows.into_boxed_slice());
    let count = u16::try_from(rows.len()).unwrap_or(u16::MAX);
    Box::leak(Box::new(Square {
        functions: 0, kind: 2, dictionary: 0x0FFF_FFFF, wanted_by: [0; 2], place: 0x3F_FFFF, _none: 0, column_and_row: 0, is_there: 0, _padding: [0; 3],
        contents: 0, buildings: rows.as_mut_ptr(), count, room: count, _end: 0,
    }))
}

/// Stages the hook if there are drawings. Without it, as in another build of the game, the map is as it was: no reason for the mod to be off.
pub fn stage(title_base: usize, mod_dir: &str) {
    let mod_dir = Path::new(mod_dir);
    let names = dictionaries(mod_dir);
    if names.is_empty() {
        return;
    }
    let is = |place: usize, bytes: &[u8]| {
        let mut there = vec![0; bytes.len()];
        image::read(title_base + place, &mut there) && there == bytes
    };
    if !(is(FIND, &FIND_BYTES) && is(WANT, &WANT_BYTES) && is(IS_COMING, &IS_COMING_BYTES) && is(MAKE_ROOM, &MAKE_ROOM_BYTES)) {
        return log::warn("our buildings are not darker on the map: the game's code for it is not as expected");
    }
    // SAFETY: one whole instruction of build 1.0.2.1, compared before anything is written. What jumps there jumps to its start.
    if !unsafe { Hooks.stage_before(title_base + LIST_IS_MADE, &LIST_IS_MADE_BYTES, add_ours, 0, false) } {
        return log::warn("our buildings are not darker on the map: another mod changed the same code");
    }
    let buildings = drawings(mod_dir);
    let _ = TITLE_BASE.set(title_base);
    *DICTIONARIES.lock().unwrap_or_else(|broken| broken.into_inner()) =
        names.into_iter().map(|name| Dictionary { name, square: square(&buildings), state: State::Unknown { tries: 0 } }).collect();
}

/// Has the game load the drawings, and takes them when they are there. Every frame until then.
///
/// # Safety
/// On the script thread, with the player in the world.
pub unsafe fn keep(frame: u32) {
    let Some(&title_base) = TITLE_BASE.get() else { return };
    let mut all = DICTIONARIES.lock().unwrap_or_else(|broken| broken.into_inner());
    if all.is_empty() || !frame.is_multiple_of(FRAMES_BETWEEN_TRIES) {
        return;
    }
    // SAFETY: the functions at these addresses in 1.0.2.1; `stage` compared how they begin. They get a square as the game makes it, that stays.
    let (find, want, is_coming) = unsafe {
        let at = |place: usize| (title_base + place) as *const c_void;
        (std::mem::transmute::<*const c_void, Find>(at(FIND)), std::mem::transmute::<*const c_void, Want>(at(WANT)), std::mem::transmute::<*const c_void, IsComing>(at(IS_COMING)))
    };
    for one in all.iter_mut() {
        let square: *mut Square = &mut *one.square;
        // SAFETY: as above.
        unsafe {
            match &mut one.state {
                State::Unknown { tries } => {
                    if find(square, name64(&one.name)) != 0 {
                        want(square, 1, US);
                        one.state = State::Coming;
                    } else {
                        *tries += 1;
                        if *tries == TRIES {
                            log::warn(&format!("the game does not know {}: those buildings are not darker on the map", one.name));
                            one.state = State::Done;
                        }
                    }
                }
                State::Coming if is_coming(square) == 0 && one.square.is_there == 1 => {
                    let rows = std::slice::from_raw_parts(one.square.buildings, usize::from(one.square.count));
                    let found: Vec<Ours> = rows.iter().filter(|row| row.drawing != 0).map(|row| {
                        let [x, y, z, _] = row.middle;
                        Ours { name: row.name, drawing: row.drawing, middle: [x, y, z] }
                    }).collect();
                    log::info(&format!("{}: {} buildings are darker on the map", one.name, found.len()));
                    let mut ours = OURS.lock().unwrap_or_else(|broken| broken.into_inner());
                    for new in found {
                        if !ours.iter().any(|known| known.name == new.name) {
                            ours.push(new);
                        }
                    }
                    one.state = State::Done;
                }
                State::Coming | State::Done => {}
            }
        }
    }
    all.retain(|one| !matches!(one.state, State::Done));
}

/// Adds ours to the list, and gives how many are in it then.
///
/// # Safety
/// The list must be one of the game's, and `make_room` its function for such lists.
unsafe fn add(list: *mut List, ours: &[Ours], from: [f32; 3], make_room: MakeRoom) -> u16 {
    // SAFETY: the caller's.
    unsafe {
        let Some(count) = usize::from((*list).count).checked_add(ours.len()).and_then(|count| u16::try_from(count).ok()) else { return (*list).count };
        if (*list).room < count {
            make_room(list, u32::from(count), u32::from((*list).count));
        }
        if (*list).room < count || (*list).items.is_null() {
            return (*list).count;
        }
        for (one, at) in ours.iter().zip(usize::from((*list).count)..) {
            let distance_squared = one.middle.iter().zip(from).map(|(a, b)| (a - b) * (a - b)).sum();
            (*list).items.add(at).write(Drawn { look: 0, name: one.name, building: 0, _none: 0, drawing: one.drawing, distance_squared, shown: 0.0 });
        }
        (*list).count = count;
        count
    }
}

/// Runs just before the game draws its list, on the thread that draws the map.
unsafe extern "C" fn add_ours(_user: usize, regs: *mut Regs) {
    let ours = OURS.lock().unwrap_or_else(|broken| broken.into_inner());
    let Some(title_base) = TITLE_BASE.get().filter(|_| !ours.is_empty()) else { return };
    // SAFETY: rsi is what holds the list there, and xmm7 where the map is seen from. The function has the signature of its other callers.
    unsafe {
        let make_room = std::mem::transmute::<*const c_void, MakeRoom>((title_base + MAKE_ROOM) as *const c_void);
        let [xy, z] = (*regs).xmm[7];
        let from = [xy as u32, (xy >> 32) as u32, z as u32].map(f32::from_bits);
        let count = add(((*regs).rsi as usize + LIST_AT) as *mut List, &ours, from, make_room);
        (*regs).rax = (*regs).rax & !0xFFFF | u64::from(count);
    }
    if !DRAWN.swap(true, Ordering::Relaxed) {
        log::info("the map is drawn with our buildings");
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names_have_the_hashes_of_the_game() {
        assert_eq!(name64("minimap_n01w01_0"), 0xD5AC_1719_ACB0_5EA1);
        assert_eq!(name64("Minimap_n01w01_buildings"), 0xB6B4_66DF_5227_CEE1);
        assert_eq!((name64("vi_map"), name64("vi_map_homes")), (0x459F_35BC_8E17_DF65, 0x72C0_3BDD_CE5B_CFA8));
    }

    #[test]
    fn a_building_can_have_two_drawings() {
        let folder = std::env::temp_dir().join(format!("vi-interiors-{}-drawings", std::process::id()));
        for name in ["interiors", "pack/int_church"] {
            std::fs::create_dir_all(folder.join(name)).unwrap();
        }
        std::fs::write(folder.join("pack/int_church/setup2.xml"), "").unwrap();
        for name in ["int_church", "int_gone"] {
            std::fs::write(folder.join(format!("interiors/{name}.json")), format!(r#"{{"pack": "{name}", "inside": [1, 2, 3]}}"#)).unwrap();
        }
        assert_eq!(drawings(&folder), [(hash("church"), [1.0, 2.0, 3.0]), (hash("church_2"), [1.0, 2.0, 3.0])]);
        std::fs::remove_dir_all(folder).unwrap();
    }

    unsafe extern "win64" fn grow(list: *mut List, room: u32, count: u32) {
        let mut larger = vec![Drawn { look: 9, name: 9, building: 9, _none: 0, drawing: 9, distance_squared: 9.0, shown: 9.0 }; room as usize];
        unsafe {
            larger[..count as usize].copy_from_slice(std::slice::from_raw_parts((*list).items, count as usize));
            (*list).items = Box::leak(larger.into_boxed_slice()).as_mut_ptr();
            (*list).room = room as u16;
        }
    }

    unsafe extern "win64" fn no_memory(_: *mut List, _: u32, _: u32) {}

    #[test]
    fn ours_come_after_the_games_own() {
        let own = Drawn { look: 1, name: 5, building: 6, _none: 0, drawing: 7, distance_squared: 8.0, shown: 1.0 };
        let ours = [Ours { name: 11, drawing: 0x100, middle: [3.0, 4.0, 0.0] }, Ours { name: 12, drawing: 0x200, middle: [0.0; 3] }];
        let mut items = [own];
        let mut list = List { items: items.as_mut_ptr(), count: 1, room: 1 };
        // SAFETY: a list like the game's, and functions like its own.
        unsafe {
            assert_eq!(add(&mut list, &ours, [0.0; 3], no_memory), 1, "without room the list stays");
            assert_eq!(add(&mut list, &ours, [0.0; 3], grow), 3);
            let all = std::slice::from_raw_parts(list.items, 3);
            assert_eq!((all[0], all[1].name, all[1].distance_squared, all[2].drawing), (own, 11, 25.0, 0x200));
            assert_eq!((all[1].look, all[1].shown, list.count), (0, 0.0, 3));
        }
    }
}
