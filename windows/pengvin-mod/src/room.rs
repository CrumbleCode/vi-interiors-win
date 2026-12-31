//! Room for more things in the world at once.
//!
//! Everything that is loaded around the player has a place in one list of the game's, of 25,000 places, and the game stops when there is none left.
//! Beside the villas of Vice City it uses 20,000 of them itself together with our rooms, and the thousands of parts of some villas side by side
//! were too many. The game makes the list once, while it starts, and nothing else in it goes by the number: so it is made longer.

use crate::hooks::Hooks;
use crate::log;

/// In the function that makes the list: `mov dword ptr [rcx], 25000`, `mov rsi, rcx`, and `mov edx, 2000000`, the bytes for places of 80 each.
const MAKES_LIST: usize = 0x5AD_7A27;
const PLACES_OF_GAME: u32 = 25_000;
const PLACES: u32 = 60_000;
const PLACE_SIZE: u32 = 80;

const fn code(places: u32) -> [u8; 14] {
    let [a, b, c, d] = places.to_le_bytes();
    let [e, f, g, h] = (places * PLACE_SIZE).to_le_bytes();
    [0xC7, 0x01, a, b, c, d, 0x48, 0x89, 0xCE, 0xBA, e, f, g, h]
}

/// The game has a second list, of what is solid or moves among those things: 22,500 places of 224 bytes, and it stops when that is full too. In the
/// hall of a villa 20,000 are taken, so on the way from one villa to the next it could fill up. Only one place asks for the number, in the game's
/// settings, and all that goes with the list is made as long as the list. Some of it keeps the numbers of places in 16 bits: fewer than 65,536.
const ASKS_SOLID: usize = 0x5AD_8E60;
const SETTING: usize = 0x50C_EF40;
const SOLID: u32 = 45_000;

/// `call SETTING`, as it stands in the game.
const fn asks() -> [u8; 5] {
    let [a, b, c, d] = (SETTING as i32 - (ASKS_SOLID as i32 + 5)).to_le_bytes();
    [0xE8, a, b, c, d]
}

/// `mov eax, places`: the answer, without asking.
const fn answers(places: u32) -> [u8; 5] {
    let [a, b, c, d] = places.to_le_bytes();
    [0xB8, a, b, c, d]
}

/// Stages the longer lists. The interiors work without it too, so where the code is another there is only a line in the log.
pub fn stage(title_base: usize) {
    // SAFETY: the same three instructions with other numbers, compared before anything is written.
    if unsafe { Hooks.stage_patch(title_base + MAKES_LIST, &code(PLACES_OF_GAME), &code(PLACES)) } {
        log::info(&format!("room for {PLACES} things in the world"));
    } else {
        log::warn("the list of things in the world keeps its length: another mod changed that code");
    }
    // SAFETY: one call becomes one instruction of the same length, compared before anything is written; what it leaves in the other registers is not used.
    if unsafe { Hooks.stage_patch(title_base + ASKS_SOLID, &asks(), &answers(SOLID)) } {
        log::info(&format!("room for {SOLID} solid things in the world"));
    } else {
        log::warn("the list of solid things in the world keeps its length: another mod changed that code");
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_code_is_that_of_the_game() {
        assert_eq!(code(PLACES_OF_GAME), [0xC7, 0x01, 0xA8, 0x61, 0, 0, 0x48, 0x89, 0xCE, 0xBA, 0x80, 0x84, 0x1E, 0]);
    }

    #[test]
    fn the_solid_things_fit_in_16_bits() {
        assert_eq!(asks()[0], 0xE8);
        assert!(SOLID > 22_500 && SOLID < 0x1_0000);
        assert_eq!(answers(SOLID), [0xB8, 0xC8, 0xAF, 0, 0]);
    }

    #[test]
    fn the_bytes_grow_with_the_places() {
        let new = code(PLACES);
        assert_eq!(u32::from_le_bytes([new[10], new[11], new[12], new[13]]), PLACES * PLACE_SIZE);
    }
}
