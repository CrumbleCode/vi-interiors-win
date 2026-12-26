//! Homes that are locked until the player breaks in. `locked_homes` in `settings.ini` says how many of every hundred; 0 leaves them all open.
//!
//! A locked home is the stock building with its own shut door: the mod changes nothing of it and nobody is made in it. The door that the pack
//! hangs in the same place is changed for a speck, or it would swing open behind the stock one when the player pushes. When the player holds the
//! button at a door, the home is taken from the list, and from then on it is like any other for as long as the game runs.
//! Only ordinary homes can be locked, as `home_doors.txt` has them: a shop, a hotel or a church is open.

use std::sync::Mutex;

use crate::hooks::Natives;
use crate::{log, vicehook};

const GET_ENTITY_COORDS: u64 = 0x6C66_0BB2_5792_A0F9;
const IS_CONTROL_PRESSED: u64 = 0x6A8D_A5B5_0C5D_E432;
const HAS_MODEL_LOADED: u64 = 0x622A_2E49_ED7C_4747;
const REQUEST_MODEL: u64 = 0x9DB9_03CF_05D7_01C5;
const CREATE_MODEL_SWAP: u64 = 0xDF49_0A53_EF4D_DE7C;
const REMOVE_MODEL_SWAP: u64 = 0x5EB3_47E8_7DB1_E3D9;
/// `light_spo`: the game's own model for a lamp without a shape.
const SPECK: u64 = 0xFE29_8E86_D514_74D6;
/// `INPUT_CONTEXT`: E, or the button of a controller that does the same.
const BUTTON: u32 = hash("INPUT_CONTEXT");
/// Of every door of every home that is given out: the home's name, a place in the opening on the floor, which way is out, and the model and the
/// place of the pack's own door.
const DOORS: &str = include_str!("home_doors.txt");
/// Metres from the door, over the ground and up or down. A player's own place is a metre above their feet.
const REACH: f32 = 1.7;
const STEP: f32 = 1.3;
const WAIST: f32 = 1.0;
/// Metres from the player from where a door is changed: before it can be seen.
const IN_SIGHT: f32 = 250.0;
const NEAR_ENOUGH: f32 = 0.3;
const FRAMES_BETWEEN_LOOKS: u32 = 15;
const WORDS: &std::ffi::CStr = c"Hold to break in";
/// Seconds to hold the button.
const TO_BREAK: f64 = 2.0;

#[derive(Debug, PartialEq)]
struct Door {
    home: &'static str,
    place: [f32; 3],
    out: [f32; 2],
    model: u64,
    hinge: [f32; 3],
    /// Whether it is a speck now.
    away: bool,
}

struct Locks {
    /// The doors of the homes that are locked now.
    doors: Vec<Door>,
    /// The home whose door the player is at, and for how long they hold the button.
    at: Option<&'static str>,
    held: f64,
    /// Doors of homes that were unlocked, to be put back.
    back: Vec<Door>,
    prompt: Option<i32>,
    frames: u32,
}

static LOCKS: Mutex<Locks> = Mutex::new(Locks { doors: Vec::new(), at: None, held: 0.0, back: Vec::new(), prompt: None, frames: 0 });

/// The game's 32-bit hash of a name.
const fn hash(name: &str) -> u32 {
    let (name, mut hash, mut at) = (name.as_bytes(), 0u32, 0);
    while at < name.len() {
        hash = hash.wrapping_add(name[at].to_ascii_lowercase() as u32);
        hash = hash.wrapping_add(hash << 10);
        hash ^= hash >> 6;
        at += 1;
    }
    hash = hash.wrapping_add(hash << 3);
    hash ^= hash >> 11;
    hash.wrapping_add(hash << 15)
}

/// Whether a home is one of so many of every hundred. The same homes for everybody, and those of a lower number are among those of a higher.
fn is_chosen(home: &str, of_hundred: u32) -> bool {
    hash(home) % 100 < of_hundred
}

fn number<'a>(words: &mut impl Iterator<Item = &'a str>) -> Option<f32> {
    words.next()?.parse().ok()
}

fn three<'a>(words: &mut impl Iterator<Item = &'a str>) -> Option<[f32; 3]> {
    Some([number(words)?, number(words)?, number(words)?])
}

fn door(line: &'static str) -> Option<Door> {
    let mut words = line.split_ascii_whitespace();
    let home = words.next()?;
    let place = three(&mut words)?;
    let out = [number(&mut words)?, number(&mut words)?];
    let model = u64::from_str_radix(words.next()?, 16).ok()?;
    Some(Door { home, place, out, model, hinge: three(&mut words)?, away: false })
}

fn doors(of_hundred: u32) -> Vec<Door> {
    DOORS.lines().filter_map(door).filter(|door| is_chosen(door.home, of_hundred)).collect()
}

/// Locks the homes, before the game is in the world.
pub fn prepare(of_hundred: u32, is_there: impl Fn(&str) -> bool) {
    let mut locks = LOCKS.lock().unwrap_or_else(|broken| broken.into_inner());
    locks.doors = doors(of_hundred);
    locks.doors.retain(|door| is_there(door.home));
    let mut homes: Vec<&str> = locks.doors.iter().map(|door| door.home).collect();
    homes.dedup();
    log::info(&format!("{} homes are locked ({of_hundred} of every hundred; locked_homes in settings.ini)", homes.len()));
}

pub fn is_locked(name: &str) -> bool {
    LOCKS.lock().unwrap_or_else(|broken| broken.into_inner()).doors.iter().any(|door| door.home == name)
}

/// Opens a home for as long as the game runs. Whether it was locked.
pub fn unlock(name: &str) -> bool {
    LOCKS.lock().unwrap_or_else(|broken| broken.into_inner()).open(name)
}

/// Whether somebody stands before the door, outside.
fn is_before(door: &Door, [x, y, z]: [f32; 3]) -> bool {
    let (east, north) = (x - door.place[0], y - door.place[1]);
    east.hypot(north) < REACH && (z - WAIST - door.place[2]).abs() < STEP && east * door.out[0] + north * door.out[1] > 0.0
}

fn swap(door: &Door) -> [u64; 6] {
    let [x, y, z] = door.hinge.map(|value| u64::from(value.to_bits()));
    [x | y << 32, z, u64::from(NEAR_ENOUGH.to_bits()), door.model, SPECK, 1]
}

/// What there is to tell or do: nothing, the hint, or the home that is open now.
#[derive(Debug, PartialEq)]
enum News {
    None,
    Hint,
    Broken(&'static str),
}

impl Locks {
    fn open(&mut self, home: &str) -> bool {
        let (open, shut): (Vec<Door>, Vec<Door>) = std::mem::take(&mut self.doors).into_iter().partition(|door| door.home == home);
        self.doors = shut;
        let was_locked = !open.is_empty();
        self.back.extend(open.into_iter().filter(|door| door.away));
        was_locked
    }

    /// The changes to make now: a door for a speck, or back.
    fn doors_to_change(&mut self, you: [f32; 3]) -> Vec<(u64, [u64; 6])> {
        let mut changes: Vec<_> = self.back.drain(..).map(|door| (REMOVE_MODEL_SWAP, swap(&door))).collect();
        for door in self.doors.iter_mut().filter(|door| !door.away && (door.place[0] - you[0]).hypot(door.place[1] - you[1]) < IN_SIGHT) {
            door.away = true;
            changes.push((CREATE_MODEL_SWAP, swap(door)));
        }
        changes
    }

    fn look(&mut self, you: [f32; 3], pressed: bool, seconds: f64) -> News {
        let at = self.doors.iter().find(|door| is_before(door, you)).map(|door| door.home);
        let came = at.is_some() && at != self.at;
        if came || at.is_none() || !pressed {
            self.held = 0.0;
        } else {
            self.held += seconds;
        }
        self.at = at;
        match at {
            Some(home) if self.held >= TO_BREAK => {
                self.open(home);
                (self.at, self.held) = (None, 0.0);
                News::Broken(home)
            }
            Some(_) if came => News::Hint,
            _ => News::None,
        }
    }
}

/// Every frame.
///
/// # Safety
/// On the script thread, with the player in the world.
pub unsafe fn keep(player: [u64; 2], seconds: f64) {
    let mut locks = LOCKS.lock().unwrap_or_else(|broken| broken.into_inner());
    if locks.doors.is_empty() && locks.back.is_empty() && locks.prompt.is_none() {
        return;
    }
    // SAFETY: the caller's; an entity's 16-byte handle and a flag, and a kind of controls with one of them.
    let (place, pressed) = unsafe {
        let Some([xy, z]) = Natives.call::<2>(GET_ENTITY_COORDS, &[player[0], player[1], 1]) else { return };
        (
            [xy as u32, (xy >> 32) as u32, z as u32].map(f32::from_bits),
            Natives.call::<1>(IS_CONTROL_PRESSED, &[0, u64::from(BUTTON)]).is_some_and(|[pressed]| pressed as u8 != 0),
        )
    };
    let news = locks.look(place, pressed, seconds);
    locks.frames += 1;
    // SAFETY: the caller's; what the natives take is with their names above. The speck is loaded before a door is changed for it.
    unsafe {
        if locks.frames % FRAMES_BETWEEN_LOOKS == 0 || news != News::None {
            if Natives.call::<1>(HAS_MODEL_LOADED, &[SPECK]).is_some_and(|[loaded]| loaded as u8 != 0) {
                locks.doors_to_change(place).iter().for_each(|(native, values)| {
                    Natives.call_void(*native, values);
                });
            } else {
                Natives.call_void(REQUEST_MODEL, &[SPECK, 0]);
            }
        }
        if locks.at.is_some() && locks.prompt.is_none() && news == News::Hint {
            locks.prompt = vicehook::prompt(WORDS, BUTTON);
            if locks.prompt.is_none() {
                vicehook::notify("Locked. Hold E to break in");
            }
        } else if locks.at.is_none()
            && let Some(prompt) = locks.prompt.take()
        {
            vicehook::prompt_off(prompt);
        }
    }
    drop(locks);
    match news {
        News::Broken(home) => log::info(&format!("{home}: the player broke in")),
        News::Hint | News::None => {}
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_home_has_its_doors_and_about_as_many_are_locked_as_asked() {
        let lines = DOORS.lines().count();
        assert!(lines > 200 && doors(100).len() == lines);
        assert!(doors(0).is_empty());
        let count = |of_hundred| {
            let mut homes: Vec<&str> = doors(of_hundred).iter().map(|door| door.home).collect();
            homes.dedup();
            homes.len() * 100 / 169
        };
        assert!((70..=90).contains(&count(80)), "{}", count(80));
        assert!(doors(30).iter().all(|door| is_chosen(door.home, 80)));
        assert!(doors(100).iter().all(|door| door.home.starts_with("int_home_") && (door.out[0].hypot(door.out[1]) - 1.0).abs() < 0.01));
    }

    #[test]
    fn holding_the_button_at_the_door_breaks_it() {
        let door = |home, x| Door { home, place: [x, 0.0, 5.0], out: [0.0, -1.0], model: 7, hinge: [x, 0.5, 5.0], away: false };
        let mut locks = Locks { doors: vec![door("a", 0.0), door("a", 9.0), door("b", 50.0)], at: None, held: 0.0, back: Vec::new(), prompt: None, frames: 0 };
        assert_eq!(locks.doors_to_change([0.0; 3]).len(), 3);
        assert!(locks.doors_to_change([0.0; 3]).is_empty(), "once");
        locks.doors[2].away = false;
        assert_eq!(locks.look([0.0, 1.0, 6.0], true, 5.0), News::None, "behind it");
        assert_eq!(locks.look([0.0, -1.0, 9.0], true, 5.0), News::None, "a floor higher");
        assert_eq!(locks.look([0.0, -1.0, 6.0], true, 5.0), News::Hint, "the button that was down already does not count");
        assert_eq!(locks.look([0.0, -1.0, 6.0], true, 1.5), News::None);
        assert_eq!(locks.look([0.0, -1.0, 6.0], false, 0.1), News::None);
        assert_eq!(locks.look([0.0, -1.0, 6.0], true, 1.5), News::None, "it was let go");
        assert_eq!(locks.look([0.0, -1.0, 6.0], true, 0.6), News::Broken("a"));
        assert_eq!(locks.doors, [door("b", 50.0)], "all doors of the home");
        assert_eq!(locks.look([0.0, -1.0, 6.0], true, 9.0), News::None);
        assert_eq!(locks.doors_to_change([900.0; 3]).iter().map(|change| change.0).collect::<Vec<_>>(), [REMOVE_MODEL_SWAP; 2], "its doors are back");
    }
}
