//! Buildings that are locked. `locked_homes` in `settings.ini` says how many of every hundred ordinary homes; 0 leaves them all open. Shops
//! and the like are open. Another mod can lock and unlock any of them.
//!
//! The doors that the packs hang are doors to the game: it has them in its own list, with those of its own houses. So the lock is the game's
//! own too. The mod finds a building's outer doors in that list by their place, and has the game mark them as it marks the shut doors of a
//! house: locked, and to be broken open. The rest is the game's: its words at the door, the push that breaks it open, and what the player has
//! with them for a lock. The mod then sees that a door is no longer locked, and takes the lock from the building's other doors.

use std::path::Path;
use std::sync::Mutex;

use serde_json::Value;

use crate::hooks::Natives;
use crate::{image, log};

/// `(door, by a script, which marks, how, 0)`.
const REQUEST_DOOR_FLAGS: u64 = 0x3952_69F1_9E3F_424E;
/// `(door, how far: from -1 to 1 of a quarter turn, false, 2)`, as the game's own scripts call it. It swings there in a few seconds.
const SET_DOOR_OPEN_RATIO: u64 = 0xD861_1357_9EC7_9365;
/// What a shut house has that can be broken into: the lowest is the lock, and those after it stay when it is gone.
const LOCKED: u32 = 0x1;
const BREAKABLE: u32 = 0x1FC2;
/// Of those, the ones that offer to break it open and that let it break. Without them a door only opens with what the player has for a lock.
const BREAK_OPEN: u32 = 0x400 | 0x800;

/// The game's list of doors: how many groups, and where they are. A group is 16 bytes that say which of its 16 pairs of a door's number and
/// its record are used, and those pairs.
const GROUPS: usize = 0x7C2_2880;
const GROUP: usize = 0x110;
const MOST_GROUPS: u32 = 0x1000;
const RECORD_OBJECT: usize = 0x2C;
const RECORD_FLAGS: usize = 0x34;
/// The game's list of objects: where they are, how big one is, and how many there can be.
const OBJECTS: usize = 0xABB_E2E8;
const OBJECT_NUMBER: u32 = 0x1_FFFF;
const OBJECT_PLACES: usize = 0xF0;

/// Of every building that is given out: its name, and the middle of a doorway to the outside, on the floor.
const DOORS: &str = include_str!("doors.txt");
const HOME: &str = "int_home_";
/// Metres between the middle of a doorway and the hinge of a door in it, over the ground and up or down.
const TO_HINGE: f32 = 0.9;
const STEP: f32 = 0.6;
/// Metres between the hinge of a door between rooms and where its file says that it is.
const AT_HINGE: f32 = 0.15;
/// After so many frames in which it was not in the world, a door is made anew, and shut.
const AWAY: u64 = 600;
/// A round through the list takes about a second.
const GROUPS_A_FRAME: u32 = 2;

type Place = [f32; 3];

#[derive(Debug, PartialEq, Clone)]
struct Doorway {
    building: String,
    middle: Place,
}

/// A door between the rooms of a building that stands open. The game lets a door swing as far to each side from where a pack has it, so the packs
/// have them all shut.
#[derive(Debug, PartialEq, Clone, Copy)]
struct Ajar {
    hinge: Place,
    /// Of a quarter turn, against the clock.
    ratio: f32,
    /// In which frame it was last in the world, if it has been opened.
    seen: Option<u64>,
}

#[derive(Default)]
struct Locks {
    ajar: Vec<Ajar>,
    frame: u64,
    doorways: Vec<Doorway>,
    /// The buildings that are to be locked, and with which marks.
    locked: Vec<(String, u32)>,
    /// The doors that the game has locked for the mod, and of which building. The game can give a number to another door later.
    done: Vec<(u64, String)>,
    title_base: usize,
    group: u32,
}

/// A door of the game's list that is in the world now.
#[derive(Debug, PartialEq, Clone, Copy)]
struct Door {
    number: u64,
    flags: u32,
    hinge: Place,
}

static LOCKS: Mutex<Locks> = Mutex::new(Locks { ajar: Vec::new(), frame: 0, doorways: Vec::new(), locked: Vec::new(), done: Vec::new(), title_base: 0, group: 0 });

fn with<T>(what: impl FnOnce(&mut Locks) -> T) -> T {
    what(&mut LOCKS.lock().unwrap_or_else(|broken| broken.into_inner()))
}

/// The game's 32-bit hash of a name.
pub fn hash(name: &str) -> u32 {
    let mut hash = name.bytes().fold(0u32, |hash, byte| {
        let hash = hash.wrapping_add(byte.to_ascii_lowercase().into());
        let hash = hash.wrapping_add(hash << 10);
        hash ^ hash >> 6
    });
    hash = hash.wrapping_add(hash << 3);
    hash ^= hash >> 11;
    hash.wrapping_add(hash << 15)
}

/// Homes that stay open: the game does not let the player break their doors. Of all the others each door was run into and gave way.
const NEVER_LOCKED: [&str; 8] = [
    "int_home_ky_32_build_04",
    "int_home_ss_27_house_03a",
    "int_home_ss_27_house_03b",
    "int_home_tw3_06_trailer_056",
    "int_home_tw3_08_trailer_42",
    "int_home_tw4_31_04b",
    "int_home_tw7_08_fishhouse",
    "int_home_tw7_24_02",
];

/// Whether a home is one of so many of every hundred. The same homes for everybody, and those of a lower number are among those of a higher.
fn is_chosen(building: &str, of_hundred: u32) -> bool {
    building.starts_with(HOME) && !NEVER_LOCKED.contains(&building) && hash(building) % 100 < of_hundred
}

fn doorway(line: &str) -> Option<Doorway> {
    let mut words = line.split_ascii_whitespace();
    let building = words.next()?.to_owned();
    let mut number = || words.next()?.parse().ok();
    Some(Doorway { building, middle: [number()?, number()?, number()?] })
}

/// The doorways that an extension gives with a building, beside the people in it.
fn given(building: &str, file: &Value) -> Vec<Doorway> {
    let place = |place: &Value| <[f32; 3]>::try_from(place.as_array()?.iter().map(|v| Some(v.as_f64()? as f32)).collect::<Option<Vec<_>>>()?).ok();
    let doors = file.get("doors").and_then(Value::as_array);
    doors.into_iter().flatten().filter_map(place).map(|middle| Doorway { building: building.into(), middle }).collect()
}

/// The doors between rooms that an extension has open in a building.
fn open_ones(file: &Value) -> Vec<Ajar> {
    let one = |door: &Value| {
        let [x, y, z, degrees] = door.as_array()?.as_slice() else { return None };
        let number = |value: &Value| value.as_f64().map(|value| value as f32);
        Some(Ajar { hinge: [number(x)?, number(y)?, number(z)?], ratio: (number(degrees)? / 90.0).clamp(-1.0, 1.0), seen: None })
    };
    file.get("ajar").and_then(Value::as_array).into_iter().flatten().filter_map(one).collect()
}

/// Finds the doorways of the buildings that are there, and chooses the homes to lock.
pub fn prepare(title_base: usize, mod_dir: &Path, of_hundred: u32, buildings: &[String]) {
    let mut doorways: Vec<Doorway> = DOORS.lines().filter_map(doorway).filter(|doorway| buildings.contains(&doorway.building)).collect();
    let people = |building: &str| {
        let file = std::fs::read(mod_dir.join(format!("recipes/{building}.people.json"))).ok()?;
        serde_json::from_slice::<Value>(&file).ok()
    };
    let ajar: Vec<Ajar> = buildings.iter().filter_map(|building| people(building)).flat_map(|file| open_ones(&file)).collect();
    log::info(&format!("{} doors between rooms stand open", ajar.len()));
    for building in buildings {
        if !doorways.iter().any(|doorway| doorway.building == *building) {
            doorways.extend(people(building).map(|file| given(building, &file)).unwrap_or_default());
        }
    }
    let has_door = |building: &&String| doorways.iter().any(|doorway| doorway.building == **building);
    let chosen = buildings.iter().filter(|building| is_chosen(building, of_hundred)).filter(has_door);
    let locked: Vec<_> = chosen.map(|building| (building.clone(), Kind::Breakable.marks())).collect();
    log::info(&format!("{} homes are locked ({of_hundred} of every hundred; locked_homes in settings.ini)", locked.len()));
    with(|locks| *locks = Locks { ajar, doorways, locked, title_base, ..Locks::default() });
}

pub fn is_locked(building: &str) -> bool {
    with(|locks| locks.locked.iter().any(|(locked, _)| locked == building))
}

/// Locks a building until it is broken into or unlocked, or the game stops. Whether it is one with a door that the mod knows.
pub fn lock(building: &str, kind: Kind) -> bool {
    with(|locks| locks.lock(building, kind))
}

/// Unlocks a building for as long as the game runs. Whether it was locked.
pub fn unlock(building: &str) -> bool {
    with(|locks| locks.unlock(building))
}

/// How a building is locked.
#[derive(Clone, Copy)]
pub enum Kind {
    /// The player can break the door open.
    Breakable,
    /// The player cannot: it takes a snap gun.
    Picked,
}

impl Kind {
    fn marks(self) -> u32 {
        LOCKED | BREAKABLE & !if matches!(self, Kind::Picked) { BREAK_OPEN } else { 0 }
    }
}

/// What to ask the game for a door: these marks on, or all of them off.
#[derive(Debug, PartialEq)]
enum Ask {
    Nothing,
    Lock(u32),
    Unlock,
}

impl Locks {
    fn lock(&mut self, building: &str, kind: Kind) -> bool {
        let known = self.doorways.iter().any(|doorway| doorway.building == building);
        let wanted = (building.to_owned(), kind.marks());
        if known && !self.locked.contains(&wanted) {
            self.locked.retain(|(locked, _)| locked != building);
            self.locked.push(wanted);
            // Its doors may have been opened before, or be locked in the other way.
            self.done.retain(|(_, of)| of != building);
        }
        known
    }

    fn unlock(&mut self, building: &str) -> bool {
        let before = self.locked.len();
        self.locked.retain(|(locked, _)| locked != building);
        before != self.locked.len()
    }

    /// The building that a door is an outer door of.
    fn building(&self, [x, y, z]: Place) -> Option<&str> {
        let apart = |doorway: &Doorway| (x - doorway.middle[0]).hypot(y - doorway.middle[1]);
        let near = self.doorways.iter().filter(|doorway| apart(doorway) < TO_HINGE && (z - doorway.middle[2]).abs() < STEP);
        near.min_by(|a, b| apart(a).total_cmp(&apart(b))).map(|doorway| doorway.building.as_str())
    }

    /// How far to open a door, when it is one between rooms that has just come into the world.
    fn open(&mut self, door: Door) -> Option<f32> {
        let near = |ajar: &&mut Ajar| (0..3).all(|axis| (ajar.hinge[axis] - door.hinge[axis]).abs() < if axis == 2 { STEP } else { AT_HINGE });
        let frame = self.frame;
        let ajar = self.ajar.iter_mut().find(near)?;
        let known = ajar.seen.replace(frame).is_some_and(|seen| frame - seen < AWAY);
        (!known).then_some(ajar.ratio)
    }

    /// What is to be done about a door, and the building when it turns out to be broken into.
    fn look(&mut self, door: Door) -> (Ask, Option<String>) {
        let known = self.done.iter().position(|(number, _)| *number == door.number);
        let Some(building) = self.building(door.hinge).map(str::to_owned) else { return (Ask::Nothing, None) };
        let wanted = self.locked.iter().find(|(locked, _)| *locked == building).map(|(_, marks)| *marks);
        let ours = known.is_some_and(|at| self.done[at].1 == building);
        match (wanted, door.flags & LOCKED != 0, known) {
            // The marks that stay tell a door that was opened from one that the game made anew, after loading a save.
            (Some(_), false, _) if ours && door.flags & BREAKABLE != 0 => {
                self.unlock(&building);
                (Ask::Nothing, Some(building))
            }
            (Some(marks), locked, _) if !locked || !ours => {
                self.done.retain(|(number, _)| *number != door.number);
                self.done.push((door.number, building));
                (Ask::Lock(marks), None)
            }
            (None, true, Some(at)) => {
                self.done.remove(at);
                (Ask::Unlock, None)
            }
            _ => (Ask::Nothing, None),
        }
    }
}

fn read<const N: usize>(address: usize) -> Option<[u8; N]> {
    let mut bytes = [0; N];
    image::read(address, &mut bytes).then_some(bytes)
}

fn long(bytes: &[u8], at: usize) -> usize {
    u64::from_le_bytes(bytes[at..at + 8].try_into().unwrap()) as usize
}

fn word(bytes: &[u8], at: usize) -> u32 {
    u32::from_le_bytes(bytes[at..at + 4].try_into().unwrap())
}

/// The doors of one group of the game's list that are in the world, and how many groups there are.
fn group(title_base: usize, at: u32) -> Option<(Vec<Door>, u32)> {
    let list: [u8; 16] = read(title_base + GROUPS)?;
    let (groups, first) = (word(&list, 0), long(&list, 8));
    if !groups.is_power_of_two() || groups > MOST_GROUPS || first == 0 {
        return None;
    }
    let group: [u8; GROUP] = read(first + (at % groups) as usize * GROUP)?;
    let pairs = (0..16).filter(|&at| group[at] < 0x80).map(|at| (long(&group, 16 + 16 * at) as u64, long(&group, 24 + 16 * at)));
    Some((pairs.filter_map(|(number, record)| door(title_base, number, record)).collect(), groups))
}

fn door(title_base: usize, number: u64, record: usize) -> Option<Door> {
    let record: [u8; 0x38] = read(record)?;
    let at = word(&record, RECORD_OBJECT) & OBJECT_NUMBER;
    if at == OBJECT_NUMBER {
        return None;
    }
    let objects: [u8; 16] = read(usize::from_le_bytes(read(title_base + OBJECTS)?))?;
    let (first, size, most) = (long(&objects, 0), word(&objects, 8), word(&objects, 12));
    if at >= most {
        return None;
    }
    let places = usize::from_le_bytes(read(first + at as usize * size as usize + OBJECT_PLACES)?);
    let place: [u8; 12] = read(places)?;
    Some(Door { number, flags: word(&record, RECORD_FLAGS), hinge: [0, 4, 8].map(|at| f32::from_bits(word(&place, at))) })
}

/// Every frame.
///
/// # Safety
/// On the script thread, with the player in the world.
pub unsafe fn keep() {
    let (asks, opened, broken) = with(|locks| {
        let (mut asks, mut opened, mut broken) = (Vec::new(), Vec::new(), Vec::new());
        locks.frame += 1;
        if locks.locked.is_empty() && locks.done.is_empty() && locks.ajar.is_empty() {
            return (asks, opened, broken);
        }
        for _ in 0..GROUPS_A_FRAME {
            let Some((doors, groups)) = group(locks.title_base, locks.group) else { break };
            locks.group = (locks.group + 1) % groups;
            for door in doors {
                opened.extend(locks.open(door).map(|ratio| [door.number, ratio.to_bits().into(), 0, 2]));
                let (ask, building) = locks.look(door);
                broken.extend(building);
                match ask {
                    Ask::Lock(marks) => asks.push([door.number, 1, (LOCKED | BREAKABLE).into(), marks.into(), 0]),
                    Ask::Unlock => asks.push([door.number, 1, (LOCKED | BREAKABLE).into(), 0, 0]),
                    Ask::Nothing => {}
                }
            }
        }
        (asks, opened, broken)
    });
    for one in opened {
        // SAFETY: the caller's; a door of the game's list that has an object, and what the native takes is with its name above.
        unsafe { Natives.call_void(SET_DOOR_OPEN_RATIO, &one) };
    }
    for ask in asks {
        // SAFETY: the caller's; a door of the game's list, and what the native takes is with its name above.
        unsafe { Natives.call_void(REQUEST_DOOR_FLAGS, &ask) };
    }
    for building in broken {
        log::info(&format!("{building}: the player broke in"));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn about_as_many_homes_are_locked_as_asked_and_nothing_else() {
        let mut buildings: Vec<String> = DOORS.lines().filter_map(doorway).map(|doorway| doorway.building).collect();
        assert_eq!(buildings.len(), DOORS.lines().count());
        buildings.dedup();
        let chosen = |of_hundred| buildings.iter().filter(|building| is_chosen(building, of_hundred)).collect::<Vec<_>>();
        let homes = chosen(100).len();
        assert!(chosen(0).is_empty() && homes > 160 && homes < buildings.len());
        assert!((70..=90).contains(&(chosen(80).len() * 100 / homes)));
        assert!(chosen(30).iter().all(|home| chosen(80).contains(home)));
        assert!(!is_chosen("int_church", 100) && !is_chosen(NEVER_LOCKED[0], 100));
        assert!(NEVER_LOCKED.iter().all(|home| buildings.iter().any(|building| building == home)));
    }

    #[test]
    fn a_door_is_locked_once_and_the_building_is_open_when_it_is_broken() {
        let doorway = |building: &str, x| Doorway { building: building.into(), middle: [x, 0.0, 5.0] };
        let mut locks = Locks { doorways: vec![doorway("a", 0.0), doorway("a", 9.0), doorway("b", 50.0)], ..Locks::default() };
        let door = |number, x, flags| Door { number, flags, hinge: [x, 0.5, 5.1] };
        assert_eq!(locks.look(door(1, 0.0, 0x107_0000)), (Ask::Nothing, None), "open");
        assert!(locks.lock("a", Kind::Breakable) && locks.lock("a", Kind::Breakable) && !locks.lock("c", Kind::Breakable));
        assert_eq!(locks.look(door(9, 20.0, 0)), (Ask::Nothing, None), "another door");
        assert_eq!(locks.look(door(1, 0.0, 0x107_0000)), (Ask::Lock(0x1FC3), None));
        assert_eq!(locks.look(door(2, 9.0, 0x107_0000)), (Ask::Lock(0x1FC3), None));
        assert_eq!(locks.look(door(1, 0.0, 0x107_1FC3)), (Ask::Nothing, None));
        assert_eq!(locks.look(door(1, 0.0, 0x107_0000)), (Ask::Lock(0x1FC3), None), "made anew by the game");
        assert_eq!(locks.look(door(1, 0.0, 0x107_1FC2)), (Ask::Nothing, Some("a".into())), "broken open");
        assert_eq!(locks.look(door(2, 9.0, 0x107_1FC3)), (Ask::Unlock, None), "its other door");
        assert!(locks.lock("b", Kind::Breakable));
        assert_eq!(locks.look(door(3, 50.0, 0x107_0000)), (Ask::Lock(0x1FC3), None));
        assert_eq!(locks.look(door(3, 50.0, 0x107_1FC3)), (Ask::Nothing, None));
        assert!(locks.lock("b", Kind::Picked) && locks.locked.len() == 1);
        assert_eq!(locks.look(door(3, 50.0, 0x107_1FC3)), (Ask::Lock(0x13C3), None), "the other way");
        assert_eq!(locks.look(door(3, 50.0, 0x107_13C3)), (Ask::Nothing, None));
        assert_eq!(locks.look(door(3, 50.0, 0x107_13C2)), (Ask::Nothing, Some("b".into())), "opened with a snap gun");
        assert_eq!(locks.look(door(2, 9.0, 0x107_0000)), (Ask::Nothing, None));
        assert!(locks.lock("a", Kind::Breakable));
        assert_eq!(locks.look(door(1, 0.0, 0x107_1FC2)), (Ask::Lock(0x1FC3), None), "locked again by a mod");
        assert!(locks.unlock("a") && !locks.unlock("a"));
        assert!(locks.lock("b", Kind::Breakable));
        assert_eq!(locks.look(door(1, 50.0, 0x107_1FC2)), (Ask::Lock(0x1FC3), None), "a number that was another door's");
        assert_eq!(locks.look(door(1, 0.0, 0x107_1FC3)), (Ask::Unlock, None), "and is again");
    }

    #[test]
    fn a_door_between_rooms_is_opened_once_each_time_that_it_comes() {
        let file = serde_json::json!({"ajar": [[1.0, 2.0, 3.0, 45], [4.0, 2.0, 3.0, -98], [1.0]]});
        let mut locks = Locks { ajar: open_ones(&file), ..Locks::default() };
        let door = |number, x| Door { number, flags: 0, hinge: [x, 2.05, 3.1] };
        assert_eq!((locks.open(door(1, 1.0)), locks.open(door(2, 4.0)), locks.open(door(3, 2.0))), (Some(0.5), Some(-1.0), None));
        locks.frame += AWAY - 1;
        assert_eq!(locks.open(door(1, 1.0)), None, "the player may have shut it");
        locks.frame += AWAY - 1;
        assert_eq!((locks.open(door(1, 1.0)), locks.open(door(2, 4.0))), (None, Some(-1.0)));
    }

    #[test]
    fn an_extension_can_give_its_doors() {
        let file = serde_json::json!({"doors": [[1.0, 2.0, 3.5], [1.0]]});
        assert_eq!(given("int_x", &file), [Doorway { building: "int_x".into(), middle: [1.0, 2.0, 3.5] }]);
        assert!(given("int_x", &serde_json::json!({})).is_empty());
    }
}
