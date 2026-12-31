//! The VISE plugin path: for builds whose host is VISE itself.
//!
//! LMB, VODKA and VIctory run real ViceHook, and there [`vicehook`]'s way works: the mod's script is
//! run from the game's own scripts, frame by frame. A build that runs VISE has VISE's copy of the
//! ViceHook exports instead, and on some of them — Tequila's native renderer among them — a script
//! that `scriptRegister` hands in is never run at all: the bridge takes it, and no frame ever calls
//! it. Nothing of the mod is left to hang anything on.
//!
//! A VISE plugin's own tick does run there, on the same script thread. So when the VISE host loads
//! this library as a plugin (`vise_plugin_init`), that tick drives [`crate::runtime`]'s frame
//! instead, and natives go through the host's `invoke_native` rather than the bridge's exports,
//! which refuse anybody but the bridge's own scripts. Builds without VISE notice nothing of this:
//! nothing of it is used until the host calls `vise_plugin_init`.
//!
//! Only what the mod needs is declared of the host's table, and only as far as it needs: a host
//! that cannot give it that (too small a table, or too old an ABI) is told so, and the mod falls
//! back to ViceHook's way.

use std::ffi::c_void;
use std::sync::OnceLock;
use std::sync::atomic::{AtomicBool, Ordering};

use crate::runtime;

/// `vise_status_t`. The host's own numbers; `OK` is all that matters to a caller.
const OK: u32 = 0;
const INVALID_ARG: u32 = 1;
const ABI_MISMATCH: u32 = 2;
const INTERNAL: u32 = 8;

/// `register_tick` and `invoke_native` came with the ABI's first revision.
const NEEDED_MINOR: u16 = 1;

/// `vise_str_view_t`: what it says, and borrowed only for the call unless a host says more.
#[repr(C)]
pub struct StrView {
    data: *const u8,
    len: usize,
}

/// `vise_handle_t`.
#[repr(C)]
pub struct Handle {
    id: u32,
    generation: u32,
}

/// `vise_plugin_info_v1`.
#[repr(C)]
pub struct PluginInfo {
    size: u32,
    abi_major: u16,
    abi_minor: u16,
    name: StrView,
    version: StrView,
    author: StrView,
}

/// `vise_native_ctx_v1`: as many argument and return slots as the host gives.
#[repr(C)]
pub struct NativeCall {
    size: u32,
    arg_count: u32,
    return_count: u32,
    flags: u32,
    args: [u64; 32],
    returns: [u64; 4],
}

pub type TickFn = unsafe extern "C" fn(*mut c_void, f64);
pub type LogFn = unsafe extern "C" fn(*mut c_void, u32, StrView);
pub type RegisterTickFn = unsafe extern "C" fn(*mut c_void, TickFn, *mut c_void, *mut Handle) -> u32;

/// `vise_host_api_v1`, as far as this path reads it. The host's own table may be longer; `size`
/// says which of these are there. Its `ctx` is kept as a number, as a pointer in a static would
/// not be [`Sync`].
#[repr(C)]
pub struct HostApi {
    size: u32,
    abi_major: u16,
    abi_minor: u16,
    ctx: usize,
    log: LogFn,
    register_tick: RegisterTickFn,
    unregister_tick: unsafe extern "C" fn(*mut c_void, Handle) -> u32,
    query_capability: unsafe extern "C" fn(*mut c_void, StrView, *mut i32) -> u32,
    register_ui: unsafe extern "C" fn(*mut c_void, StrView, unsafe extern "C" fn(*mut c_void), *mut c_void, *mut Handle) -> u32,
    unregister_ui: unsafe extern "C" fn(*mut c_void, Handle) -> u32,
    invoke_native: unsafe extern "C" fn(*mut c_void, u64, *mut NativeCall) -> u32,
}

static HOST: OnceLock<&'static HostApi> = OnceLock::new();
static CLAIMED: AtomicBool = AtomicBool::new(false);

/// Whether the VISE host has taken this mod as a plugin. Once true it stays true: the host does
/// not let go of a plugin while the game runs.
pub fn claimed() -> bool {
    CLAIMED.load(Ordering::Relaxed)
}

/// Calls a native, as [`crate::vicehook::call`] would: `None` when the host will not call it. The
/// values are copied out, so they stay good whatever the caller does next. A host gives only four
/// of them; what a native does not give is zero, as ViceHook's own way leaves its buffer.
pub fn call<const N: usize>(native: u64, arguments: &[u64]) -> Option<[u64; N]> {
    const { assert!(N <= 16) };
    let host = HOST.get()?;
    if arguments.len() > host_args_max() {
        return None;
    }
    let mut call = NativeCall {
        size: std::mem::size_of::<NativeCall>() as u32,
        arg_count: arguments.len() as u32,
        return_count: 0,
        flags: 0,
        args: [0; 32],
        returns: [0; 4],
    };
    call.args[..arguments.len()].copy_from_slice(arguments);
    // SAFETY: the host's table, on the script thread, with the values the caller says the native takes.
    let ctx = host.ctx as *mut c_void;
    if unsafe { (host.invoke_native)(ctx, native, &mut call) } != OK {
        return None;
    }
    let mut out = [0u64; N];
    let have = call.return_count.min(4) as usize;
    let there = have.min(N);
    out[..there].copy_from_slice(&call.returns[..there]);
    Some(out)
}

fn host_args_max() -> usize {
    32
}

/// The tick that the host runs every frame, on the game's script thread.
unsafe extern "C" fn tick(_user: *mut c_void, _seconds: f64) {
    runtime::vise_frame();
}

/// `VISE_PLUGIN_ENTRY`. The host calls this once, with its table, while the game is being set up.
///
/// # Safety
/// The host's: a table that lives as long as the game does, and calls into it only from the threads
/// it documents.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vise_plugin_init(host: *const HostApi, info: *mut PluginInfo) -> u32 {
    let Some(host) = (unsafe { host.as_ref() }) else {
        return INVALID_ARG;
    };
    let Some(info) = (unsafe { info.as_mut() }) else {
        return INVALID_ARG;
    };
    if host.size < std::mem::size_of::<HostApi>() as u32 || host.abi_major != 1 || host.abi_minor < NEEDED_MINOR {
        return ABI_MISMATCH;
    }
    const NAME: &[u8] = b"VI Interiors";
    const VERSION: &[u8] = b"0.7.1";
    const AUTHOR: &[u8] = b"PhialsBasement, CrumbleCode";
    *info = PluginInfo {
        size: std::mem::size_of::<PluginInfo>() as u32,
        abi_major: 1,
        abi_minor: NEEDED_MINOR,
        name: StrView { data: NAME.as_ptr(), len: NAME.len() },
        version: StrView { data: VERSION.as_ptr(), len: VERSION.len() },
        author: StrView { data: AUTHOR.as_ptr(), len: AUTHOR.len() },
    };
    if HOST.set(unsafe { &*(host as *const HostApi) }).is_err() {
        // A second host in one process: the first one keeps the mod.
        return INTERNAL;
    }
    // SAFETY: the host's table, as its `register_tick` documents.
    let mut tick_handle = Handle { id: 0, generation: 0 };
    if unsafe { (host.register_tick)(host.ctx as *mut c_void, tick, std::ptr::null_mut(), &mut tick_handle) } != OK {
        // The host keeps the table it gave; nothing of this path is used without `claimed`, which
        // stays false, so the mod falls back to ViceHook's way.
        return INTERNAL;
    }
    CLAIMED.store(true, Ordering::Release);
    OK
}
