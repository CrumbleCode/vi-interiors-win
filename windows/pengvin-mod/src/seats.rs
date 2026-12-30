//! Keeps the chairs in our interiors where they are.
//!
//! In the game a chair is a loose thing: whoever walks into it pushes it away. The people of our interiors are told where to sit, and do so also when
//! their chair is not there any more.

use std::collections::HashSet;
use std::sync::Mutex;

use crate::diary;
use crate::hooks::Natives;
use crate::locked::hash;

const CREATE_ITEMSET: u64 = 0xCCDF_F9A5_5E50_E9F7;
const DESTROY_ITEMSET: u64 = 0xEFAB_646D_8ED4_3960;
const GET_ITEMSET_SIZE: u64 = 0x539F_E756_AA0D_1C8A;
const GET_INDEXED_ITEM_IN_ITEMSET: u64 = 0xF054_89ED_D8A5_D1D3;
/// A place, how far from there, the set they go in, and what kind.
const GET_ENTITIES_NEAR_POINT: u64 = 0xF9AC_E1E1_A64A_83B4;
const OBJECTS: u64 = 3;
const GET_OBJECT_FROM_INDEXED_ITEM: u64 = 0xAFE3_1A23_E7FE_CC6D;
const GET_ENTITY_COORDS: u64 = 0x6C66_0BB2_5792_A0F9;
const GET_ENTITY_MODEL: u64 = 0x6DEF_2C9A_2589_560C;
const GET_INTERIOR_FROM_ENTITY: u64 = 0xA89B_909E_4BE8_9767;
const GET_INTERIOR_AT_COORDS: u64 = 0xA3B9_6F8F_322C_9361;
/// An entity, and whether it is to stay where it is.
const FREEZE_ENTITY_POSITION: u64 = 0x294E_68AB_8261_0485;

const SECONDS_BETWEEN_LOOKS: f64 = 0.5;
/// How far from the player, in metres: chairs, and the place inside an interior that they can be in.
const NEAR: f32 = 35.0;
const NEAR_ROOMS: f32 = 90.0;
const MOST_OBJECTS: u32 = 1500;
/// Of those held; the game gives a thing another number each time that it makes it.
const MOST_KNOWN: usize = 4000;

/// The seats in our interiors.
const SEATS: &[&str] = &[
    "prop_am_bench_pew_01a", "prop_am_bench_wait_03a", "prop_am_bench_wait_03b", "prop_am_chair_arm_01a", "prop_am_chair_arm_04b",
    "prop_am_chair_arm_05a", "prop_am_chair_arm_06a", "prop_am_chair_arm_08a", "prop_am_chair_arm_10a", "prop_am_chair_arm_12a",
    "prop_am_chair_arm_14a", "prop_am_chair_arm_14a_worn", "prop_am_chair_arm_18a", "prop_am_chair_arm_19a", "prop_am_chair_arm_20a",
    "prop_am_chair_camping_01a", "prop_am_chair_camping_02a", "prop_am_chair_fold_01a", "prop_am_chair_metal_01a", "prop_am_chair_metal_01b",
    "prop_am_chair_metal_02a", "prop_am_chair_metal_03a", "prop_am_chair_metal_06a", "prop_am_chair_metal_07a", "prop_am_chair_metal_08a",
    "prop_am_chair_metal_09a", "prop_am_chair_metal_09b", "prop_am_chair_metal_12a", "prop_am_chair_metal_18a", "prop_am_chair_metalpatio_02a",
    "prop_am_chair_modern_06a", "prop_am_chair_modern_12a", "prop_am_chair_modern_14a", "prop_am_chair_modern_14b", "prop_am_chair_modern_23a",
    "prop_am_chair_modern_24a", "prop_am_chair_modern_26a", "prop_am_chair_modern_38a", "prop_am_chair_modern_40a", "prop_am_chair_office_01a",
    "prop_am_chair_office_01b", "prop_am_chair_office_02a", "prop_am_chair_office_03a", "prop_am_chair_office_04a", "prop_am_chair_office_05a",
    "prop_am_chair_office_06a", "prop_am_chair_office_08a", "prop_am_chair_office_09a", "prop_am_chair_plastic_01a", "prop_am_chair_plastic_02a",
    "prop_am_chair_plastic_03a", "prop_am_chair_plastic_04a", "prop_am_chair_plastic_04b", "prop_am_chair_plastic_05a", "prop_am_chair_plastic_06a",
    "prop_am_chair_plastic_07a", "prop_am_chair_plastic_08a", "prop_am_chair_rocking_01a", "prop_am_chair_stool_01a", "prop_am_chair_stool_02b",
    "prop_am_chair_stool_03a", "prop_am_chair_stool_04a", "prop_am_chair_stool_05a", "prop_am_chair_stool_06a", "prop_am_chair_stool_11a",
    "prop_am_chair_stool_13a", "prop_am_chair_stool_14a", "prop_am_chair_stool_16a", "prop_am_chair_stool_40a", "prop_am_chair_waiting_01a",
    "prop_am_chair_waiting_02a", "prop_am_chair_wicker_01a", "prop_am_chair_wicker_01b", "prop_am_chair_wicker_04a", "prop_am_chair_wicker_05a",
    "prop_am_chair_wicker_05b", "prop_am_chair_wood_01a", "prop_am_chair_wood_02a", "prop_am_chair_wood_03a", "prop_am_chair_wood_04a",
    "prop_am_chair_wood_06a", "prop_am_chair_wood_07a", "prop_am_chair_wood_07b", "prop_am_chair_wood_09b", "prop_am_chair_wood_13a",
    "prop_am_chair_wood_18a", "prop_am_chair_wood_21a", "prop_am_piano_bench_01a", "prop_am_rub_chair_plastic_01a", "prop_am_rub_sofa_02a",
    "prop_am_rub_sofa_03a", "prop_am_sofa_01a_1s", "prop_am_sofa_01a_2s", "prop_am_sofa_01a_3s", "prop_am_sofa_02a_2s", "prop_am_sofa_02a_3s",
    "prop_am_sofa_03a_1s", "prop_am_sofa_03a_2s", "prop_am_sofa_03a_3s", "prop_am_sofa_08a_2s", "prop_am_sofa_08a_3s", "prop_am_sofa_10a_1s",
    "prop_am_sofa_10a_2s", "prop_am_sofa_11a_1s", "prop_am_sofa_11a_3s", "prop_am_sofa_13a_2s", "prop_am_sofa_18a_2s", "prop_am_sofa_20a_1s",
    "prop_am_sofa_20a_3s", "prop_am_sofa_22a_2s", "prop_am_sofa_23b_2s", "prop_am_sofa_24a_2s", "prop_am_sofa_28a_3s", "prop_am_sofa_31a_2s",
    "prop_am_sofa_32a_2s", "prop_am_sofa_33a_1s", "prop_am_sofa_33a_3s", "prop_am_sofa_34a_1s", "prop_am_sofa_34a_3s", "prop_am_sofa_35a_1s",
    "prop_am_sofa_35a_2s", "prop_am_sofa_36a_1s", "prop_am_sofa_36a_2s", "prop_am_sofa_37a_3s", "prop_am_sofa_38d", "prop_am_sofa_40a_2s",
    "prop_am_sofa_bamboo_01a_3s", "prop_am_stool_shoe_01a", "prop_am_weight_bench_01a", "prop_am_weight_bench_01b",
];

struct Held {
    seconds: f64,
    seats: Option<HashSet<u32>>,
    /// The objects that were looked at.
    known: HashSet<[u64; 2]>,
}

static HELD: Mutex<Option<Held>> = Mutex::new(None);

fn at([x, y, z]: [f32; 3]) -> [u64; 2] {
    [u64::from(x.to_bits()) | u64::from(y.to_bits()) << 32, u64::from(z.to_bits())]
}

/// Every frame.
///
/// # Safety
/// On the script thread, with the player in the world.
pub unsafe fn keep(player: [u64; 2], seconds: f64) {
    let mut held = HELD.lock().unwrap_or_else(|broken| broken.into_inner());
    let held = held.get_or_insert_with(|| Held { seconds: 0.0, seats: None, known: HashSet::new() });
    held.seconds += seconds;
    if held.seconds < SECONDS_BETWEEN_LOOKS {
        return;
    }
    held.seconds = 0.0;
    let seats = held.seats.get_or_insert_with(|| SEATS.iter().map(|name| hash(name)).collect());
    // SAFETY: the caller's; what the natives take is with their names above. An entity is a handle of 16 bytes, a place three numbers in 16.
    unsafe {
        let number = |native, values: &[u64]| Natives.call::<1>(native, values).map_or(0, |[number]| number as u32);
        let Some(here) = Natives.call::<2>(GET_ENTITY_COORDS, &[player[0], player[1], 1]) else { return };
        let place = [here[0] as u32, (here[0] >> 32) as u32, here[1] as u32].map(f32::from_bits);
        let near = |inside: [f32; 3]| inside.iter().zip(place).map(|(a, b)| (a - b) * (a - b)).sum::<f32>() < NEAR_ROOMS * NEAR_ROOMS;
        let rooms: Vec<[f32; 3]> = diary::with(|rooms, _| rooms.iter().map(|room| room.inside).filter(|&inside| near(inside)).collect());
        let ours: HashSet<u32> = rooms.into_iter().map(|inside| number(GET_INTERIOR_AT_COORDS, &at(inside))).filter(|&interior| interior != 0).collect();
        if ours.is_empty() {
            return;
        }
        if held.known.len() > MOST_KNOWN {
            held.known.clear();
        }
        let set = u64::from(number(CREATE_ITEMSET, &[1]));
        number(GET_ENTITIES_NEAR_POINT, &[here[0], u64::from(here[1] as u32), u64::from(NEAR.to_bits()), set, OBJECTS]);
        for index in 0..u64::from(number(GET_ITEMSET_SIZE, &[set]).min(MOST_OBJECTS)) {
            let item = number(GET_INDEXED_ITEM_IN_ITEMSET, &[index, set]);
            let Some(object) = Natives.call::<2>(GET_OBJECT_FROM_INDEXED_ITEM, &[u64::from(item)]) else { break };
            if object == [0; 2] || held.known.contains(&object) {
                continue;
            }
            let is_seat = seats.contains(&number(GET_ENTITY_MODEL, &object));
            let interior = if is_seat { number(GET_INTERIOR_FROM_ENTITY, &object) } else { 0 };
            // One without an interior may get it a moment later.
            if !is_seat || interior != 0 {
                held.known.insert(object);
            }
            if ours.contains(&interior) {
                Natives.call_void(FREEZE_ENTITY_POSITION, &[object[0], object[1], 1]);
            }
        }
        number(DESTROY_ITEMSET, &[set]);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn no_seat_is_named_twice() {
        let all: HashSet<u32> = SEATS.iter().map(|name| hash(name)).collect();
        assert_eq!(all.len(), SEATS.len());
        assert!(all.contains(&hash("prop_am_chair_stool_04a")) && !all.contains(&hash("prop_am_workbench_wood_01a")));
    }
}
