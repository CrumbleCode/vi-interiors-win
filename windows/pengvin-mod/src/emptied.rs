//! Changes the props that the mod hides for a speck, instead.
//!
//! The game counts a hidden prop as one that is not there yet, and shows the far model of the whole block of houses until all of it is.
//! That far model has the fake rooms behind the shop windows in it, so they stood in ours after all, and it kept the daylight out.
//! A prop that was changed for another model is there. The speck is the game's own model for a lamp without a shape, a centimetre large.

use std::sync::Mutex;

use crate::log;

const CREATE_MODEL_HIDE: u64 = 0x6555_4E82_2EC9_F6F5;
const REMOVE_MODEL_HIDE: u64 = 0x8909_DEC5_C0C7_567A;
const CREATE_MODEL_SWAP: u64 = 0xDF49_0A53_EF4D_DE7C;
const REQUEST_MODEL: u64 = 0x9DB9_03CF_05D7_01C5;
pub const HAS_MODEL_LOADED: u64 = 0x622A_2E49_ED7C_4747;
/// `light_spo`.
const SPECK: u64 = 0xFE29_8E86_D514_74D6;
/// Of a hide: a place in two values, a radius, a model and a flag. A swap has the new model before the flag.
const HIDE_VALUES: usize = 5;

/// What was hidden while the game did not have the speck yet.
static WAITING: Mutex<Vec<Vec<u64>>> = Mutex::new(Vec::new());

/// Remembers a hide, to be made a swap as soon as that can be.
pub fn note(native: u64, values: &[u64]) {
    if native == CREATE_MODEL_HIDE && values.len() == HIDE_VALUES {
        WAITING.lock().unwrap_or_else(|broken| broken.into_inner()).push(values.to_vec());
    }
}

/// Makes swaps of the hides that wait, if the game has the speck. `call` gives whether the model is loaded, when asked that.
pub fn keep(mut call: impl FnMut(u64, &[u64]) -> u64) {
    let mut waiting = WAITING.lock().unwrap_or_else(|broken| broken.into_inner());
    if waiting.is_empty() {
        return;
    }
    if call(HAS_MODEL_LOADED, &[SPECK]) as u8 == 0 {
        call(REQUEST_MODEL, &[SPECK, 0]);
        return;
    }
    for hidden in waiting.iter() {
        call(REMOVE_MODEL_HIDE, hidden);
        call(CREATE_MODEL_SWAP, &swap(hidden));
    }
    log::info(&format!("{} props in the rooms are changed for a speck", waiting.len()));
    waiting.clear();
}

/// The values of the swap that does what a hide does.
fn swap(hidden: &[u64]) -> Vec<u64> {
    let (place, flag) = hidden.split_at(HIDE_VALUES - 1);
    [place, &[SPECK], flag].concat()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_hide_becomes_a_swap_once_the_speck_is_there() {
        note(CREATE_MODEL_SWAP, &[1, 2, 3, 4, 5, 1]);
        note(CREATE_MODEL_HIDE, &[1, 2, 3, 4, 1]);
        let mut calls = Vec::new();
        keep(|native, _| {
            calls.push(native);
            0
        });
        assert_eq!(calls, [HAS_MODEL_LOADED, REQUEST_MODEL]);
        let mut calls = Vec::new();
        keep(|native, values| {
            calls.push((native, values.to_vec()));
            1
        });
        assert_eq!(calls[1..], [(REMOVE_MODEL_HIDE, vec![1, 2, 3, 4, 1]), (CREATE_MODEL_SWAP, vec![1, 2, 3, 4, SPECK, 1])]);
        let mut calls = 0;
        keep(|_, _| {
            calls += 1;
            1
        });
        assert_eq!(calls, 0);
    }
}
