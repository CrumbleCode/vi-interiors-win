//! Lets the game load the packs out of the mod's own `pack` folder, so nothing has to be put in the game's folder.
//!
//! To the game a pack is in `G:/pack/NAME`, and it must stay so: only for paths that start with `G:` does it use its DirectStorage
//! device, without which what it streams is garbage. All its devices have one function make a Windows path of a path, just before they
//! open the file. There, a path in a pack that the mod has becomes the path in the mod's folder. A pack that is only in the game's
//! folder loads from there, as on Linux.

use std::cell::RefCell;
use std::ffi::{CStr, CString, c_char};
use std::path::Path;
use std::sync::OnceLock;

use crate::hooks::{HookCallback, Hooks, Regs};
use crate::made;
use crate::{NOT_THIS_GAME, log};

/// The game's function that makes a Windows path: `(wide path out, path)`, the path in UTF-8.
const WINDOWS_PATH: usize = 0x113_48F0;
const WINDOWS_PATH_BYTES: [u8; 9] = [0x56, 0x57, 0x48, 0x81, 0xEC, 0x38, 0x01, 0, 0];
const GAME_FOLDER: &str = "G:/pack/";
/// It copies at most 255 bytes, without a word about the rest.
const LONGEST_PATH: usize = 255;

static PACKS: OnceLock<Packs> = OnceLock::new();

/// Upstream's, in loader-mod: where the game reads its pack list, and its function that adds one, `(manager, path, type, 0, 0, 0)`.
const READ_PACK_LIST: usize = 0x1E1_9350;
const ADD_PACK: usize = 0x275_9E60;
type AddPack = unsafe extern "win64" fn(u64, *const c_char, i32, usize, usize, usize) -> u8;

/// The packs without an interior, which upstream's list does not have, and what else runs there.
struct Shared {
    title_base: usize,
    paths: Vec<CString>,
    then: OnceLock<(HookCallback, usize)>,
}

static SHARED: OnceLock<Shared> = OnceLock::new();

/// What to run before the function at this address in place of `before`: where the game reads its pack list, the shared packs are added first.
pub fn with_shared(address: usize, before: HookCallback, user: usize) -> (HookCallback, usize) {
    match SHARED.get() {
        Some(shared) if address == shared.title_base + READ_PACK_LIST && shared.then.set((before, user)).is_ok() => (add_shared, 0),
        _ => (before, user),
    }
}

/// Runs before the game reads its pack list, on the game's own thread.
unsafe extern "C" fn add_shared(_user: usize, regs: *mut Regs) {
    let Some(shared) = SHARED.get() else { return };
    // SAFETY: the signature of the title function at this address in 1.0.2.1: `stage` compared the build's bytes.
    let add_pack: AddPack = unsafe { std::mem::transmute(shared.title_base + ADD_PACK) };
    for path in &shared.paths {
        // SAFETY: rcx is the pack manager the hooked function was called with; the path outlives the call.
        let added = unsafe { add_pack((*regs).rcx, path.as_ptr(), 0, 0, 0, 0) } != 0;
        log::info(&format!("shared pack {}: {}", path.to_string_lossy(), if added { "added" } else { "not added, or already" }));
    }
    if let Some((then, user)) = shared.then.get() {
        // SAFETY: what upstream staged for this place, with the same registers.
        unsafe { then(*user, regs) };
    }
}

struct Packs {
    /// The mod's `pack` folder, with a slash at the end.
    folder: String,
    names: Vec<String>,
}

impl Packs {
    /// The path of a file in one of the mod's packs, from the game's path of it.
    fn path(&self, asked: &str) -> Option<String> {
        let start = asked.get(..GAME_FOLDER.len())?;
        if !start.replace('\\', "/").eq_ignore_ascii_case(GAME_FOLDER) {
            return None;
        }
        let rest = &asked[GAME_FOLDER.len()..];
        let name = rest.split(['/', '\\']).next()?;
        self.names.iter().any(|own| own.eq_ignore_ascii_case(name)).then(|| format!("{}{rest}", self.folder))
    }
}

/// The length of the longest path of a file below a folder, from there.
fn longest(folder: &Path) -> usize {
    let entries = std::fs::read_dir(folder).into_iter().flatten().flatten();
    entries.map(|entry| entry.file_name().to_string_lossy().len() + if entry.path().is_dir() { 1 + longest(&entry.path()) } else { 0 }).max().unwrap_or(0)
}

/// The packs in a folder, if there are any.
fn read(folder: &Path) -> Result<Option<Packs>, String> {
    let entries = std::fs::read_dir(folder).into_iter().flatten().flatten().filter(|entry| entry.path().join("setup2.xml").is_file());
    let names: Vec<String> = entries.map(|entry| entry.file_name().to_string_lossy().into_owned()).collect();
    if names.is_empty() {
        return Ok(None);
    }
    let folder_name = format!("{}/", folder.display()).replace('\\', "/");
    let length = folder_name.len() + longest(folder);
    if length > LONGEST_PATH {
        return Err(format!("{folder_name} is {} characters too long for the game: put the build in a folder with a shorter path", length - LONGEST_PATH));
    }
    Ok(Some(Packs { folder: folder_name, names }))
}

/// Runs before the game makes a Windows path.
unsafe extern "C" fn find_file(_user: usize, regs: *mut Regs) {
    thread_local!(static PATH: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) });
    // SAFETY: rdx is the function's second argument, a text that ends in zero. It is read before this thread comes here again, so
    // the path that takes its place lives long enough.
    unsafe {
        let asked = (*regs).rdx as *const c_char;
        if asked.is_null() {
            return;
        }
        let path = CStr::from_ptr(asked).to_str().ok().and_then(|asked| PACKS.get()?.path(asked));
        if let Some(path) = path {
            PATH.with_borrow_mut(|kept| {
                *kept = path.into_bytes();
                kept.push(0);
                (*regs).rdx = kept.as_ptr() as u64;
            });
        }
    }
}

/// Stages the hook, if the mod has packs of its own.
pub fn stage(title_base: usize, mod_dir: &str) -> Result<(), String> {
    let Some(packs) = read(&Path::new(mod_dir).join("pack"))? else {
        log::info("no packs in the mod's own folder: they are taken from the game's");
        return Ok(());
    };
    log::info(&format!("{} packs in the mod's own folder", packs.names.len()));
    let paths: Vec<CString> = packs.names.iter().filter(|name| name.starts_with(made::SHARED)).filter_map(|name| CString::new(format!("{GAME_FOLDER}{name}")).ok()).collect();
    if !paths.is_empty() {
        let _ = SHARED.set(Shared { title_base, paths, then: OnceLock::new() });
    }
    let _ = PACKS.set(packs);
    // SAFETY: whole instructions of build 1.0.2.1, compared before anything is written.
    let staged = unsafe { Hooks.stage_entry(title_base + WINDOWS_PATH, &WINDOWS_PATH_BYTES, Some(find_file), None, 0, None) };
    staged.then_some(()).ok_or_else(|| NOT_THIS_GAME.into())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn folder(name: &str) -> std::path::PathBuf {
        let folder = std::env::temp_dir().join(format!("vi-interiors-{}-{name}", std::process::id()));
        let _ = std::fs::remove_dir_all(&folder);
        std::fs::create_dir_all(folder.join("int_house/levels")).unwrap();
        std::fs::create_dir_all(folder.join("empty")).unwrap();
        std::fs::write(folder.join("int_house/setup2.xml"), "").unwrap();
        folder
    }

    #[test]
    fn a_folder_with_a_setup_file_is_a_pack() {
        let folder = folder("packs");
        let packs = read(&folder).unwrap().unwrap();
        assert_eq!(packs.names, ["int_house"]);
        let path = packs.path("G:/pack/int_house/setup2.xml").unwrap();
        assert!(Path::new(&path).is_file(), "{path}");
        std::fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn only_what_is_in_the_mods_packs_gets_another_path() {
        let packs = Packs { folder: "D:/mods/pack/".into(), names: vec!["int_a".into()] };
        assert_eq!(packs.path("G:/pack/int_a/levels/b.rpf").as_deref(), Some("D:/mods/pack/int_a/levels/b.rpf"));
        assert_eq!(packs.path(r"g:\pack\INT_A\b").as_deref(), Some(r"D:/mods/pack/INT_A\b"));
        assert_eq!(packs.path("G:/pack/int_a").as_deref(), Some("D:/mods/pack/int_a"));
        for other in ["G:/pack/int_ab/x", "G:/pack/story000/story000.rpf", "G:/pack/", "G:/packs.rpf", "common:/data/x", "", "é"] {
            assert_eq!(packs.path(other), None, "{other}");
        }
    }

    #[test]
    fn a_path_the_game_would_cut_off_is_told() {
        let folder = folder("long");
        let fits = LONGEST_PATH - format!("{}/int_house/levels/", folder.display()).len();
        let file = |length: usize| folder.join("int_house/levels").join("x".repeat(length));
        std::fs::write(file(fits), "").unwrap();
        assert!(read(&folder).is_ok());
        std::fs::write(file(fits + 1), "").unwrap();
        assert!(read(&folder).err().unwrap().contains(" 1 characters too long"));
        std::fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn no_folder_is_no_packs() {
        assert!(read(Path::new("not there")).unwrap().is_none());
    }

    #[test]
    fn the_hook_changes_the_path_the_game_reads() {
        let _ = PACKS.set(Packs { folder: "D:/mods/".into(), names: vec!["int_test".into()] });
        let (ours, stock) = (c"G:/pack/int_test/a", c"G:/pack/story000/a");
        let mut regs = Regs { rdx: ours.as_ptr() as u64, ..Regs::default() };
        unsafe {
            find_file(0, &mut regs);
            assert_eq!(CStr::from_ptr(regs.rdx as *const c_char).to_str(), Ok("D:/mods/int_test/a"));
            regs.rdx = stock.as_ptr() as u64;
            find_file(0, &mut regs);
            assert_eq!(regs.rdx, stock.as_ptr() as u64);
            regs.rdx = 0;
            find_file(0, &mut regs);
        }
    }

    #[test]
    fn upstream_adds_packs_at_the_same_place() {
        let upstream = include_str!("../../../../mod/loader-mod/src/lib.rs");
        assert!(upstream.contains("const READ_PACK_LIST: usize = 0x1E1_9350;") && upstream.contains("const ADD_PACK: usize = 0x275_9E60;"));
        assert!(upstream.contains("const PACK_FOLDER: i32 = 0;"));
    }
}
