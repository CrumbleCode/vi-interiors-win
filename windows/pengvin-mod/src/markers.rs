//! A door on the map at every interior, so that one can find them. `map_markers = 0` in `settings.ini` takes them away, and `map_markers_within = 250` leaves
//! only those of the interiors that are that near.

use std::path::Path;
use std::sync::Mutex;
use std::sync::atomic::{AtomicBool, Ordering};

use crate::hooks::Natives;
use crate::log;

const BLIP_ADD_FOR_COORDS: u64 = 0x0969_2FFD_AAB2_62AC;
const SET_BLIP_SPRITE: u64 = 0xF812_ADA3_8B08_B2CD;
const DOES_BLIP_EXIST: u64 = 0xBF7F_4C4E_327D_05E8;
const GET_ENTITY_COORDS: u64 = 0x6C66_0BB2_5792_A0F9;
const REMOVE_BLIP: u64 = 0xB855_5AB5_0D3C_3625;
const STYLE: u32 = hash(b"blip_style_safehouse");
const DOOR: u32 = hash(b"blip_door");

/// The game's 32-bit hash of a name in small letters.
const fn hash(name: &[u8]) -> u32 {
    let (mut hash, mut at) = (0u32, 0);
    while at < name.len() {
        hash = hash.wrapping_add(name[at] as u32);
        hash = hash.wrapping_add(hash << 10);
        hash ^= hash >> 6;
        at += 1;
    }
    hash = hash.wrapping_add(hash << 3);
    hash ^= hash >> 11;
    hash.wrapping_add(hash << 15)
}

struct Marker {
    place: [f32; 3],
    /// The game's number for it, once it is on the map.
    blip: Option<u64>,
}

static MARKERS: Mutex<Vec<Marker>> = Mutex::new(Vec::new());
/// How near an interior must be; more than that, and its marker goes when one is this much further, so that none comes and goes at the edge.
static WITHIN: Mutex<Option<f32>> = Mutex::new(None);
const FURTHER: f32 = 1.15;
/// Whether another mod asked for none, until the game stops.
static HIDDEN: AtomicBool = AtomicBool::new(false);

/// Takes all markers off the map and keeps them off, or lets them come back. With `map_markers = 0` there are none to come back.
pub fn hide(hidden: bool) {
    HIDDEN.store(hidden, Ordering::Relaxed);
}

/// Whether a place has to be marked for who is somewhere, given whether it is now.
fn wanted(place: [f32; 3], player: Option<[f32; 3]>, within: Option<f32>, now: bool) -> bool {
    let (Some(within), Some(player)) = (within, player) else { return within.is_none() || now };
    (place[0] - player[0]).hypot(place[1] - player[1]) < if now { within * FURTHER } else { within }
}

/// A place inside each interior in the mod's folder. Upstream's part of the mod tells what is wrong with a file.
fn places(mod_dir: &Path) -> Vec<[f32; 3]> {
    let files = std::fs::read_dir(mod_dir.join("interiors")).into_iter().flatten().flatten().map(|entry| entry.path());
    let place = |path: std::path::PathBuf| {
        let file: serde_json::Value = serde_json::from_slice(&std::fs::read(path).ok()?).ok()?;
        let inside = file.get("inside")?.as_array()?;
        let number = |at: usize| inside.get(at)?.as_f64().map(|value| value as f32);
        Some([number(0)?, number(1)?, number(2)?])
    };
    files.filter(|path| path.extension().is_some_and(|kind| kind == "json")).filter_map(place).collect()
}

/// Reads where the interiors are. within: how near they must be to be marked, in metres.
pub fn prepare(mod_dir: &Path, within: Option<f32>) {
    *WITHIN.lock().unwrap_or_else(|broken| broken.into_inner()) = within;
    let found = places(mod_dir).into_iter().map(|place| Marker { place, blip: None });
    *MARKERS.lock().unwrap_or_else(|broken| broken.into_inner()) = found.collect();
}

/// Where somebody is.
///
/// # Safety
/// On the script thread, with the handle of somebody who is there.
pub unsafe fn place_of(player: [u64; 2]) -> Option<[f32; 3]> {
    // SAFETY: the caller's; an entity's 16-byte handle, and a flag.
    let [xy, z] = unsafe { Natives.call::<2>(GET_ENTITY_COORDS, &[player[0], player[1], 1]) }?;
    Some([xy as u32, (xy >> 32) as u32, z as u32].map(f32::from_bits))
}

/// Whether [`keep`] needs to know where the player is.
pub fn by_distance() -> bool {
    WITHIN.lock().unwrap_or_else(|broken| broken.into_inner()).is_some()
}

/// Puts the markers on the map that are not there: the first time, and after a save was loaded; and takes those away that are too far from the player.
///
/// # Safety
/// On the script thread, with the player in the world.
pub unsafe fn keep(player: Option<[f32; 3]>) {
    let within = *WITHIN.lock().unwrap_or_else(|broken| broken.into_inner());
    let mut markers = MARKERS.lock().unwrap_or_else(|broken| broken.into_inner());
    let hidden = HIDDEN.load(Ordering::Relaxed);
    let mut made = 0;
    for marker in markers.iter_mut() {
        // SAFETY: the caller's; the values are what these natives take: a style and a 16-byte place, and a marker's number.
        unsafe {
            let there = marker.blip.is_some_and(|blip| Natives.call::<1>(DOES_BLIP_EXIST, &[blip]).is_some_and(|[there]| there as u8 != 0));
            if hidden || !wanted(marker.place, player, within, there) {
                if let (true, Some(mut blip)) = (there, marker.blip.take()) {
                    Natives.call_void(REMOVE_BLIP, &[std::ptr::from_mut(&mut blip) as u64]);
                }
                continue;
            }
            if there {
                continue;
            }
            let [x, y, z] = marker.place.map(|value| u64::from(value.to_bits()));
            let blip = Natives.call::<1>(BLIP_ADD_FOR_COORDS, &[u64::from(STYLE), x | y << 32, z]).map(|[blip]| blip & 0xFFFF_FFFF);
            marker.blip = blip;
            if let Some(blip) = blip {
                Natives.call_void(SET_BLIP_SPRITE, &[blip, u64::from(DOOR), 0]);
                made += 1;
            }
        }
    }
    if made > 0 && within.is_none() {
        log::info(&format!("{made} interiors marked on the map"));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_what_is_near_is_marked_when_that_is_asked() {
        let (near, far, me) = ([100.0, 0.0, 5.0], [260.0, 0.0, 5.0], Some([0.0, 0.0, 90.0]));
        assert!(wanted(far, me, None, false) && wanted(far, None, None, false), "all of them, when nothing is asked");
        assert!(wanted(near, me, Some(250.0), false) && !wanted(far, me, Some(250.0), false));
        assert!(wanted(far, me, Some(250.0), true), "it stays a little longer than it takes to come");
        assert!(!wanted([300.0, 0.0, 5.0], me, Some(250.0), true));
        assert!(wanted(near, None, Some(250.0), true) && !wanted(near, None, Some(250.0), false), "as it is, while nobody knows where one is");
    }

    #[test]
    fn the_hash_is_the_games() {
        assert_eq!(STYLE, 0xFA79_D23F, "as VISE has it");
    }

    #[test]
    fn the_place_is_inside() {
        let folder = std::env::temp_dir().join(format!("vi-interiors-{}-markers", std::process::id()));
        std::fs::create_dir_all(folder.join("interiors")).unwrap();
        std::fs::write(folder.join("interiors/int_a.json"), r#"{"pack": "int_a", "inside": [1.5, -2, 3]}"#).unwrap();
        std::fs::write(folder.join("interiors/broken.json"), "{").unwrap();
        assert_eq!(places(&folder), [[1.5, -2.0, 3.0]]);
        std::fs::remove_dir_all(folder).unwrap();
    }
}
