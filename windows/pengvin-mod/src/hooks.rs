//! Changes to the game's code, and calls of its natives, as PengVIn's `hooks` module has them.
//!
//! What a mod stages in `init` is checked at once against the game's bytes, and placed together after `init` succeeds.

use std::ffi::c_void;
use std::sync::{Condvar, Mutex};
use std::time::Duration;
use std::sync::atomic::{AtomicBool, AtomicU32, AtomicU64, Ordering};

use iced_x86::{BlockEncoder, BlockEncoderOptions, Decoder, DecoderOptions, Instruction, InstructionBlock};
use windows_sys::Win32::System::Diagnostics::Debug::FlushInstructionCache;
use windows_sys::Win32::System::Memory::{
    MEM_COMMIT, MEM_FREE, MEM_RESERVE, MEMORY_BASIC_INFORMATION, PAGE_EXECUTE_READ, PAGE_EXECUTE_READWRITE, PAGE_READWRITE, VirtualAlloc, VirtualProtect, VirtualQuery,
};
use windows_sys::Win32::System::Threading::GetCurrentProcess;

use crate::{after_load, emptied, image, log, packs, plants, vicehook};

/// The registers at the start of a hooked function. What a callback changes here, the function gets.
#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Regs {
    pub xmm: [[u64; 2]; 16],
    pub rsp: u64,
    pub r15: u64,
    pub r14: u64,
    pub r13: u64,
    pub r12: u64,
    pub rbp: u64,
    pub rdi: u64,
    pub rsi: u64,
    pub rbx: u64,
    pub r11: u64,
    pub r10: u64,
    pub r9: u64,
    pub r8: u64,
    pub rdx: u64,
    pub rcx: u64,
    pub rax: u64,
    pub flags: u64,
    pub ret: u64,
}

pub type HookCallback = unsafe extern "C" fn(user: usize, regs: *mut Regs);

/// Bytes of a jump to anywhere within 2 GB.
const JUMP: usize = 5;

struct Entry {
    address: usize,
    before: HookCallback,
    user: usize,
    calls: AtomicU32,
    /// Whether the game must have come here before the player is in the world.
    is_early: bool,
}

enum Change {
    Patch { address: usize, old: Vec<u8>, new: Vec<u8> },
    Entry { hook: &'static Entry, old: Vec<u8> },
}

static STAGED: Mutex<Vec<Change>> = Mutex::new(Vec::new());

#[derive(Clone, Copy)]
pub struct Hooks;

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

/// Whether the game has these bytes there; if not, the log says what it has.
fn has(address: usize, expected: &[u8]) -> bool {
    let mut there = vec![0; expected.len()];
    if !image::read(address, &mut there) {
        log::error(&format!("{address:#x} cannot be read"));
        return false;
    }
    if there != expected {
        log::error(&format!("the code at {address:#x} is {}, not {}", hex(&there), hex(expected)));
        return false;
    }
    true
}

fn stage(change: Change) {
    STAGED.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).push(change);
}

/// Upstream's `mov eax, 200,000`: for how many models the game makes room. It has some 168,000 of its own, and all our buildings together 33,000.
const MODELS_UPSTREAM: u32 = 200_000;
const MODELS: u32 = 300_000;

/// That code with the larger number, if this is that code.
fn more_models(new_bytes: &[u8]) -> Option<[u8; 5]> {
    let code = |number: u32| {
        let [a, b, c, d] = number.to_le_bytes();
        [0xB8, a, b, c, d]
    };
    (new_bytes == code(MODELS_UPSTREAM)).then(|| code(MODELS))
}

/// The code at a function's start, if it is a jump that a mod put there: near, or with its target right behind it.
fn their_jump(address: usize) -> Option<Vec<u8>> {
    let mut there = vec![0; 16];
    let is_read = image::read(address, &mut there);
    (is_read && (there[0] == 0xE9 || there.starts_with(&[0xFF, 0x25, 0, 0, 0, 0]))).then_some(there)
}

/// What to put in place of another mod's change of the number of models, so that the larger number counts: its call of a function of its own, or
/// its number. `None` if it is neither.
fn with_theirs(address: usize, there: &[u8]) -> Option<Vec<u8>> {
    let &[code, a, b, c, d] = there else { return None };
    let value = [a, b, c, d];
    match code {
        0xB8 if u32::from_le_bytes(value) >= MODELS => Some(there.to_vec()),
        0xB8 => Some([&[0xB8][..], &MODELS.to_le_bytes()].concat()),
        0xE8 => {
            let theirs = (address + JUMP).checked_add_signed(i32::from_le_bytes(value) as isize)?;
            call_for_models(address, Some(theirs))
        }
        _ => None,
    }
}

/// Whether the game is made to ask us for how many models it makes room, and whether it has.
static MODELS_STAGED: AtomicBool = AtomicBool::new(false);
static MODELS_ASKED: AtomicBool = AtomicBool::new(false);

/// Whether the game had made its room for models before the mod was in place. All our buildings do not fit in what it makes by itself: it then crashes.
pub(crate) fn no_room_for_models() -> bool {
    MODELS_STAGED.load(Ordering::Relaxed) && !MODELS_ASKED.load(Ordering::Relaxed)
}

/// A call, for `address`, of new code that gives the number of models: ours, or that of another mod's function if it is larger.
fn call_for_models(address: usize, theirs: Option<usize>) -> Option<Vec<u8>> {
    let room = near(address, 0x1000)?;
    let mut stub = vec![0x48, 0xB8]; // mov rax, MODELS_ASKED
    stub.extend((MODELS_ASKED.as_ptr() as u64).to_le_bytes());
    stub.extend([0xC6, 0x00, 0x01]); // mov byte [rax], 1
    if let Some(theirs) = theirs {
        stub.extend([0x48, 0x83, 0xEC, 0x28, 0x48, 0xB8]); // sub rsp, 28h; mov rax, theirs
        stub.extend((theirs as u64).to_le_bytes());
        stub.extend([0xFF, 0xD0, 0xB9]); // call rax; mov ecx, MODELS
        stub.extend(MODELS.to_le_bytes());
        stub.extend([0x39, 0xC8, 0x0F, 0x42, 0xC1, 0x48, 0x83, 0xC4, 0x28, 0xC3]); // cmp eax, ecx; cmovb eax, ecx; add rsp, 28h; ret
    } else {
        stub.push(0xB8); // mov eax, MODELS
        stub.extend(MODELS.to_le_bytes());
        stub.push(0xC3); // ret
    }
    let distance = i32::try_from(room as i64 - (address + JUMP) as i64).ok()?;
    let mut before = 0;
    // SAFETY: the room is ours, and larger than this.
    unsafe {
        std::ptr::copy_nonoverlapping(stub.as_ptr(), room as *mut u8, stub.len());
        if VirtualProtect(room as *const c_void, stub.len(), PAGE_EXECUTE_READ, &mut before) == 0 {
            return None;
        }
        FlushInstructionCache(GetCurrentProcess(), room as *const c_void, stub.len());
    }
    MODELS_STAGED.store(true, Ordering::Relaxed);
    Some([&[0xE8][..], &distance.to_le_bytes()].concat())
}

impl Hooks {
    /// Stages other bytes for some of the game's code. If they are there already, another mod did the same: that is fine.
    ///
    /// # Safety
    /// The new bytes must be sound code at that address.
    pub unsafe fn stage_patch(&self, address: usize, expected: &[u8], new_bytes: &[u8]) -> bool {
        if expected.is_empty() || expected.len() != new_bytes.len() {
            return false;
        }
        let larger = more_models(new_bytes);
        if larger.is_some() {
            log::info(&format!("room for {MODELS} models"));
        }
        // The game's own call becomes one of ours, which also keeps in mind that the game came by.
        let mut now = vec![0; expected.len()];
        if larger.is_some() && image::read(address, &mut now) && now == expected {
            let Some(call) = call_for_models(address, None) else { return false };
            stage(Change::Patch { address, old: expected.to_vec(), new: call });
            return true;
        }
        let new_bytes = larger.as_ref().map_or(new_bytes, |larger| &larger[..]);
        let mut there = vec![0; new_bytes.len()];
        if image::read(address, &mut there) && there == new_bytes {
            log::info(&format!("the code at {address:#x} was changed the same way already"));
            return true;
        }
        // Another mod made room for more models: then the larger of the two numbers counts.
        if larger.is_some()
            && there != expected
            && let Some(both) = with_theirs(address, &there)
        {
            log::info(&format!("another mod makes room for models too, at {address:#x} ({}): the larger number counts", hex(&there)));
            if both != there {
                stage(Change::Patch { address, old: there, new: both });
            }
            return true;
        }
        if !has(address, expected) {
            return false;
        }
        stage(Change::Patch { address, old: expected.to_vec(), new: new_bytes.to_vec() });
        true
    }

    /// Stages a callback before a function of the game. A callback after it, or a gate, is not made here yet.
    ///
    /// # Safety
    /// `address` must be the start of a function whose first bytes, all of `expected`, are whole instructions nothing jumps into.
    pub unsafe fn stage_entry(
        &self,
        address: usize,
        expected: &[u8],
        before: Option<HookCallback>,
        after: Option<HookCallback>,
        user: usize,
        gate: Option<&AtomicU64>,
    ) -> bool {
        let Some(before) = before else { return false };
        if after.is_some() || gate.is_some() {
            log::error("this version of the mod needs a hook that the Windows layer does not have yet");
            return false;
        }
        let (before, user) = packs::with_bundles(address, before, user);
        // SAFETY: the caller's.
        unsafe { self.stage_before(address, expected, before, user, true) }
    }

    /// The same for a callback before a function that the game can also come to later (`is_early` is false).
    ///
    /// # Safety
    /// As [`Self::stage_entry`].
    pub(crate) unsafe fn stage_before(&self, address: usize, expected: &[u8], before: HookCallback, user: usize, is_early: bool) -> bool {
        if expected.len() < JUMP {
            return false;
        }
        // Another mod's jump stays: it runs after ours, and does what it did.
        let theirs = their_jump(address);
        if let Some(theirs) = &theirs {
            log::info(&format!("another mod changed the function at {address:#x} already ({}): both run", hex(theirs)));
        } else if !has(address, expected) {
            return false;
        }
        let expected = theirs.as_deref().unwrap_or(expected);
        let hook = Box::leak(Box::new(Entry { address, before, user, calls: AtomicU32::new(0), is_early }));
        stage(Change::Entry { hook, old: expected.to_vec() });
        true
    }
}

/// Forgets what was staged.
pub fn discard() {
    STAGED.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).clear();
}

/// The hooked functions that the game should have called by the time the player is in the world, but has not, by address.
pub fn never_called() -> Vec<usize> {
    let placed = PLACED.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    placed.iter().filter(|hook| hook.is_early && hook.calls.load(Ordering::Relaxed) == 0).map(|hook| hook.address).collect()
}

/// How often the game came by the hook at this address, if there is one.
pub(crate) fn calls_at(address: usize) -> Option<u32> {
    let placed = PLACED.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    placed.iter().find(|hook| hook.address == address).map(|hook| hook.calls.load(Ordering::Relaxed))
}

/// Whether a hook was placed at this address and nothing has come by yet, as when another program put its own over it. It is then forgotten, so
/// that [`never_called`] does not name it when it is placed anew.
pub(crate) fn take_unreached(address: usize) -> bool {
    let mut placed = PLACED.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    let there = placed.iter().position(|hook| hook.address == address && hook.calls.load(Ordering::Relaxed) == 0);
    there.map(|at| placed.remove(at)).is_some()
}

static PLACED: Mutex<Vec<&'static Entry>> = Mutex::new(Vec::new());

/// Places all that was staged, or nothing: on an error, what was placed is taken back.
///
/// # Safety
/// The game must not be running this code yet.
pub unsafe fn place_staged() -> Result<usize, String> {
    let changes = std::mem::take(&mut *STAGED.lock().unwrap_or_else(|poisoned| poisoned.into_inner()));
    for (index, change) in changes.iter().enumerate() {
        // SAFETY: the caller's; the bytes are compared again just before.
        let placed = unsafe {
            match change {
                Change::Patch { address, old, new } => replace(*address, old, new),
                Change::Entry { hook, old } => place_entry(hook, old),
            }
        };
        if let Err(problem) = placed {
            for change in &changes[..index] {
                // SAFETY: puts back what was there a moment ago.
                unsafe {
                    match change {
                        Change::Patch { address, old, .. } => write(*address, old),
                        Change::Entry { hook, old } => write(hook.address, &old[..JUMP]),
                    }?;
                }
            }
            return Err(problem);
        }
    }
    let hooks = changes.iter().filter_map(|change| if let Change::Entry { hook, .. } = change { Some(*hook) } else { None });
    PLACED.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).extend(hooks);
    Ok(changes.len())
}

/// Places a callback before a function when the game runs already and another program may have changed that function: whatever is there
/// now, their jump too, runs after the callback.
///
/// # Safety
/// `address` must be the start of a function, at a multiple of eight, so that no thread sees half of the jump.
pub(crate) unsafe fn place_late(address: usize, before: HookCallback, user: usize) -> Result<(), String> {
    // SAFETY: the caller's.
    unsafe { place_now(address, before, user, true) }
}

unsafe fn place_now(address: usize, before: HookCallback, user: usize, is_early: bool) -> Result<(), String> {
    let mut there = vec![0; 16];
    if !address.is_multiple_of(8) || !image::read(address, &mut there) {
        return Err(format!("the code at {address:#x} cannot be changed while the game runs"));
    }
    let hook = Box::leak(Box::new(Entry { address, before, user, calls: AtomicU32::new(0), is_early }));
    // SAFETY: the caller's.
    unsafe { place_entry(hook, &there) }?;
    PLACED.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).push(hook);
    Ok(())
}

/// Holds the game at a function until the mod is ready: until this is dropped, whatever became of the mod.
pub(crate) struct Gate(&'static Waiting);

struct Waiting {
    is_open: Mutex<bool>,
    opened: Condvar,
}

/// The longest that the game waits: it must start in the end.
const LONGEST_WAIT: Duration = Duration::from_secs(120);

impl Gate {
    /// # Safety
    /// As [`place_late`].
    pub(crate) unsafe fn place(address: usize) -> Result<Self, String> {
        let waiting: &'static Waiting = Box::leak(Box::new(Waiting { is_open: Mutex::new(false), opened: Condvar::new() }));
        // SAFETY: the caller's; `waiting` is there for good.
        unsafe { place_now(address, wait_at_gate, std::ptr::from_ref(waiting) as usize, false) }?;
        Ok(Self(waiting))
    }
}

impl Drop for Gate {
    fn drop(&mut self) {
        *self.0.is_open.lock().unwrap_or_else(|poisoned| poisoned.into_inner()) = true;
        self.0.opened.notify_all();
    }
}

unsafe extern "C" fn wait_at_gate(waiting: usize, _: *mut Regs) {
    // SAFETY: what `Gate::place` leaked.
    let waiting = unsafe { &*(waiting as *const Waiting) };
    let is_open = waiting.is_open.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    if *is_open {
        return;
    }
    log::info("the game waits until the new packs are in their place");
    drop(waiting.opened.wait_timeout_while(is_open, LONGEST_WAIT, |is_open| !*is_open));
}

unsafe fn replace(address: usize, old: &[u8], new: &[u8]) -> Result<(), String> {
    if !has(address, old) {
        return Err(format!("the code at {address:#x} changed meanwhile"));
    }
    unsafe { write(address, new) }
}

/// Writes code. Up to eight bytes within one aligned word change at once, so no thread sees half of them.
unsafe fn write(address: usize, bytes: &[u8]) -> Result<(), String> {
    let mut before = 0;
    // SAFETY: the pages hold the game's code; their protection is put back after.
    unsafe {
        if VirtualProtect(address as *const c_void, bytes.len(), PAGE_EXECUTE_READWRITE, &mut before) == 0 {
            return Err(format!("Windows does not let the code at {address:#x} be changed: {}", std::io::Error::last_os_error()));
        }
        let word = address & !7;
        if address + bytes.len() <= word + 8 {
            let mut whole = (word as *const [u8; 8]).read();
            whole[address - word..][..bytes.len()].copy_from_slice(bytes);
            (*(word as *const AtomicU64)).store(u64::from_ne_bytes(whole), Ordering::SeqCst);
        } else {
            std::ptr::copy_nonoverlapping(bytes.as_ptr(), address as *mut u8, bytes.len());
        }
        VirtualProtect(address as *const c_void, bytes.len(), before, &mut before);
        FlushInstructionCache(GetCurrentProcess(), address as *const c_void, bytes.len());
    }
    Ok(())
}

/// The instructions that a jump at `address` overwrites, made anew for `target`, and how many bytes they were.
fn moved(old: &[u8], address: usize, target: usize) -> Result<(Vec<u8>, usize), String> {
    let mut decoder = Decoder::with_ip(64, old, address as u64, DecoderOptions::NONE);
    let mut instructions: Vec<Instruction> = Vec::new();
    while decoder.position() < JUMP {
        if !decoder.can_decode() {
            return Err(format!("the code at {address:#x} is too short to hook"));
        }
        let instruction = decoder.decode();
        if instruction.is_invalid() {
            return Err(format!("the code at {address:#x} is not understood"));
        }
        instructions.push(instruction);
    }
    let block = InstructionBlock::new(&instructions, target as u64);
    let code = BlockEncoder::encode(64, block, BlockEncoderOptions::NONE).map_err(|error| error.to_string())?.code_buffer;
    Ok((code, decoder.position()))
}

fn far_jump(target: usize) -> Vec<u8> {
    let mut code = vec![0xFF, 0x25, 0, 0, 0, 0];
    code.extend((target as u64).to_le_bytes());
    code
}

/// Code that saves every register as [`Regs`], calls `call(user, regs)`, puts them back, and goes on at `next`.
fn stub(call: usize, user: usize, next: usize) -> Vec<u8> {
    let vector = |code: &mut Vec<u8>, opcode: u8| {
        for index in 0..16u8 {
            if index >= 8 {
                code.push(0x44);
            }
            code.extend([0x0F, opcode, 0x84 | (index & 7) << 3, 0x24]);
            code.extend((u32::from(index) * 16).to_le_bytes());
        }
    };
    let mut code = vec![0x9C, 0x50, 0x51, 0x52, 0x41, 0x50, 0x41, 0x51, 0x41, 0x52, 0x41, 0x53, 0x53, 0x56, 0x57, 0x55]; // pushfq; rax rcx rdx r8-r11 rbx rsi rdi rbp
    code.extend([0x41, 0x54, 0x41, 0x55, 0x41, 0x56, 0x41, 0x57]); // r12-r15
    code.extend([0x48, 0x8D, 0x84, 0x24, 0x80, 0, 0, 0, 0x50]); // lea rax, [rsp+80h]; push rax: rsp as it was
    code.extend([0x48, 0x81, 0xEC, 0, 1, 0, 0]); // sub rsp, 100h
    vector(&mut code, 0x11); // movups [rsp+n], xmm
    code.extend([0x48, 0x89, 0xE5, 0x48, 0x89, 0xE2, 0x48, 0xB9]); // mov rbp, rsp; mov rdx, rsp; mov rcx, user
    code.extend((user as u64).to_le_bytes());
    code.extend([0x48, 0x83, 0xE4, 0xF0, 0x48, 0x83, 0xEC, 0x20, 0x48, 0xB8]); // and rsp, -16; sub rsp, 20h; mov rax, call
    code.extend((call as u64).to_le_bytes());
    code.extend([0xFF, 0xD0, 0x48, 0x89, 0xEC]); // call rax; mov rsp, rbp
    vector(&mut code, 0x10); // movups xmm, [rsp+n]
    code.extend([0x48, 0x81, 0xC4, 8, 1, 0, 0]); // add rsp, 108h
    code.extend([0x41, 0x5F, 0x41, 0x5E, 0x41, 0x5D, 0x41, 0x5C, 0x5D, 0x5F, 0x5E, 0x5B]);
    code.extend([0x41, 0x5B, 0x41, 0x5A, 0x41, 0x59, 0x41, 0x58, 0x5A, 0x59, 0x58, 0x9D]); // all back; popfq
    code.extend(far_jump(next));
    code
}

unsafe extern "C" fn called(hook: usize, regs: *mut Regs) {
    // SAFETY: `place_entry` put a leaked entry's address in the stub; the stub made the registers.
    unsafe {
        let hook = &*(hook as *const Entry);
        hook.calls.fetch_add(1, Ordering::Relaxed);
        (hook.before)(hook.user, regs);
    }
}

unsafe fn place_entry(hook: &'static Entry, old: &[u8]) -> Result<(), String> {
    if !has(hook.address, old) {
        return Err(format!("the code at {:#x} changed meanwhile", hook.address));
    }
    let room = near(hook.address, 0x1000).ok_or("no free memory near the game")?;
    let (mut code, length) = moved(old, hook.address, room)?;
    code.extend(far_jump(hook.address + length));
    let start = room + code.len().next_multiple_of(16);
    code.resize(start - room, 0xCC);
    code.extend(stub(called as *const () as usize, std::ptr::from_ref(hook) as usize, room));
    // SAFETY: the room is ours, and larger than this; the jump reaches it, as `near` made sure.
    unsafe {
        std::ptr::copy_nonoverlapping(code.as_ptr(), room as *mut u8, code.len());
        let mut before = 0;
        if VirtualProtect(room as *const c_void, code.len(), PAGE_EXECUTE_READ, &mut before) == 0 {
            return Err(format!("the hook cannot be made to run: {}", std::io::Error::last_os_error()));
        }
        FlushInstructionCache(GetCurrentProcess(), room as *const c_void, code.len());
        let mut jump = [0xE9, 0, 0, 0, 0];
        let distance = i32::try_from(start as i64 - (hook.address + JUMP) as i64).map_err(|_| "the hook is too far away")?;
        jump[1..].copy_from_slice(&distance.to_le_bytes());
        write(hook.address, &jump)
    }
}

/// New memory that a jump from `address` can reach.
fn near(address: usize, size: usize) -> Option<usize> {
    const STEP: usize = 0x1_0000;
    const REACH: usize = 0x7000_0000;
    let allocate = |at: usize| {
        // SAFETY: Windows gives this memory only if nothing is there.
        let room = unsafe { VirtualAlloc(at as *const c_void, size, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE) } as usize;
        (room != 0).then_some(room)
    };
    let free = |at: usize| {
        // SAFETY: plain data, filled in by Windows.
        let mut info: MEMORY_BASIC_INFORMATION = unsafe { std::mem::zeroed() };
        let known = unsafe { VirtualQuery(at as *const c_void, &mut info, size_of::<MEMORY_BASIC_INFORMATION>()) } != 0;
        known.then_some((info.State == MEM_FREE, info.AllocationBase as usize, info.BaseAddress as usize + info.RegionSize))
    };
    let mut at = address & !(STEP - 1);
    while let Some(lower) = at.checked_sub(STEP).filter(|lower| *lower > address.saturating_sub(REACH).max(STEP)) {
        let (is_free, start, _) = free(lower)?;
        if is_free && let Some(room) = allocate(lower) {
            return Some(room);
        }
        at = if is_free { lower } else { start.min(lower) & !(STEP - 1) };
    }
    let mut at = address.next_multiple_of(STEP);
    while at < address + REACH {
        let (is_free, _, end) = free(at)?;
        if is_free && let Some(room) = allocate(at) {
            return Some(room);
        }
        at = if is_free { at + STEP } else { end.next_multiple_of(STEP) };
    }
    None
}

/// The game's natives, by the 64-bit number each has. Only on the script thread.
#[derive(Clone, Copy)]
pub struct Natives;

impl Natives {
    /// Calls a native that gives `N` values of eight bytes, at most 16; `None` if the game has none by that number.
    ///
    /// # Safety
    /// On the script thread; the arguments must be what the native takes.
    pub unsafe fn call<const N: usize>(&self, native: u64, arguments: &[u64]) -> Option<[u64; N]> {
        const { assert!(N <= 16) };
        // SAFETY: the caller's.
        let results = unsafe { vicehook::call(native, arguments) }?;
        // SAFETY: ViceHook's results are 16 values, there until its next call.
        Some(unsafe { results.cast::<[u64; N]>().read() })
    }

    /// Calls a native that gives nothing. Whether the game has it.
    ///
    /// # Safety
    /// As [`Self::call`].
    pub unsafe fn call_void(&self, native: u64, arguments: &[u64]) -> bool {
        let grow = |native, values: &[u64]| {
            // SAFETY: the script thread, as the caller says; the values are those that this native takes.
            unsafe { vicehook::call(native, values) };
        };
        if plants::takes(native, arguments, grow) {
            return true;
        }
        if emptied::takes(native, arguments) {
            return true;
        }
        after_load::note(native, arguments);
        // SAFETY: the caller's.
        unsafe { vicehook::call(native, arguments) }.is_some()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    static ONE_AT_A_TIME: Mutex<()> = Mutex::new(());

    /// A function `(a, b) -> a + b` in memory of its own, with a start like the game's functions have.
    fn adder() -> (usize, Vec<u8>) {
        let start = [0x41, 0x57, 0x56, 0x48, 0x83, 0xEC, 0x20]; // push r15; push rsi; sub rsp, 20h
        let rest = [0x48, 0x8D, 0x04, 0x11, 0x48, 0x83, 0xC4, 0x20, 0x5E, 0x41, 0x5F, 0xC3]; // lea rax, [rcx+rdx]; back; ret
        let room = near(called as *const () as usize, 0x1000).unwrap();
        let code = [&start[..], &rest[..]].concat();
        unsafe {
            std::ptr::copy_nonoverlapping(code.as_ptr(), room as *mut u8, code.len());
            let mut before = 0;
            assert_ne!(VirtualProtect(room as *const c_void, 0x1000, PAGE_EXECUTE_READ, &mut before), 0);
        }
        (room, start.to_vec())
    }

    fn run(function: usize, a: u64, b: u64) -> u64 {
        let function: extern "win64" fn(u64, u64) -> u64 = unsafe { std::mem::transmute(function) };
        function(a, b)
    }

    unsafe extern "C" fn double_the_first(user: usize, regs: *mut Regs) {
        unsafe {
            assert_eq!((*regs).rsp, std::ptr::from_ref(&(*regs).ret) as u64);
            (*regs).rcx = (*regs).rcx * 2 + user as u64;
        }
    }

    #[test]
    fn a_callback_sees_and_changes_the_arguments() {
        let _alone = ONE_AT_A_TIME.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let (function, start) = adder();
        assert_eq!(run(function, 3, 4), 7);
        unsafe {
            assert!(Hooks.stage_entry(function, &start, Some(double_the_first), None, 100, None));
            assert_eq!(run(function, 3, 4), 7, "staged is not placed");
            assert_eq!(place_staged(), Ok(1));
        }
        assert!(never_called().contains(&function));
        assert!(!take_unreached(function + 1));
        assert_eq!(run(function, 3, 4), 110);
        assert!(!never_called().contains(&function));
        assert_eq!(calls_at(function), Some(1));
        run(function, 3, 4);
        assert_eq!((calls_at(function), calls_at(function + 1)), (Some(2), None));
        assert!(!take_unreached(function), "it was reached");
    }

    #[test]
    fn one_wrong_byte_and_nothing_is_changed() {
        let _alone = ONE_AT_A_TIME.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let (function, mut start) = adder();
        start[6] ^= 1;
        unsafe {
            assert!(!Hooks.stage_entry(function, &start, Some(double_the_first), None, 0, None));
            assert!(!Hooks.stage_patch(function, &[0x90], &[0xC3]));
            assert_eq!(place_staged(), Ok(0));
        }
        assert_eq!(run(function, 3, 4), 7);
    }

    #[test]
    fn a_patch_is_placed_and_is_fine_when_it_is_there_already() {
        let _alone = ONE_AT_A_TIME.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let (function, start) = adder();
        let return_one = [0xB8, 1, 0, 0, 0, 0xC3];
        unsafe {
            assert!(Hooks.stage_patch(function, &start[..6], &return_one));
            assert_eq!(place_staged(), Ok(1));
            assert_eq!(run(function, 3, 4), 1);
            assert!(Hooks.stage_patch(function, &start[..6], &return_one));
            assert_eq!(place_staged(), Ok(0));
        }
    }

    #[test]
    fn a_late_callback_goes_before_the_change_of_another() {
        let _alone = ONE_AT_A_TIME.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let ((near, start), (far, _), (theirs, _)) = (adder(), adder(), adder());
        unsafe {
            assert!(Hooks.stage_entry(near, &start, Some(double_the_first), None, 100, None));
            assert_eq!(place_staged(), Ok(1));
            assert_eq!(place_late(near, double_the_first, 1), Ok(()));
            assert_eq!(run(near, 3, 4), 118, "a jump of five bytes");
            write(far, &far_jump(theirs)).unwrap();
            assert_eq!(place_late(far, double_the_first, 1), Ok(()));
            assert_eq!(run(far, 3, 4), 11, "a jump to anywhere");
            assert!(place_late(far + 1, double_the_first, 0).is_err());
        }
    }

    #[test]
    fn a_function_waits_at_a_gate_until_it_opens() {
        let _alone = ONE_AT_A_TIME.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let (function, _) = adder();
        let gate = unsafe { Gate::place(function) }.unwrap();
        let game = std::thread::spawn(move || run(function, 3, 4));
        std::thread::sleep(Duration::from_millis(60));
        assert!(!game.is_finished());
        drop(gate);
        assert_eq!(game.join().unwrap(), 7);
        assert_eq!(run(function, 5, 4), 9, "it stays open");
        assert!(!never_called().contains(&function));
    }

    #[test]
    fn another_mods_jump_stays() {
        let _alone = ONE_AT_A_TIME.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let (function, start) = adder();
        unsafe {
            assert!(Hooks.stage_entry(function, &start, Some(double_the_first), None, 100, None)); // theirs
            place_staged().unwrap();
            assert!(Hooks.stage_entry(function, &start, Some(double_the_first), None, 0, None));
            place_staged().unwrap();
        }
        assert_eq!(run(function, 3, 4), (3 * 2) * 2 + 100 + 4);
    }

    #[test]
    fn the_larger_number_of_models_counts() {
        let own = near(called as *const () as usize, 0x1000).unwrap();
        unsafe { std::ptr::copy_nonoverlapping([0x48, 0x83, 0xEC, 0x28, 0x90, 0x90, 0x90, 0x90, 0x90, 0x48, 0x83, 0xC4, 0x28, 0xC3].as_ptr(), own as *mut u8, 14) };
        unsafe { write(own + 4, &call_for_models(own + 4, None).unwrap()).unwrap() };
        let mut before = 0;
        assert_ne!(unsafe { VirtualProtect(own as *const c_void, 0x1000, PAGE_EXECUTE_READ, &mut before) }, 0);
        assert!(no_room_for_models());
        assert_eq!(run(own, 0, 0) as u32, MODELS);
        assert!(MODELS_ASKED.swap(false, Ordering::Relaxed));
        for (theirs, both) in [(200_000u32, MODELS), (400_000, 400_000)] {
            let code = near(called as *const () as usize, 0x1000).unwrap();
            unsafe {
                // At 0 a function that gives their number, at 32 `sub rsp, 28h; call 0; add rsp, 28h; ret`.
                let number = [&[0xB8][..], &theirs.to_le_bytes(), &[0xC3]].concat();
                std::ptr::copy_nonoverlapping(number.as_ptr(), code as *mut u8, number.len());
                let caller = [&[0x48, 0x83, 0xEC, 0x28, 0xE8][..], &(-41i32).to_le_bytes(), &[0x48, 0x83, 0xC4, 0x28, 0xC3]].concat();
                std::ptr::copy_nonoverlapping(caller.as_ptr(), (code + 32) as *mut u8, caller.len());
                let mut before = 0;
                assert_ne!(VirtualProtect(code as *const c_void, 0x1000, PAGE_EXECUTE_READ, &mut before), 0);
                assert_eq!(run(code + 32, 0, 0) as u32, theirs);
                let new = with_theirs(code + 36, &caller[4..9]).unwrap();
                write(code + 36, &new).unwrap();
            }
            assert!(no_room_for_models());
            assert_eq!(run(code + 32, 0, 0) as u32, both);
            assert!(MODELS_ASKED.swap(false, Ordering::Relaxed));
        }
        assert_eq!(with_theirs(0, &[0xB8, 0, 0, 0x10, 0]), Some(vec![0xB8, 0, 0, 0x10, 0]));
        assert_eq!(with_theirs(0, &[0xB8, 1, 0, 0, 0]), Some([&[0xB8][..], &MODELS.to_le_bytes()].concat()));
        assert_eq!(with_theirs(0, &[0x90; 5]), None);
    }

    #[test]
    fn if_one_fails_the_others_are_taken_back() {
        let _alone = ONE_AT_A_TIME.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let ((first, start), (second, _)) = (adder(), adder());
        unsafe {
            assert!(Hooks.stage_entry(first, &start, Some(double_the_first), None, 0, None));
            assert!(Hooks.stage_patch(second, &start[..1], &[0x90]));
            write(second, &[0x40]).unwrap(); // someone else's change in between
            assert!(place_staged().is_err());
        }
        assert_eq!(run(first, 3, 4), 7);
    }

    #[test]
    fn code_that_points_beside_itself_still_does_when_moved() {
        let call = [0xE8, 0xE4, 0x39, 0xE5, 0x02]; // the game's, at 0x227b557
        let (code, length) = moved(&call, 0x1_4227_B557, 0x1_3000_0000).unwrap();
        assert_eq!(length, 5);
        let distance = i32::from_le_bytes(code[1..5].try_into().unwrap());
        assert_eq!(0x1_3000_0005 + i64::from(distance), 0x1_4227_B557 + 5 + 0x02E5_39E4);
    }

    #[test]
    fn hooks_that_are_not_made_here_are_refused() {
        let (function, start) = adder();
        let gate = AtomicU64::new(1);
        unsafe {
            assert!(!Hooks.stage_entry(function, &start, Some(double_the_first), Some(double_the_first), 0, None));
            assert!(!Hooks.stage_entry(function, &start, Some(double_the_first), None, 0, Some(&gate)));
            assert!(!Hooks.stage_entry(function, &start, None, None, 0, None));
        }
    }

    #[test]
    fn room_for_more_models_than_upstream_makes() {
        assert_eq!(more_models(&[0xB8, 0x40, 0x0D, 0x03, 0]), Some([0xB8, 0xE0, 0x93, 0x04, 0]));
        assert_eq!(more_models(&[0xB8, 1, 0, 0, 0, 0xC3]), None);
        let upstream = include_str!("../../../../mod/loader-mod/src/lib.rs");
        assert!(upstream.contains("const MODEL_LIMIT: u32 = 200_000;"), "upstream makes room for another number now");
    }
}
