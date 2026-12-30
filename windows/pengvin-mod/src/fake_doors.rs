//! Keeps the player from pushing at a door that is not there any more.
//!
//! A stock building's definition lists its fake doors: places where the player walks up, pushes, and finds it locked. The game makes
//! them when it creates the building. When the mod swaps the building for its copy with a doorway later on, they stay. The player then
//! goes to push the fake door instead of the real one that hangs in the same place, and stops there, even when the real one is open.
//! Whoever comes from more than 95 m away, which is everybody, finds the building created before the swap.
//!
//! So for a building with an interior, the game is given an empty list. The copy has no such places either. A building can be of several
//! parts, each a model of its own, and any of them can have the doors.

use std::path::Path;
use std::sync::OnceLock;

use serde_json::Value;

use crate::NOT_THIS_GAME;
use crate::hooks::{Hooks, Regs};

/// `(entity, list, other list)`: makes the places of the first list, or of the other when the first is null.
const MAKE_PLACES: usize = 0x1E_0490;
const START: [u8; 7] = [0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x20];

const ENTITY_DEFINITION: usize = 0x20;
/// Metres from the middle of the entity's square, and then which square: x and y, 16 bits each.
const ENTITY_PLACE: usize = 0x70;
const ENTITY_SQUARE: usize = 0x7C;
const SQUARE: f32 = 32.0;
const DEFINITION_NAME: usize = 0x60;
/// Metres. The same model can stand elsewhere, where it must keep its fake doors.
const NEAR: f32 = 1.0;

/// A list's number of places is at 0x38.
static EMPTY: [u64; 16] = [0; 16];

#[derive(Debug, PartialEq)]
struct Building {
    interior: String,
    model: u64,
    place: [f32; 3],
}

static BUILDINGS: OnceLock<Vec<Building>> = OnceLock::new();

/// All parts of the stock building in an interior's file, if it has one. Upstream's part of the mod tells what is wrong with a file.
fn buildings(interior: &Value) -> Vec<Building> {
    let Some(building) = interior.get("building") else { return Vec::new() };
    let also = building.get("also").and_then(Value::as_array).into_iter().flatten();
    std::iter::once(building).chain(also).filter_map(|one| part(interior, one)).collect()
}

fn part(interior: &Value, building: &Value) -> Option<Building> {
    let place = building.get("position")?.as_array()?.iter().map(|v| Some(v.as_f64()? as f32)).collect::<Option<Vec<_>>>()?;
    Some(Building {
        interior: interior.get("pack")?.as_str()?.to_owned(),
        model: u64::from_str_radix(building.get("model")?.as_str()?, 16).ok()?.swap_bytes(),
        place: place.try_into().ok()?,
    })
}

unsafe fn read<T: Copy>(address: usize) -> T {
    // SAFETY: the caller's.
    unsafe { (address as *const T).read_unaligned() }
}

/// Which of the buildings an entity is.
unsafe fn which(entity: usize, buildings: &[Building]) -> Option<&Building> {
    // SAFETY: a whole entity of the game's, which has its definition and its place.
    unsafe {
        let definition: usize = read(entity + ENTITY_DEFINITION);
        if definition == 0 {
            return None;
        }
        let model: u64 = read(definition + DEFINITION_NAME);
        let [x, y, z]: [f32; 3] = read(entity + ENTITY_PLACE);
        let [column, row]: [i16; 2] = read(entity + ENTITY_SQUARE);
        let place = [x + SQUARE * f32::from(column), y + SQUARE * f32::from(row), z];
        buildings.iter().find(|one| one.model == model && one.place.iter().zip(place).all(|(a, b)| (a - b).abs() < NEAR))
    }
}

unsafe extern "C" fn before_places(_user: usize, regs: *mut Regs) {
    // SAFETY: the function's arguments; it only reads the lists.
    unsafe {
        let Some(one) = BUILDINGS.get().and_then(|buildings| which((*regs).rcx as usize, buildings)) else { return };
        (*regs).rdx = EMPTY.as_ptr() as u64;
        (*regs).r8 = EMPTY.as_ptr() as u64;
        crate::log::info(&format!("{}: the building is made without its fake doors", one.interior));
    }
}

/// Reads which buildings have an interior, and stages the hook.
pub fn stage(title_base: usize, mod_dir: &str) -> Result<(), String> {
    let files = std::fs::read_dir(Path::new(mod_dir).join("interiors")).into_iter().flatten().flatten().map(|entry| entry.path());
    let files = files.filter(|path| path.extension().is_some_and(|kind| kind == "json"));
    let found = files.filter_map(|path| Some(buildings(&serde_json::from_slice(&std::fs::read(path).ok()?).ok()?)));
    let _ = BUILDINGS.set(found.flatten().collect());
    // SAFETY: whole instructions of build 1.0.2.1, compared before anything is written.
    if !unsafe { Hooks.stage_before(title_base + MAKE_PLACES, &START, before_places, 0, false) } {
        return Err(NOT_THIS_GAME.into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    const HOTEL: &str = r#"{"pack": "int_hotel", "building": {"position": [22.731, 1200.632, 22.583], "model": "b428d3f662e2773d"}}"#;

    fn hotel() -> Vec<Building> {
        buildings(&serde_json::from_str(HOTEL).unwrap())
    }

    /// Runs with an entity of a model, at a place in a square.
    fn with_entity(model: u64, place: [f32; 3], square: [i16; 2], run: impl FnOnce(usize)) {
        let mut definition = [0u8; 0x80];
        definition[DEFINITION_NAME..DEFINITION_NAME + 8].copy_from_slice(&model.to_le_bytes());
        let mut entity = [0u8; 0x80];
        entity[ENTITY_DEFINITION..ENTITY_DEFINITION + 8].copy_from_slice(&(definition.as_ptr() as usize).to_le_bytes());
        for (axis, value) in place.iter().enumerate() {
            entity[ENTITY_PLACE + 4 * axis..][..4].copy_from_slice(&value.to_le_bytes());
        }
        for (axis, value) in square.iter().enumerate() {
            entity[ENTITY_SQUARE + 2 * axis..][..2].copy_from_slice(&value.to_le_bytes());
        }
        run(entity.as_ptr() as usize);
    }

    /// The numbers are those of the hotel in the running game.
    #[test]
    fn a_building_with_an_interior_is_known() {
        let buildings = hotel();
        with_entity(0x3d77_e262_f6d3_28b4, [22.731, 16.632, 22.583], [0, 37], |entity| {
            assert_eq!(unsafe { which(entity, &buildings) }.map(|one| one.interior.as_str()), Some("int_hotel"));
        });
    }

    #[test]
    fn others_keep_their_fake_doors() {
        let buildings = hotel();
        let unknown = |entity| assert_eq!(unsafe { which(entity, &buildings) }, None);
        with_entity(0x3d77_e262_f6d3_28b4, [-31.641, -3.332, 1.926], [1, 36], unknown);
        with_entity(1, [22.731, 16.632, 22.583], [0, 37], unknown);
    }

    #[test]
    fn an_interior_of_its_own_has_no_building() {
        assert_eq!(buildings(&serde_json::json!({"pack": "int_asylum", "building": null})), []);
        assert_eq!(buildings(&serde_json::json!({"pack": "int_asylum"})), []);
    }

    #[test]
    fn every_part_of_a_building_loses_its_fake_doors() {
        let part = |model: &str| serde_json::json!({"position": [1.0, 2.0, 3.0], "model": model});
        let mut whole = part("9ce1ee182894d33d");
        whole["also"] = serde_json::json!([part("9f9e1f5ff5e606e9"), part("b428d3f662e2773d")]);
        let found = buildings(&serde_json::json!({"pack": "int_shop", "building": whole}));
        let doors = u64::from_str_radix("9f9e1f5ff5e606e9", 16).unwrap().swap_bytes();
        assert_eq!(found.len(), 3);
        with_entity(doors, [1.0, 2.0, 3.0], [0, 0], |entity| {
            assert_eq!(unsafe { which(entity, &found) }.map(|one| one.interior.as_str()), Some("int_shop"));
        });
    }
}
