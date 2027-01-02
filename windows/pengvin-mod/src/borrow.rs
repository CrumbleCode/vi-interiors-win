//! Has the game load files of its own, and copies them when they are in memory.
//!
//! Every kind of file has a store. A store finds a file's number by the hash of its name, and is given the file when it is loaded, before
//! anything in it is changed: that is where the copy is made. Asking for a file and letting go of it goes through the game's own streaming, so
//! this does nothing that the game does not do all the time.

use std::collections::HashMap;
use std::ffi::c_void;
use std::sync::atomic::{AtomicBool, AtomicU32, AtomicUsize, Ordering};
use std::sync::{Mutex, MutexGuard, OnceLock};
use std::time::{Duration, Instant};

use windows_sys::Win32::System::Memory::{MEM_COMMIT, MEMORY_BASIC_INFORMATION, PAGE_GUARD, PAGE_NOACCESS, VirtualQuery};

use crate::hooks::{Hooks, Regs};
use crate::recipe::{Source, crc};
use crate::{NOT_THIS_GAME, log};

/// The stores, by number.
const STORES: usize = 0x764_AA10;
const FIRST_NUMBER_AT: usize = 8;
/// Of a store's functions: finds a file's number, `(store, number out, key)`; and whether it goes by the long hash.
const FIND: usize = 0x10;
const BY_LONG_HASH: usize = 0xC8;
const NOT_FOUND: u32 = 0x3F_FFFF;
/// Asks for a file, or lets go of the one that was asked for: `(what is asked for, number, how)`.
const ASK: usize = 0x4FE_FC40;
const ASK_START: [u8; 6] = [0x41, 0x56, 0x56, 0x57, 0x55, 0x53];
const IS_LOADED: usize = 0x4E5_1F40;
const IS_LOADED_START: [u8; 5] = [0x56, 0x48, 0x83, 0xEC, 0x20];
const NOTHING: u32 = 0x0FFF_FFFF;
const TO_KEEP: u16 = 2;

/// The functions of the stores that take in a loaded file: `(store, number, what was loaded)`. The two that `kept_whole` has are not here.
const TAKE_IN: [(usize, &[u8]); 4] = [
    (0x054_BB90, &[0x41, 0x56, 0x56, 0x57, 0x53]),
    (0x23C_C5C0, &[0x41, 0x56, 0x56, 0x57, 0x53]),
    (0x23C_6A90, &[0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x40]),
    (0x4E8_B270, &[0x41, 0x57, 0x41, 0x56, 0x41, 0x54]),
];
/// The stores that these and `kept_whole`'s belong to.
const KNOWN_STORES: [u8; 6] = [0x02, 0x04, 0x06, 0x0B, 0x49, 0x4A];
/// A constructor of the game, of a thing that can use any byte of its file: `(the thing, what was loaded)`. Only cnf has its own in its place.
const USES_ALL: usize = 0x4B_21D0;
const USES_ALL_START: [u8; 9] = [0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x48, 0x89, 0xD7];
/// Such a thing, all zeros. Its size is 0x40; this is more than enough.
#[repr(C, align(64))]
struct Thing([u64; 32]);
/// A file is in at most so many pieces.
const MOST_PIECES: usize = 64;
const PIECES_AT: usize = 16;
/// The size of a file of which the size and the checksum are not known.
pub const ANY_SIZE: usize = usize::MAX;

const LOOK_EVERY: u32 = 10;
/// Files asked for at a time.
const AT_ONCE: usize = if cfg!(copy_files) { 24 } else { 4 };
/// Seconds without a new file after which the rest is given up.
const PATIENCE: f64 = if cfg!(copy_files) { 20.0 } else { 90.0 };

/// How long the game may take over a file before another one gets its turn. It is asked for again after the others.
const TURN: Duration = Duration::from_secs(5);

/// Seconds without a new file after which the player is asked to move on, when all that is left is what the game keeps loaded for the place
/// where the player is. Such a file is given to its store again only after the game has let go of it.
const HELD_FOR: f64 = 12.0;

/// How many files the game keeps for the place where the player is, when nothing else is left.
static HELD: AtomicUsize = AtomicUsize::new(0);

/// How many files wait for the player to go somewhere else; 0: none, or others are still being loaded.
pub fn held() -> usize {
    HELD.load(Ordering::Relaxed)
}

/// The time waited, which stands still while all that is left is what the game itself keeps loaded: that comes free, and then has its time.
fn counted(waited: f64, left: usize, held: usize) -> f64 {
    if !cfg!(copy_files) && held > 0 && held == left { waited.min(HELD_FOR + 1.0) } else { waited }
}

struct Wanted {
    source: Source,
    place: Option<Place>,
    /// What the game keeps of the request; it may look at it as long as the game runs.
    request: &'static AtomicU32,
    copy: Option<Vec<u8>>,
    /// When the game was asked for it, and how often before that.
    asked: Option<Instant>,
    turns: u32,
}

static BASE: AtomicUsize = AtomicUsize::new(0);
static WANTED: Mutex<Vec<Wanted>> = Mutex::new(Vec::new());
/// Whether any file is still to be copied, so that the hooks cost nothing otherwise.
static BUSY: AtomicBool = AtomicBool::new(false);
static WAITED: Mutex<f64> = Mutex::new(0.0);
static DONE: OnceLock<()> = OnceLock::new();
/// Where the constructor is, if the build has its own in its place; 0: it is the game's.
static WHOLE: AtomicUsize = AtomicUsize::new(0);

/// The bytes of the files, by name.
pub type Copies = HashMap<String, Vec<u8>>;

fn wanted() -> MutexGuard<'static, Vec<Wanted>> {
    WANTED.lock().unwrap_or_else(|broken| broken.into_inner())
}

/// Stages the hooks for copying these files.
pub fn stage(title_base: usize, sources: Vec<Source>) -> Result<(), String> {
    if sources.is_empty() {
        return Ok(());
    }
    if let Some(other) = sources.iter().find(|source| !KNOWN_STORES.contains(&source.store)) {
        return Err(format!("{} is a kind of file that this version of the mod cannot copy", other.name));
    }
    let start = |at: usize, bytes: &[u8]| {
        let mut found = vec![0; bytes.len()];
        crate::image::read(title_base + at, &mut found) && found == bytes
    };
    if !start(ASK, &ASK_START) || !start(IS_LOADED, &IS_LOADED_START) {
        return Err(NOT_THIS_GAME.into());
    }
    for (function, start) in TAKE_IN {
        // SAFETY: whole instructions of build 1.0.2.1, compared before anything is written.
        if !unsafe { Hooks.stage_before(title_base + function, start, taken_in, 0, false) } {
            return Err(NOT_THIS_GAME.into());
        }
    }
    WHOLE.store(if start(USES_ALL, &USES_ALL_START) { 0 } else { title_base + USES_ALL }, Ordering::Relaxed);
    let asked = || Box::leak(Box::new(AtomicU32::new(NOTHING)));
    *wanted() = sources.into_iter().map(|source| Wanted { source, place: None, request: asked(), copy: None, asked: None, turns: 0 }).collect();
    BASE.store(title_base, Ordering::Relaxed);
    BUSY.store(true, Ordering::Release);
    Ok(())
}

unsafe extern "C" fn taken_in(_user: usize, regs: *mut Regs) {
    // SAFETY: the hook's own.
    unsafe { look(&*regs) }
}

/// Runs before a store takes in a file.
///
/// # Safety
/// The registers are those of a call of a store's function for that.
pub unsafe fn look(regs: &Regs) {
    if !BUSY.load(Ordering::Acquire) {
        return;
    }
    let (store, number) = (regs.rcx as usize, regs.rdx as u32);
    let mut all = wanted();
    let Some(file) = all.iter_mut().find(|file| file.copy.is_none() && file.place.as_ref().is_some_and(|place| place.store == store && place.number == number)) else { return };
    // SAFETY: the third argument is what was loaded, and not taken in yet.
    unsafe { put_in_place(WHOLE.load(Ordering::Relaxed), regs.r8 as *const *const u8) };
    // SAFETY: the third argument starts with a pointer to the record of the loaded file.
    let copy = unsafe { copy((regs.r8 as *const *const u8).read()) };
    #[cfg(copy_files)]
    if copy.is_some() {
        // SAFETY: as in `copy`, which has looked at it.
        let system = unsafe { system_size((regs.r8 as *const *const u8).read()) };
        SYSTEM_SIZES.lock().unwrap_or_else(|broken| broken.into_inner()).insert(file.source.name.clone(), system);
    }
    match copy {
        Some(copy) if file.source.size == ANY_SIZE || copy.len() == file.source.size && crc(&copy) == file.source.crc => {
            log::debug(&format!("{}: copied, {} bytes", file.source.name, copy.len()));
            file.copy = Some(copy);
        }
        // Something changes a few values in it as the game loads it. What a pack takes from it can still be right, and everything that is made has a
        // checksum of its own: a pack that gets a changed part is not made.
        Some(copy) if is_changed(&file.source, copy.len()) => {
            log::info(&format!("the game's file {} has other contents than expected: a mod or the build changes it. Tried as it is", file.source.name));
            file.copy = Some(copy);
        }
        // Another try would give the same.
        Some(copy) => {
            log::error(&format!("the game's file {} is another one than expected, {} bytes: does another mod replace it?", file.source.name, copy.len()));
            file.copy = Some(Vec::new());
        }
        None => log::error(&format!("the game's file {} cannot be read", file.source.name)),
    }
}

/// Whether a file that is not as it should be is at least that file: of the same size. Without a size there is nothing to hold it against.
fn is_changed(source: &Source, size: usize) -> bool {
    !cfg!(copy_files) && source.size != ANY_SIZE && source.size != 0 && size == source.size
}

/// cnf loads the second part of a file, the one for the graphics card, into memory of its own. In the file's place there are only zeros, until something
/// is made of the file that the processor reads: then that piece of it is put there, and never the rest. So we have it make a thing that can use all of
/// it, of zeros: nothing else comes of that. The game's own constructor does not do this, and is not called.
///
/// # Safety
/// `constructor` is 0 or that function, and `loaded` what a store takes in.
unsafe fn put_in_place(constructor: usize, loaded: *const *const u8) {
    // SAFETY: the caller's.
    unsafe {
        let record = loaded.read();
        if constructor == 0 || record.is_null() || !is_readable(record as usize, PIECES_AT) || record.add(1).read() == 0 {
            return;
        }
        let make: extern "C" fn(*mut Thing, *const *const u8) -> usize = std::mem::transmute(constructor);
        let mut thing = Thing([0; 32]);
        make(&mut thing, loaded);
    }
}

fn is_readable(address: usize, size: usize) -> bool {
    let mut at = address;
    while at < address + size {
        // SAFETY: plain numbers, and room for them; it takes any address.
        let mut about: MEMORY_BASIC_INFORMATION = unsafe { std::mem::zeroed() };
        let known = unsafe { VirtualQuery(at as *const c_void, &mut about, size_of::<MEMORY_BASIC_INFORMATION>()) };
        if known == 0 || about.State != MEM_COMMIT || about.Protect & (PAGE_GUARD | PAGE_NOACCESS) != 0 {
            return false;
        }
        at = about.BaseAddress as usize + about.RegionSize;
    }
    true
}

/// The file of the game's record of it: how many pieces its first and its second part have (1 byte each), then from 16 bytes on each piece's
/// start, address and size. The pieces are in order.
unsafe fn copy(record: *const u8) -> Option<Vec<u8>> {
    if record.is_null() || !is_readable(record as usize, PIECES_AT) {
        return None;
    }
    // SAFETY: looked at above; the pieces too before they are read.
    unsafe {
        let count = usize::from(record.read()) + usize::from(record.add(1).read());
        if count == 0 || count > MOST_PIECES || !is_readable(record as usize + PIECES_AT, count * size_of::<[u64; 3]>()) {
            return None;
        }
        let mut out = Vec::new();
        for [_, address, size] in std::slice::from_raw_parts(record.add(PIECES_AT).cast::<[u64; 3]>(), count) {
            if !is_readable(*address as usize, *size as usize) {
                return None;
            }
            out.extend_from_slice(std::slice::from_raw_parts(*address as *const u8, *size as usize));
        }
        Some(out)
    }
}

/// Of the files that were copied, how much is their first part, the one that is not only for the graphics card.
#[cfg(copy_files)]
pub static SYSTEM_SIZES: std::sync::LazyLock<Mutex<HashMap<String, u64>>> = std::sync::LazyLock::new(Mutex::default);

/// # Safety
/// `copy` could read the record.
#[cfg(copy_files)]
unsafe fn system_size(record: *const u8) -> u64 {
    // SAFETY: the caller's.
    unsafe { std::slice::from_raw_parts(record.add(PIECES_AT).cast::<[u64; 3]>(), usize::from(record.read())) }.iter().map(|[_, _, size]| size).sum()
}

/// Where the game keeps a file.
struct Place {
    store: usize,
    /// In its store.
    number: u32,
    /// Among all files.
    global: u32,
}

/// Finds a file. Not under our lock: the game may be in the middle of giving a file to the same store.
unsafe fn find(base: usize, source: &Source) -> Option<Place> {
    let store_at = base + STORES + 8 * usize::from(source.store);
    // SAFETY: the game's own table of stores, and functions that all of them have.
    unsafe {
        let store = (store_at as *const usize).read();
        if store == 0 {
            return None;
        }
        let function = |at: usize| ((store as *const usize).read() as *const usize).byte_add(at).read();
        let by_long_hash: extern "C" fn(usize) -> u8 = std::mem::transmute(function(BY_LONG_HASH));
        let find: extern "C" fn(usize, *mut u32, *const [u64; 2]) -> usize = std::mem::transmute(function(FIND));
        let key = if by_long_hash(store) & 1 == 1 { [4, source.hash] } else { [3, u64::from(source.short_hash)] };
        let mut number = NOT_FOUND;
        find(store, &mut number, &key);
        let first = ((store + FIRST_NUMBER_AT) as *const u32).read();
        (number & NOT_FOUND != NOT_FOUND).then(|| Place { store, number, global: first + (number & NOT_FOUND) })
    }
}

/// Finds the files that were not there yet.
unsafe fn find_all(base: usize) {
    let new: Vec<_> = wanted().iter().enumerate().filter(|(_, file)| file.place.is_none()).map(|(index, file)| (index, file.source.clone())).collect();
    // SAFETY: the caller's.
    let found: Vec<_> = new.into_iter().filter_map(|(index, source)| Some((index, unsafe { find(base, &source) }?))).collect();
    let mut all = wanted();
    for (index, place) in found {
        all[index].place = Some(place);
    }
}

/// Every frame. Gives the copies once they are all there, or what went wrong; then never again.
///
/// # Safety
/// Only on the script thread.
pub unsafe fn frame(frame: u32, seconds: f64, ready: bool) -> Option<Result<Copies, String>> {
    let base = BASE.load(Ordering::Relaxed);
    if base == 0 || DONE.get().is_some() {
        return None;
    }
    let mut waited = WAITED.lock().unwrap_or_else(|broken| broken.into_inner());
    if ready {
        *waited += seconds;
    }
    if frame % LOOK_EVERY != 0 {
        return None;
    }
    // SAFETY: signatures of the functions in build 1.0.2.1, whose starts were compared.
    let (ask, is_loaded): (extern "C" fn(*const AtomicU32, u32, u16), extern "C" fn(u32) -> u8) =
        unsafe { (std::mem::transmute(base + ASK), std::mem::transmute(base + IS_LOADED)) };
    // SAFETY: the script thread, as the game does it.
    unsafe { find_all(base) }
    let (mut waiting, mut done, mut late, mut left, mut busy, mut held) = (Vec::new(), Vec::new(), Vec::new(), Vec::new(), 0, Vec::new());
    for (index, file) in wanted().iter_mut().enumerate() {
        let is_asked = file.request.load(Ordering::Relaxed) & NOTHING != NOTHING;
        if file.copy.is_none() {
            left.push(file.source.name.clone());
        }
        match &file.place {
            _ if file.copy.is_some() && is_asked => done.push(file.request),
            _ if is_asked && file.asked.is_some_and(|asked| asked.elapsed() > TURN) => {
                (file.asked, file.turns) = (None, file.turns + 1);
                late.push(file.request);
            }
            _ if is_asked => busy += 1,
            Some(place) if file.copy.is_none() => waiting.push((file.turns, index, file.request, place.global)),
            _ => {}
        }
    }
    // The game may take in a file while it is asked for it, so not under our lock.
    let is_quiet = done.is_empty();
    for request in done {
        *waited = 0.0;
        ask(request, NOTHING, 0);
    }
    for request in late {
        ask(request, NOTHING, 0);
    }
    waiting.sort_unstable_by_key(|(turns, index, ..)| (*turns, *index));
    if ready {
        held.extend(waiting.iter().filter(|(.., number)| is_loaded(*number) != 0).map(|(_, index, ..)| *index));
    }
    *waited = counted(*waited, left.len(), held.len());
    let only_held = if !held.is_empty() && held.len() == left.len() && *waited > HELD_FOR { held.len() } else { 0 };
    if HELD.swap(only_held, Ordering::Relaxed) == 0 && only_held > 0 {
        log::info(&format!("the game keeps {} loaded for the place where the player is; they are copied when the player goes somewhere else", left.join(", ")));
    }
    // One that is there already is not taken in again until the game has let go of it, and must not keep the others waiting.
    for (_, index, request, number) in waiting.into_iter().filter(|(.., number)| ready && is_loaded(*number) == 0).take(AT_ONCE.saturating_sub(busy)) {
        if let Some(file) = wanted().get_mut(index) {
            file.asked = Some(Instant::now());
        }
        ask(request, number, TO_KEEP);
    }
    if left.is_empty() && is_quiet {
        BUSY.store(false, Ordering::Release);
        let _ = DONE.set(());
        let files = std::mem::take(&mut *wanted());
        return Some(Ok(files.into_iter().filter_map(|file| Some((file.source.name, file.copy?))).collect()));
    }
    if *waited > PATIENCE {
        BUSY.store(false, Ordering::Release);
        let _ = DONE.set(());
        for file in wanted().iter().filter(|file| file.request.load(Ordering::Relaxed) & NOTHING != NOTHING) {
            ask(file.request, NOTHING, 0);
        }
        let problem = format!("the game did not load {}", left.join(", "));
        if cfg!(copy_files) {
            log::error(&problem);
            let files = std::mem::take(&mut *wanted());
            return Some(Ok(files.into_iter().filter_map(|file| Some((file.source.name, file.copy?))).collect()));
        }
        return Some(Err(problem));
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_file_in_pieces_is_copied_whole() {
        let (first, second) = (*b"first ", *b"second");
        let mut record = [0u64; 8];
        record[0] = 1 | 1 << 8;
        record[2..5].copy_from_slice(&[0x5000_0000, first.as_ptr() as u64, 6]);
        record[5..8].copy_from_slice(&[0x6000_0000, second.as_ptr() as u64, 6]);
        // SAFETY: a record as the game makes them, of memory that is there.
        assert_eq!(unsafe { copy(record.as_ptr().cast()) }.as_deref(), Some(&b"first second"[..]));
    }

    #[test]
    fn a_second_part_that_is_elsewhere_is_put_in_place_first() {
        /// As cnf's: every piece after the first part.
        extern "C" fn puts_all(_: *mut Thing, loaded: *const *const u8) -> usize {
            // SAFETY: the record below.
            unsafe {
                let record = loaded.read();
                let [_, address, size] = record.add(PIECES_AT).cast::<[u64; 3]>().add(usize::from(record.read())).read();
                std::ptr::write_bytes(address as *mut u8, b'x', size as usize);
            }
            0
        }
        let (first, mut second) = (*b"first ", [0u8; 6]);
        let mut record = [0u64; 8];
        record[0] = 1 | 1 << 8;
        record[2..5].copy_from_slice(&[0x5000_0000, first.as_ptr() as u64, 6]);
        record[5..8].copy_from_slice(&[0x6000_0000, second.as_mut_ptr() as u64, 6]);
        let loaded = [record.as_ptr().cast::<u8>()];
        // SAFETY: a record as the game makes them, of memory that is there.
        unsafe {
            put_in_place(0, loaded.as_ptr());
            assert_eq!(copy(loaded[0]).as_deref(), Some(&b"first \0\0\0\0\0\0"[..]));
            put_in_place(puts_all as *const () as usize, loaded.as_ptr());
            assert_eq!(copy(loaded[0]).as_deref(), Some(&b"first xxxxxx"[..]));
        }
    }

    #[test]
    fn what_the_game_keeps_loaded_is_waited_for() {
        assert_eq!(counted(PATIENCE + 1.0, 5, 0), PATIENCE + 1.0);
        assert_eq!(counted(PATIENCE + 1.0, 5, 4), PATIENCE + 1.0, "one that the game does not load is given up");
        assert_eq!(counted(3.0, 5, 5), 3.0);
        if !cfg!(copy_files) {
            // The player stood there for long, and leaves: there is time to load what came free, and the player was told to go.
            let stood = counted(PATIENCE * 20.0, 5, 5);
            assert!(stood > HELD_FOR && counted(stood, 5, 3) < PATIENCE / 2.0);
        }
    }

    #[test]
    fn a_changed_file_is_tried_only_at_its_own_size() {
        let source = |size| Source { name: "peds".into(), store: 1, short_hash: 0, hash: 0, size, crc: 0 };
        assert_eq!(is_changed(&source(269_792), 269_792), !cfg!(copy_files), "never for making recipes");
        assert!(!is_changed(&source(269_792), 269_808));
        assert!(!is_changed(&source(0), 0) && !is_changed(&source(ANY_SIZE), ANY_SIZE));
    }

    #[test]
    fn what_cannot_be_read_is_not_copied() {
        let mut record = [0u64; 8];
        record[0] = 1;
        record[2..5].copy_from_slice(&[0x5000_0000, 0x10, 6]);
        // SAFETY: it looks at the memory first.
        unsafe {
            assert_eq!(copy(std::ptr::null()), None);
            assert_eq!(copy(record.as_ptr().cast()), None);
            record[0] = 0;
            assert_eq!(copy(record.as_ptr().cast()), None);
        }
    }
}
