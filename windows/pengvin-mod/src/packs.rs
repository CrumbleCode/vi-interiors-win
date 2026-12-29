//! Lets the game load the packs out of the mod's own `pack` folder, so nothing has to be put in the game's folder.
//!
//! To the game a pack is in `G:/pack/NAME`, and it must stay so: only for paths that start with `G:` does it use its DirectStorage
//! device, without which what it streams is garbage. All its devices have one function make a Windows path of a path, just before they
//! open the file. There, a path in a pack that the mod has becomes the path in the mod's folder. A pack that is only in the game's
//! folder loads from there, as on Linux.
//!
//! The game has room for some 215 packs beside its own, and stops while it loads when there are more. So those that the mod made are given to
//! it in bundles: one pack that lists the files of ten. A bundle is three small files, made at every start; its archives are where they were.

use std::cell::RefCell;
use std::collections::HashMap;
use std::ffi::{CStr, CString, c_char};
use std::path::Path;
use std::sync::{Once, OnceLock};

use windows_sys::Win32::System::LibraryLoader::GetModuleHandleA;

use crate::hooks::{self, HookCallback, Hooks, Regs};
use crate::{NOT_THIS_GAME, log, made};

/// The game's function that makes a Windows path: `(wide path out, path)`, the path in UTF-8.
const WINDOWS_PATH: usize = 0x113_48F0;
const WINDOWS_PATH_BYTES: [u8; 9] = [0x56, 0x57, 0x48, 0x81, 0xEC, 0x38, 0x01, 0, 0];
const GAME_FOLDER: &str = "G:/pack/";
/// It copies at most 255 bytes, without a word about the rest.
const LONGEST_PATH: usize = 255;

static PACKS: OnceLock<Packs> = OnceLock::new();

/// In the mod's folder.
const BUNDLES: &str = "bundles";
/// What the names of the bundles begin with, and how many packs are in one.
const BUNDLE: &str = "vi_bundle_";
const IN_ONE: usize = 10;

/// Upstream's, in loader-mod: where the game reads its pack list, and its function that adds one, `(manager, path, type, 0, 0, 0)`.
const READ_PACK_LIST: usize = 0x1E1_9350;
const ADD_PACK: usize = 0x275_9E60;
type AddPack = unsafe extern "win64" fn(u64, *const c_char, i32, usize, usize, usize) -> u8;

/// The bundles to add before upstream adds its packs, and what upstream runs there.
struct ToAdd {
    title_base: usize,
    paths: Vec<CString>,
    /// Whether the game's paths are changed only then: see [`tequila_native`].
    late: bool,
    then: OnceLock<(HookCallback, usize)>,
}

static TO_ADD: OnceLock<ToAdd> = OnceLock::new();

/// What to run before the function at this address in place of `before`: where the game reads its pack list, the bundles are added first.
pub fn with_bundles(address: usize, before: HookCallback, user: usize) -> (HookCallback, usize) {
    match TO_ADD.get() {
        Some(add) if address == add.title_base + READ_PACK_LIST && add.then.set((before, user)).is_ok() => (add_bundles, 0),
        _ => (before, user),
    }
}

/// Runs before the game reads its pack list, on the game's own thread.
unsafe extern "C" fn add_bundles(_user: usize, regs: *mut Regs) {
    let Some(add) = TO_ADD.get() else { return };
    static LATE: Once = Once::new();
    if add.late {
        // SAFETY: the start of the function that `stage` hooks elsewhere, at a multiple of sixteen.
        LATE.call_once(|| match unsafe { hooks::place_late(add.title_base + WINDOWS_PATH, find_file, 0) } {
            Ok(()) => log::info("the paths of the packs are changed after Tequila's own change"),
            Err(problem) => log::error(&format!("the game does not find the packs: {problem}")),
        });
    }
    // SAFETY: the signature of the title function at this address in 1.0.2.1; upstream compares the bytes of the one that is hooked.
    let add_pack: AddPack = unsafe { std::mem::transmute(add.title_base + ADD_PACK) };
    // The game reads its list twice; the second time they are there already.
    let added = add.paths.iter().filter(|path| {
        // SAFETY: rcx is the pack manager the hooked function was called with; the path outlives the call.
        unsafe { add_pack((*regs).rcx, path.as_ptr(), 0, 0, 0, 0) != 0 }
    });
    match added.count() {
        0 => {}
        count => log::info(&format!("{count} of {} bundles added: the packs in them are \"not added\" by themselves", add.paths.len())),
    }
    if let Some((then, user)) = add.then.get() {
        // SAFETY: what upstream staged for this place, with the same registers.
        unsafe { then(*user, regs) };
    }
}

struct Packs {
    /// The mod's `pack` folder, with a slash at the end.
    folder: String,
    /// The packs that the game gets as they are.
    names: Vec<String>,
    bundles: Bundles,
}

#[derive(Default)]
struct Bundles {
    /// The mod's folder of bundles, with a slash at the end.
    folder: String,
    names: Vec<String>,
    /// The packs in them.
    packs: Vec<String>,
    /// The pack that a file of a bundle's `levels` is in, by its name in small letters.
    owners: HashMap<String, String>,
}

impl Packs {
    /// The path of a file in one of the mod's packs, from the game's path of it.
    fn path(&self, asked: &str) -> Option<String> {
        let start = asked.get(..GAME_FOLDER.len())?;
        if !start.replace('\\', "/").eq_ignore_ascii_case(GAME_FOLDER) {
            return None;
        }
        let rest = &asked[GAME_FOLDER.len()..];
        let mut parts = rest.split(['/', '\\']);
        let name = parts.next()?;
        if self.bundles.names.iter().any(|own| own.eq_ignore_ascii_case(name)) {
            let (inside, file) = (parts.next(), parts.next());
            let owner = file.filter(|_| inside.is_some_and(|inside| inside.eq_ignore_ascii_case("levels"))).and_then(|file| Some((self.bundles.owners.get(&file.to_ascii_lowercase())?, file)));
            return Some(match owner {
                Some((owner, file)) => format!("{}{owner}/levels/{file}", self.folder),
                None => format!("{}{rest}", self.bundles.folder),
            });
        }
        if self.bundles.packs.iter().any(|own| own.eq_ignore_ascii_case(name)) {
            // By itself it is not there: not in the game's folder either.
            return Some(format!("{}{BUNDLE}none/{rest}", self.bundles.folder));
        }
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
    Ok(Some(Packs { folder: folder_name, names, bundles: Bundles::default() }))
}

/// What a pack's list of files says between its first and last tag, if it is a pack that can be in a bundle: one that the mod made, and
/// without lifts, whose files have the same name in every pack.
fn list_of(pack: &Path, name: &str) -> Option<String> {
    if !pack.join(made::MADE_FROM).is_file() || pack.join("levels/elevators").exists() {
        return None;
    }
    let text = std::fs::read_to_string(pack.join(format!("changesets/ccs_{name}_vehicle.meta"))).ok()?;
    let (_, after) = text.split_once("<fileList>")?;
    Some(after.split_once("</fileList>")?.0.trim_matches(['\r', '\n']).to_owned())
}

/// Writes the bundles, and says what is in them.
fn bundle(mod_dir: &Path, names: &[String]) -> std::io::Result<Bundles> {
    let folder = mod_dir.join(BUNDLES);
    if folder.exists() {
        std::fs::remove_dir_all(&folder)?;
    }
    let mut out = Bundles { folder: format!("{}/", folder.display()).replace('\\', "/"), ..Bundles::default() };
    let mut sorted: Vec<&String> = names.iter().collect();
    sorted.sort();
    let packs: Vec<(&String, String)> = sorted.into_iter().filter_map(|name| Some((name, list_of(&mod_dir.join("pack").join(name), name)?))).collect();
    for (number, ten) in packs.chunks(IN_ONE).enumerate() {
        let name = format!("{BUNDLE}{:02}", number + 1);
        let place = folder.join(&name);
        std::fs::create_dir_all(place.join("changesets"))?;
        let first = ten[0].0;
        let list = format!("changesets/ccs_{first}_vehicle.meta");
        for file in ["setup2.xml", "content.xml", &list] {
            let mut text = std::fs::read_to_string(mod_dir.join("pack").join(first).join(file))?;
            if file == list
                && let (Some(from), Some(to)) = (text.find("<fileList>"), text.find("</fileList>"))
            {
                let files: Vec<&str> = ten.iter().map(|(_, files)| &files[..]).collect();
                text = format!("{}<fileList>\n{}\n  {}", &text[..from].replace(&first[..], &name), files.join("\n"), &text[to..]);
            } else {
                text = text.replace(&first[..], &name);
            }
            std::fs::write(place.join(file.replace(&first[..], &name)), text)?;
        }
        for (pack, _) in ten {
            for entry in std::fs::read_dir(mod_dir.join("pack").join(pack).join("levels"))? {
                out.owners.insert(entry?.file_name().to_string_lossy().to_ascii_lowercase(), (*pack).clone());
            }
            out.packs.push((*pack).clone());
        }
        out.names.push(name);
    }
    Ok(out)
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

/// Whether Tequila's native renderer runs the game. It changes the function of the Windows paths itself, after the mods are loaded, and does
/// not start the game when that function is not as the game has it; so there it is changed when the game reads its pack list.
fn tequila_native() -> bool {
    // SAFETY: a text that ends in zero.
    !unsafe { GetModuleHandleA(c"tequila_native.dll".as_ptr().cast()) }.is_null()
}

/// Stages the hook, if the mod has packs of its own.
pub fn stage(title_base: usize, mod_dir: &str) -> Result<(), String> {
    let Some(mut packs) = read(&Path::new(mod_dir).join("pack"))? else {
        log::info("no packs in the mod's own folder: they are taken from the game's");
        return Ok(());
    };
    log::info(&format!("{} packs in the mod's own folder", packs.names.len()));
    let late = tequila_native();
    let mut paths = Vec::new();
    match bundle(Path::new(mod_dir), &packs.names) {
        Ok(bundles) => {
            packs.names.retain(|name| !bundles.packs.contains(name));
            log::info(&format!("{} of them are given to the game in {} bundles", bundles.packs.len(), bundles.names.len()));
            paths = bundles.names.iter().filter_map(|name| CString::new(format!("{GAME_FOLDER}{name}")).ok()).collect();
            packs.bundles = bundles;
        }
        Err(problem) => log::error(&format!("the packs go to the game one by one, and it stops if they are more than some 215: no bundles, {problem}")),
    }
    let _ = PACKS.set(packs);
    let _ = TO_ADD.set(ToAdd { title_base, paths, late, then: OnceLock::new() });
    if late {
        return Ok(());
    }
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
        let packs = Packs { folder: "D:/mods/pack/".into(), names: vec!["int_a".into()], bundles: Bundles::default() };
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
        let _ = PACKS.set(Packs { folder: "D:/mods/".into(), names: vec!["int_test".into()], bundles: Bundles::default() });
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

    /// A pack as the mod makes them, with these archives.
    fn made(folder: &Path, name: &str, files: &[&str]) {
        let pack = folder.join("pack").join(name);
        std::fs::create_dir_all(pack.join("levels")).unwrap();
        std::fs::create_dir_all(pack.join("changesets")).unwrap();
        let items: String = files.iter().map(|file| format!("    <Item><filename>$(root)/levels/{file}</filename></Item>\n")).collect();
        std::fs::write(pack.join("setup2.xml"), format!("<deviceName>{name}</deviceName>")).unwrap();
        std::fs::write(pack.join("content.xml"), format!("$(root)/changesets/ccs_{name}_vehicle.meta")).unwrap();
        std::fs::write(pack.join(format!("changesets/ccs_{name}_vehicle.meta")), format!("<id>{name}_vehicle</id>\n  <fileList>\n{items}  </fileList>\n  <flags />\n")).unwrap();
        std::fs::write(pack.join("made-from.txt"), "00000001").unwrap();
        for file in files {
            std::fs::write(pack.join("levels").join(file), name).unwrap();
        }
    }

    #[test]
    fn packs_go_to_the_game_ten_at_a_time() {
        let folder = folder("bundles");
        let _ = std::fs::remove_dir_all(folder.join("int_house"));
        for number in 0..12 {
            made(&folder, &format!("int_home_{number:02}"), &[&format!("int_home_{number:02}_models0.rpf"), &format!("int_home_{number:02}_metadata.rpf")]);
        }
        made(&folder, "int_hotel", &["int_hotel_metadata.rpf", "elevators"]);
        let mut packs = read(&folder.join("pack")).unwrap().unwrap();
        packs.bundles = bundle(&folder, &packs.names).unwrap();
        packs.names.retain(|name| !packs.bundles.packs.contains(name));
        assert_eq!((packs.names.join(" "), packs.bundles.names.join(" ")), ("int_hotel".into(), "vi_bundle_01 vi_bundle_02".into()));
        let read = |path: &str| std::fs::read_to_string(packs.path(path).unwrap()).unwrap();
        assert_eq!(read("G:/pack/vi_bundle_02/setup2.xml"), "<deviceName>vi_bundle_02</deviceName>");
        assert_eq!(read("G:/pack/vi_bundle_02/content.xml"), "$(root)/changesets/ccs_vi_bundle_02_vehicle.meta");
        let list = read("G:/pack/vi_bundle_02/changesets/ccs_vi_bundle_02_vehicle.meta");
        assert!(list.starts_with("<id>vi_bundle_02_vehicle</id>") && list.trim_end().ends_with("<flags />"), "{list}");
        for file in ["int_home_10_models0.rpf", "int_home_10_metadata.rpf", "int_home_11_models0.rpf", "int_home_11_metadata.rpf"] {
            assert_eq!(list.matches(&format!("$(root)/levels/{file}<")).count(), 1, "{list}");
            assert_eq!(read(&format!("G:/pack/vi_bundle_02/levels/{file}")), file[..11]);
        }
        assert_eq!(list.matches("<Item>").count(), 4);
        assert_eq!(read("g:\\pack\\VI_BUNDLE_01\\levels\\INT_HOME_03_MODELS0.RPF"), "int_home_03");
        assert!(!Path::new(&packs.path("G:/pack/int_home_03/setup2.xml").unwrap()).exists(), "it is not there by itself too");
        assert!(Path::new(&packs.path("G:/pack/int_hotel/setup2.xml").unwrap()).is_file());
        // The next start, with fewer.
        for number in 0..3 {
            std::fs::remove_dir_all(folder.join(format!("pack/int_home_{number:02}"))).unwrap();
        }
        let names: Vec<String> = (3..12).map(|number| format!("int_home_{number:02}")).collect();
        assert_eq!(bundle(&folder, &names).unwrap().names, ["vi_bundle_01"]);
        assert!(!folder.join("bundles/vi_bundle_02").exists());
        std::fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn upstream_adds_packs_at_the_same_place() {
        let upstream = include_str!("../../../../mod/loader-mod/src/lib.rs");
        assert!(upstream.contains("const READ_PACK_LIST: usize = 0x1E1_9350;") && upstream.contains("const ADD_PACK: usize = 0x275_9E60;"));
        assert!(upstream.contains("const PACK_FOLDER: i32 = 0;"));
    }
}
