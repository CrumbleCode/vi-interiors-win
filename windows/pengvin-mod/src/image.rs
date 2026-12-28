//! Finds the game in this process. A runner maps it itself, under a name of its own or none at all, so it is known by the
//! size and the time stamp in its header.

use std::ffi::c_void;
use std::mem::size_of;

use windows_sys::Win32::System::Diagnostics::Debug::ReadProcessMemory;
use windows_sys::Win32::System::Memory::{
    MEM_COMMIT, MEM_IMAGE, MEM_PRIVATE, MEMORY_BASIC_INFORMATION, PAGE_EXECUTE, PAGE_EXECUTE_READ, PAGE_EXECUTE_READWRITE, PAGE_EXECUTE_WRITECOPY, PAGE_GUARD,
    PAGE_NOACCESS, VirtualQuery,
};
use windows_sys::Win32::System::Threading::GetCurrentProcess;

/// Build 1.0.2.1 of the game. LarpMoreBetter 0.9 makes a program of its own of it, with the same time stamp, everything in its place, and more behind it.
const TIME_STAMP: u32 = 0x6AF7_83D4;
const IMAGE_SIZE: u32 = 184_995_840;

const RUNS: u32 = PAGE_EXECUTE | PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY;

/// Copies memory that another thread may be freeing. Whether all of it could be read.
pub fn read(address: usize, out: &mut [u8]) -> bool {
    let mut done = 0;
    // SAFETY: Windows checks the source, and writes no more than `out` holds.
    let ok = unsafe { ReadProcessMemory(GetCurrentProcess(), address as *const c_void, out.as_mut_ptr().cast(), out.len(), &mut done) };
    ok != 0 && done == out.len()
}

fn region(address: usize) -> Option<MEMORY_BASIC_INFORMATION> {
    // SAFETY: plain data, filled in by Windows.
    let mut info: MEMORY_BASIC_INFORMATION = unsafe { std::mem::zeroed() };
    let size = unsafe { VirtualQuery(address as *const c_void, &mut info, size_of::<MEMORY_BASIC_INFORMATION>()) };
    (size != 0).then_some(info)
}

/// The size, time stamp and first code address in the header of a 64-bit program.
fn header(start: &[u8]) -> Option<(u32, u32, u32)> {
    let word = |at: usize| Some(u32::from_le_bytes(start.get(at..at + 4)?.try_into().ok()?));
    if start.get(..2)? != b"MZ" {
        return None;
    }
    let pe = word(0x3C)? as usize;
    if pe > 0x800 || start.get(pe..pe + 4)? != b"PE\0\0" || start.get(pe + 24..pe + 26)? != [0x0B, 0x02] {
        return None;
    }
    Some((word(pe + 24 + 56)?, word(pe + 8)?, word(pe + 24 + 20)?))
}

/// Where the game is mapped with code that can run, or none yet.
pub fn find() -> Option<usize> {
    let mut address = 0x1_0000;
    while let Some(info) = region(address) {
        let base = info.BaseAddress as usize;
        let first = info.AllocationBase as usize == base;
        let kind = info.Type == MEM_IMAGE || info.Type == MEM_PRIVATE;
        if first && kind && info.State == MEM_COMMIT && info.Protect & (PAGE_NOACCESS | PAGE_GUARD) == 0 {
            let mut start = [0u8; 0x1000];
            if read(base, &mut start)
                && let Some((IMAGE_SIZE.., TIME_STAMP, code)) = header(&start)
                && region(base + code as usize).is_some_and(|code| code.State == MEM_COMMIT && code.Protect & RUNS != 0)
            {
                return Some(base);
            }
        }
        address = base.checked_add(info.RegionSize)?;
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    fn program(size: u32, stamp: u32) -> Vec<u8> {
        let mut start = vec![0u8; 0x1000];
        start[..2].copy_from_slice(b"MZ");
        start[0x3C] = 0x80;
        start[0x80..0x84].copy_from_slice(b"PE\0\0");
        start[0x88..0x8C].copy_from_slice(&stamp.to_le_bytes());
        start[0x98..0x9A].copy_from_slice(&[0x0B, 0x02]);
        start[0x98 + 20..0x98 + 24].copy_from_slice(&0x1000u32.to_le_bytes());
        start[0x98 + 56..0x98 + 60].copy_from_slice(&size.to_le_bytes());
        start
    }

    #[test]
    fn a_header_tells_size_and_stamp() {
        assert_eq!(header(&program(IMAGE_SIZE, TIME_STAMP)), Some((IMAGE_SIZE, TIME_STAMP, 0x1000)));
    }

    #[test]
    fn a_program_made_of_the_game_is_the_game() {
        let is_game = |size| matches!(header(&program(size, TIME_STAMP)), Some((IMAGE_SIZE.., TIME_STAMP, _)));
        assert!(is_game(IMAGE_SIZE) && is_game(190_074_880)); // as it is, and LarpMoreBetter 0.9.1
        assert!(!is_game(IMAGE_SIZE - 0x1000));
    }

    #[test]
    fn what_is_no_program_is_passed_over() {
        assert_eq!(header(&[0; 0x1000]), None);
        assert_eq!(header(b"MZ"), None);
        let mut far = program(1, 1);
        far[0x3C..0x40].copy_from_slice(&u32::MAX.to_le_bytes());
        assert_eq!(header(&far), None);
    }

    #[test]
    fn this_test_is_not_the_game() {
        assert_eq!(find(), None);
    }

    #[test]
    fn memory_that_is_not_there_is_not_read() {
        assert!(!read(0x10, &mut [0; 4]));
    }
}
