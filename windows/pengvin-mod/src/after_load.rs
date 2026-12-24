//! Asks the game again for the model swaps and hides that the mod asked for, when it has forgotten them.
//!
//! The game drops them when a save is loaded. The mod keeps in mind what it has asked for, so without this the hotel gets the
//! stand-in lobby back in the middle of the real one, for as long as the game runs.

use std::sync::Mutex;

/// What makes a change, and what takes it back; both take the same values, but for a last flag that a hide's removal lacks.
struct Change {
    make: u64,
    undo: u64,
    undo_values: usize,
}

const CHANGES: [Change; 2] = [
    Change { make: 0xDF49_0A53_EF4D_DE7C, undo: 0x5EB3_47E8_7DB1_E3D9, undo_values: 6 }, // CREATE_MODEL_SWAP, REMOVE_MODEL_SWAP
    Change { make: 0x6555_4E82_2EC9_F6F5, undo: 0x8909_DEC5_C0C7_567A, undo_values: 5 }, // CREATE_MODEL_HIDE_EXCLUDING_SCRIPT_OBJECTS, REMOVE_MODEL_HIDE
];

static MADE: Mutex<Vec<(usize, Vec<u64>)>> = Mutex::new(Vec::new());

/// Remembers the change, if this call makes or undoes one.
pub fn note(native: u64, values: &[u64]) {
    let Some(kind) = CHANGES.iter().position(|change| native == change.make || native == change.undo) else { return };
    let mut made = MADE.lock().unwrap_or_else(|broken| broken.into_inner());
    let same = CHANGES[kind].undo_values.min(values.len());
    made.retain(|(other, theirs)| *other != kind || theirs.get(..same) != values.get(..same));
    if native == CHANGES[kind].make {
        made.push((kind, values.to_vec()));
    }
}

/// Makes every change that was not undone once more, through `call`. It is undone first, so that the game never has it twice.
/// How many there are.
pub fn again(mut call: impl FnMut(u64, &[u64])) -> usize {
    let made = MADE.lock().unwrap_or_else(|broken| broken.into_inner());
    for (kind, values) in made.iter() {
        let change = &CHANGES[*kind];
        call(change.undo, &values[..change.undo_values.min(values.len())]);
        call(change.make, values);
    }
    made.len()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn what_is_undone_is_not_made_again() {
        let ([swap, hide], other) = (CHANGES, 0x1234);
        note(hide.make, &[1, 2, 3, 4, 1]);
        note(hide.make, &[1, 2, 3, 4, 1]);
        note(swap.make, &[1, 2, 3, 4, 5, 1]);
        note(swap.make, &[9, 2, 3, 4, 5, 1]);
        note(swap.undo, &[1, 2, 3, 4, 5, 1]);
        note(other, &[7]);
        let mut calls = Vec::new();
        assert_eq!(again(|native, values| calls.push((native, values.to_vec()))), 2);
        let (hide_values, swapped) = (vec![1, 2, 3, 4, 1], vec![9, 2, 3, 4, 5, 1]);
        assert_eq!(calls, [(hide.undo, hide_values.clone()), (hide.make, hide_values), (swap.undo, swapped.clone()), (swap.make, swapped)]);
    }
}
