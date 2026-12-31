//! Keeps the game's weeds out of rooms that are low over the ground.
//!
//! The game grows grass and weeds on the bare ground wherever somebody is near, also under a house, and what is higher than its floor stood in our rooms.
//! A layout asks for a place without them as it asks for a prop that is to go: by a name that no model has, one for each size.
//! They are never given back: the game stops for good when a second one is taken away, and nobody misses what grows under a floor.

use std::sync::Mutex;

use crate::log;

const CREATE_MODEL_HIDE: u64 = 0x6555_4E82_2EC9_F6F5;
const ADD_VEG_MODIFIER_SPHERE: u64 = 0xA88B_A18B_05AF_086D;
/// Nothing grows there; and that goes for all that the game can grow.
const NOTHING_GROWS: u64 = 1;
const ALL_KINDS: u64 = 511;
/// The names `vi_interiors_no_plants_15` to `_70`, and how many metres round the place.
const SIZES: [(u64, f32); 7] =
    [(0xC47F_F34F_454F_62ED, 1.5), (0xEFF6_3038_A7EA_BDB1, 2.0), (0xA5F7_1CB8_B0A1_5195, 2.5), (0x4B47_B8A1_CF69_A472, 3.0), (0xAC20_3B0B_D7C6_C3C4, 3.5),
     (0xA191_419F_D266_0092, 5.0), (0x7799_E5A3_FFCF_6749, 7.0)];
/// The game has room for some 340 such places, and needs some itself.
const MOST: usize = 300;

/// The places that were made, as the game was asked for them.
static MADE: Mutex<Vec<[u64; 3]>> = Mutex::new(Vec::new());

/// Whether this call is for a place without plants; `call` asks the game for it then, once.
pub fn takes(native: u64, values: &[u64], call: impl FnOnce(u64, &[u64])) -> bool {
    let &[xy, z, _, name, _] = values else { return false };
    let Some(&(_, radius)) = SIZES.iter().find(|(size, _)| native == CREATE_MODEL_HIDE && *size == name) else { return false };
    let place = [xy, z, u64::from(radius.to_bits())];
    let mut made = MADE.lock().unwrap_or_else(|broken| broken.into_inner());
    if made.contains(&place) {
        return true;
    }
    if made.len() == MOST {
        log::info("there are as many places without plants as the game has room for");
    }
    made.push(place);
    if made.len() <= MOST {
        call(ADD_VEG_MODIFIER_SPHERE, &[place[0], place[1], place[2], NOTHING_GROWS, ALL_KINDS, 0]);
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_place_without_plants_is_asked_for_once() {
        let mut calls = Vec::new();
        let mut ask = |native, values: &[u64]| takes(native, values, |native, values| calls.push((native, values.to_vec())));
        assert!(!ask(CREATE_MODEL_HIDE, &[1, 2, 3, 4, 1]));
        assert!(!ask(ADD_VEG_MODIFIER_SPHERE, &[1, 2, 3, SIZES[1].0, 1]));
        assert!(ask(CREATE_MODEL_HIDE, &[1, 2, 3, SIZES[1].0, 1]));
        assert!(ask(CREATE_MODEL_HIDE, &[1, 2, 3, SIZES[1].0, 1]));
        assert_eq!(calls, [(ADD_VEG_MODIFIER_SPHERE, vec![1, 2, u64::from(2.0f32.to_bits()), 1, 511, 0])]);
    }
}
