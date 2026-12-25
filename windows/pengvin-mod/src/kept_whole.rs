//! Keeps the game from freeing a part of the packs' files that is still in use.
//!
//! The files that say what is where (`..._metadata.rpf`) end with tables that the game needs only while it loads them. How many
//! pages to keep is in the file's header; the game frees the pages after those, and soon loads something else there. In the game's
//! own files all the data is in the pages it keeps. VI Interiors adds its data at the end, after the tables, and leaves the number
//! as it was: the game then reads its lists out of freed memory, which crashes it or leaves an interior empty. How soon depends on
//! the runner. So just before the game takes in such a file, a file with data after the pages to keep is made to be kept whole.
//! That costs a few pages, and does nothing to files that are right.

use std::sync::atomic::{AtomicU32, Ordering};

use crate::hooks::{Hooks, Regs};
use crate::{NOT_THIS_GAME, log};

/// The game's functions that take in a loaded file of this kind, of its two stores: `(store, file number, loaded file)`.
const TAKE_IN: [(usize, [u8; 6]); 2] =
    [(0x222_1460, [0x41, 0x57, 0x41, 0x56, 0x41, 0x55]), (0x46_59B0, [0x41, 0x57, 0x41, 0x56, 0x56, 0x57])];

/// What a file's pointers start with, before the game makes addresses of them.
const FILE_START: u64 = 0x5000_0000;
/// The same for a file's second part, for the graphics card. The pages to keep are not about that part.
const GRAPHICS_START: u64 = 0x6000_0000;
const TAG: &[u8; 4] = b"0DRP";
const TAG_AT: u64 = 0x10;
const BLOCKS_AT: u64 = 0x38;
const BLOCK_COUNT_AT: u64 = 0x4C;
/// How many pages to keep; 0 is all.
const KEEP_AT: u64 = 0x4E;
const PAGE: u64 = 0x1000;
/// A block: type (4 bytes), size (4), pointer (8).
const BLOCK: u64 = 16;

/// A file in memory, in one or more pieces: `(where the piece starts in the file, address, size)`.
struct Loaded {
    pieces: Vec<(u64, u64, u64)>,
}

impl Loaded {
    /// The file of the game's record of it: how many pieces (1 byte), then from 16 bytes on each piece's start, address and size.
    unsafe fn of(record: *const u8) -> Self {
        // SAFETY: the caller's.
        unsafe {
            let count = usize::from(record.read());
            let pieces = std::slice::from_raw_parts(record.add(16).cast::<[u64; 3]>(), count);
            Self { pieces: pieces.iter().map(|[start, address, size]| (start.wrapping_sub(FILE_START), *address, *size)).collect() }
        }
    }

    /// The address of `size` bytes at `offset`, if they are in one piece.
    fn at(&self, offset: u64, size: u64) -> Option<u64> {
        let (start, address, _) = self.pieces.iter().find(|(start, _, length)| offset >= *start && offset + size <= start.saturating_add(*length))?;
        Some(address + (offset - start))
    }

    unsafe fn read<const N: usize>(&self, offset: u64) -> Option<[u8; N]> {
        // SAFETY: inside a piece, which the caller says is there.
        self.at(offset, N as u64).map(|address| unsafe { (address as *const [u8; N]).read_unaligned() })
    }

    /// Where the data ends in the file, if that is after the pages that the game would keep.
    unsafe fn data_after_kept(&self) -> Option<u64> {
        // SAFETY: the caller's, for all.
        unsafe {
            if &self.read::<4>(TAG_AT)? != TAG {
                return None;
            }
            let kept = u64::from(u16::from_le_bytes(self.read(KEEP_AT)?)) * PAGE;
            let count = u64::from(u16::from_le_bytes(self.read(BLOCK_COUNT_AT)?));
            let blocks = u64::from_le_bytes(self.read(BLOCKS_AT)?).checked_sub(FILE_START)?;
            let mut end = 0;
            for index in 0..count {
                let block = blocks + index * BLOCK;
                let size = u64::from(u32::from_le_bytes(self.read(block + 4)?));
                let data = u64::from_le_bytes(self.read(block + 8)?);
                if data < GRAPHICS_START {
                    end = end.max(data.checked_sub(FILE_START)? + size);
                }
            }
            (kept != 0 && end > kept).then_some(end)
        }
    }

    unsafe fn keep_whole(&self) {
        if let Some(address) = self.at(KEEP_AT, 2) {
            // SAFETY: the caller's; the game has not taken in the file yet, so nobody else uses it.
            unsafe { (address as *mut u16).write_unaligned(0) };
        }
    }
}

/// Runs before the game takes in a file.
unsafe extern "C" fn take_in(_user: usize, regs: *mut Regs) {
    static KEPT: AtomicU32 = AtomicU32::new(0);
    // SAFETY: a store takes in a file.
    unsafe { crate::borrow::look(&*regs) }
    // SAFETY: r8 is the function's third argument, which starts with a pointer to the record of the loaded file.
    unsafe {
        let record = ((*regs).r8 as *const *const u8).read();
        if record.is_null() {
            return;
        }
        let file = Loaded::of(record);
        if file.data_after_kept().is_some() {
            file.keep_whole();
            if KEPT.fetch_add(1, Ordering::Relaxed) == 0 {
                log::info("the first file with data in the part that the game frees is loaded: such files are kept whole");
            }
        }
    }
}

/// Stages the hooks.
pub fn stage(title_base: usize) -> Result<(), String> {
    for (function, start) in TAKE_IN {
        // SAFETY: whole instructions of build 1.0.2.1, compared before anything is written.
        if !unsafe { Hooks.stage_before(title_base + function, &start, take_in, 0, false) } {
            return Err(NOT_THIS_GAME.into());
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A file with one block, of 16 bytes at `data`, that the game keeps `keep` pages of.
    fn file(size: usize, keep: u16, data: u64) -> Vec<u8> {
        let mut file = vec![0; size];
        let mut put = |at: u64, bytes: &[u8]| file[at as usize..][..bytes.len()].copy_from_slice(bytes);
        put(TAG_AT, TAG);
        put(BLOCKS_AT, &(FILE_START + 0x1800).to_le_bytes());
        put(BLOCK_COUNT_AT, &1u16.to_le_bytes());
        put(KEEP_AT, &keep.to_le_bytes());
        put(0x1804, &16u32.to_le_bytes());
        put(0x1808, &(FILE_START + data).to_le_bytes());
        file
    }

    /// Has the hook look at the file, loaded in pieces that start at these offsets, each somewhere else in memory. The pages to keep after.
    fn kept(file: &[u8], starts: &[usize]) -> u16 {
        let ends = starts.iter().skip(1).copied().chain([file.len()]);
        let mut pieces: Vec<Vec<u8>> = starts.iter().zip(ends).map(|(start, end)| file[*start..end].to_vec()).collect();
        let mut record = vec![starts.len() as u64, 0];
        for (start, piece) in starts.iter().zip(&mut pieces) {
            record.extend([FILE_START + *start as u64, piece.as_mut_ptr() as u64, piece.len() as u64]);
        }
        let resource = [record.as_ptr() as u64];
        let mut regs = Regs { r8: resource.as_ptr() as u64, ..Regs::default() };
        unsafe { take_in(0, &mut regs) };
        u16::from_le_bytes([pieces[0][KEEP_AT as usize], pieces[0][KEEP_AT as usize + 1]])
    }

    #[test]
    fn data_after_the_kept_pages_keeps_the_file_whole() {
        assert_eq!(kept(&file(0x2100, 1, 0x20F0), &[0]), 0);
        assert_eq!(kept(&file(0x2100, 1, 0xFF8), &[0]), 0, "a block across the edge");
        assert_eq!(kept(&file(0x1_2000, 0x11, 0x1_1000), &[0, 0x1_0000]), 0, "in the second piece");
    }

    #[test]
    fn a_file_that_is_right_stays_as_it_is() {
        assert_eq!(kept(&file(0x2100, 1, 0xFF0), &[0]), 1);
        assert_eq!(kept(&file(0x2100, 0, 0x20F0), &[0]), 0);
        assert_eq!(kept(&file(0x1_2000, 0x11, 0x1_0FF0), &[0, 0x1_0000]), 0x11);
    }

    #[test]
    fn other_files_and_broken_ones_are_left_alone() {
        let mut other = file(0x2100, 1, 0x20F0);
        other[TAG_AT as usize] = b'1';
        assert_eq!(kept(&other, &[0]), 1);
        assert_eq!(kept(&file(0x2100, 1, GRAPHICS_START - FILE_START), &[0]), 1, "a block for the graphics card");
        let mut broken = file(0x2100, 1, 0x20F0);
        broken[BLOCKS_AT as usize..][..8].copy_from_slice(&u64::MAX.to_le_bytes());
        assert_eq!(kept(&broken, &[0]), 1);
        let mut none = Regs { r8: [0u64].as_ptr() as u64, ..Regs::default() };
        unsafe { take_in(0, &mut none) };
    }
}
