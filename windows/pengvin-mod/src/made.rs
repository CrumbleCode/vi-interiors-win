//! The packs that the mod makes itself, from the recipes in its folder.
//!
//! A pack is made while the game runs, as only the game can read its files, but the game takes in its packs as it starts. So the first start
//! makes them beside the others, and the next one puts them in their place before the game looks. The file that says what the interior is goes
//! there last: without it the mod does nothing with a pack.

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::Instant;

use crate::borrow::{self, Copies};
use crate::recipe::{Recipe, Source, crc};
use crate::{log, vicehook};

const RECIPES: &str = "recipes";
const PACKS: &str = "pack";
const INTERIORS: &str = "interiors";
/// Where new packs wait for the next start.
const WAITING: &str = "new";
/// In a recipe: what the interior is.
const INTERIOR: &str = "interior.json";
/// In a pack that is made here: the checksum of its recipe. It is the last file to be written.
const MADE_FROM: &str = "made-from.txt";

/// What the names of the generator's homes begin with.
const HOME: &str = "int_home_";
/// Two interiors whose doors are this near, in metres, are in the same building.
const SAME_BUILDING: f64 = 4.0;

/// What the names of packs begin with that have no interior: the models that more buildings of an extension have. (The game has room for some 29,000 models
/// of all packs together, and counts one again for every pack that it is in.)
pub const SHARED: &str = "vi_shared_";

fn is_shared(name: &str) -> bool {
    name.starts_with(SHARED)
}

struct Order {
    name: String,
    recipe: Recipe,
    sum: u32,
}

static ORDERS: Mutex<Vec<Order>> = Mutex::new(Vec::new());
static FOLDER: Mutex<Option<PathBuf>> = Mutex::new(None);
static MESSAGE: Mutex<Option<Message>> = Mutex::new(None);
/// Seconds in the world before the player is told anything: the game has tips of its own then. And between two times of the same message.
const FIRST: f64 = 10.0;
const AGAIN: f64 = 45.0;

/// What to tell the player, how many times, and in how many seconds of being in the world.
struct Message {
    text: String,
    times: u32,
    wait: f64,
}

impl Message {
    /// Whether it is time to say it.
    fn is_due(&mut self, seconds: f64) -> bool {
        self.wait -= seconds;
        let due = self.times > 0 && self.wait <= 0.0;
        if due {
            self.times -= 1;
            self.wait = AGAIN;
        }
        due
    }
}

fn say(text: String, times: u32) {
    let mut message = MESSAGE.lock().unwrap_or_else(|broken| broken.into_inner());
    // One that was not said yet had to wait for the world; one that was has given the player time to read it.
    let wait = message.as_ref().map_or(FIRST, |before| before.wait.clamp(0.0, FIRST));
    *message = Some(Message { text, times, wait });
}

fn names(folder: &Path) -> Vec<String> {
    let mut names: Vec<String> = fs::read_dir(folder).into_iter().flatten().flatten().map(|entry| entry.file_name().to_string_lossy().into_owned()).collect();
    names.sort();
    names
}

/// The recipe that a pack was made from.
fn made_from(pack: &Path) -> Option<u32> {
    u32::from_str_radix(fs::read_to_string(pack.join(MADE_FROM)).ok()?.trim(), 16).ok()
}

fn remove(folder: &Path, name: &str) -> std::io::Result<()> {
    let interior = folder.join(INTERIORS).join(format!("{name}.json"));
    if interior.exists() {
        fs::remove_file(interior)?;
    }
    let pack = folder.join(PACKS).join(name);
    if pack.exists() { fs::remove_dir_all(pack) } else { Ok(()) }
}

fn copy(from: &Path, to: &Path) -> std::io::Result<()> {
    fs::create_dir_all(to)?;
    for entry in fs::read_dir(from)? {
        let entry = entry?;
        let to = to.join(entry.file_name());
        if entry.file_type()?.is_dir() { copy(&entry.path(), &to)? } else { fs::copy(entry.path(), &to).map(|_| ())? }
    }
    Ok(())
}

/// Puts a pack that the last start made in its place.
fn put_in_place(folder: &Path, name: &str) -> std::io::Result<()> {
    let new = folder.join(WAITING).join(name);
    remove(folder, name)?;
    fs::create_dir_all(folder.join(PACKS))?;
    fs::create_dir_all(folder.join(INTERIORS))?;
    let pack = folder.join(PACKS).join(name);
    // A virus scanner that looks at the new files keeps their folder from being moved, but they can be read.
    if fs::rename(&new, &pack).is_err() {
        copy(&new, &pack)?;
    }
    if is_shared(name) {
        return Ok(());
    }
    fs::copy(pack.join(INTERIOR), folder.join(INTERIORS).join(format!("{name}.json"))).map(|_| ())
}

/// Where somebody who comes in stands, from the file that says what an interior is.
fn inside(path: &Path) -> Option<[f64; 3]> {
    let interior: serde_json::Value = serde_json::from_slice(&fs::read(path).ok()?).ok()?;
    let place = interior.get("inside")?.as_array()?;
    Some([place.first()?.as_f64()?, place.get(1)?.as_f64()?, place.get(2)?.as_f64()?])
}

/// The homes of the generator that are in a building which has another interior too: two in one building stand through each other. The other
/// stays, as upstream makes its interiors by hand; of two homes the first does.
fn doubles(folder: &Path) -> Vec<(String, String)> {
    let mut all: Vec<(String, [f64; 3])> = Vec::new();
    for file in names(&folder.join(INTERIORS)) {
        let (Some(name), Some(place)) = (file.strip_suffix(".json"), inside(&folder.join(INTERIORS).join(&file))) else { continue };
        all.push((name.to_owned(), place));
    }
    all.sort_by_key(|(name, _)| name.starts_with(HOME));
    let mut out = Vec::new();
    for (at, (name, place)) in all.iter().enumerate().filter(|(_, (name, _))| name.starts_with(HOME)) {
        let near = |other: &[f64; 3]| place.iter().zip(other).map(|(a, b)| (a - b).powi(2)).sum::<f64>() < SAME_BUILDING * SAME_BUILDING;
        if let Some((other, _)) = all[..at].iter().find(|(_, other)| near(other)) {
            out.push((name.clone(), other.clone()));
        }
    }
    out
}

/// Homes of older extensions that are no longer given out: their door was a piece of wall beside the real one.
const WITHDRAWN: [&str; 2] = ["int_home_ky_41_house_04", "int_home_tr_abi_02_house10a"];

/// Switches such a home off: its recipe stays, under another name.
fn switch_off(folder: &Path, name: &str) -> std::io::Result<()> {
    let recipe = folder.join(RECIPES).join(format!("{name}.recipe"));
    if recipe.is_file() {
        fs::rename(&recipe, recipe.with_extension("recipe.off"))?;
    }
    remove(folder, name)
}

/// Before the game looks for its packs: puts new packs in their place, takes away those whose recipe is gone, and finds out what is to be made.
fn tidy(folder: &Path) -> Vec<Order> {
    for name in WITHDRAWN.iter().filter(|name| folder.join(RECIPES).join(format!("{name}.recipe")).is_file()) {
        match switch_off(folder, name) {
            Ok(()) => log::info(&format!("{name}: switched off, as it is no longer part of the mod")),
            Err(problem) => log::error(&format!("{name} cannot be switched off: {problem}")),
        }
    }
    let mut recipes = Vec::new();
    for file in names(&folder.join(RECIPES)) {
        let Some(name) = file.strip_suffix(".recipe") else { continue };
        match fs::read(folder.join(RECIPES).join(&file)) {
            Ok(bytes) => recipes.push((name.to_owned(), crc(&bytes), bytes)),
            Err(problem) => log::error(&format!("{file}: {problem}")),
        }
    }
    let waiting = folder.join(WAITING);
    for name in names(&waiting) {
        // One that was not finished, or of an older recipe, is made again.
        let sum = made_from(&waiting.join(&name));
        if sum.is_some() && recipes.iter().any(|(wanted, other, _)| *wanted == name && Some(*other) == sum) {
            match put_in_place(folder, &name) {
                Ok(()) => log::info(&format!("{name}: the new pack is in its place")),
                Err(problem) => {
                    log::error(&format!("{name}: the new pack cannot be put in its place: {problem}"));
                    let _ = remove(folder, &name);
                }
            }
        }
    }
    let _ = fs::remove_dir_all(&waiting);
    for name in names(&folder.join(PACKS)) {
        if made_from(&folder.join(PACKS).join(&name)).is_some() && !recipes.iter().any(|(wanted, ..)| *wanted == name) {
            match remove(folder, &name) {
                Ok(()) => log::info(&format!("{name}: its recipe is gone, and so is the pack")),
                Err(problem) => log::error(&format!("{name}: the pack cannot be removed: {problem}")),
            }
        }
    }
    for (name, other) in doubles(folder) {
        match switch_off(folder, &name) {
            Ok(()) => log::info(&format!("{name}: switched off, as {other} is in the same building")),
            Err(problem) => log::error(&format!("{name} is in the same building as {other}, and cannot be switched off: {problem}")),
        }
        recipes.retain(|(wanted, ..)| *wanted != name);
    }
    let mut orders = Vec::new();
    for (name, sum, bytes) in recipes {
        let is_there = is_shared(&name) || folder.join(INTERIORS).join(format!("{name}.json")).is_file();
        if is_there && made_from(&folder.join(PACKS).join(&name)) == Some(sum) {
            continue;
        }
        match Recipe::read(&bytes) {
            Ok(recipe) => orders.push(Order { name, recipe, sum }),
            Err(problem) => log::error(&format!("{name}.recipe: {problem}")),
        }
    }
    // First what the others cannot do without.
    orders.sort_by_key(|order| !is_shared(&order.name));
    orders
}

/// All files of the game that the orders need, each once.
fn needed(orders: &[Order], extra: Vec<Source>) -> Result<Vec<Source>, String> {
    let mut all = extra;
    for source in orders.iter().flat_map(|order| &order.recipe.sources).filter(|source| source.size > 0) {
        match all.iter().find(|other| other.name == source.name) {
            Some(other) if other != source && other.size != borrow::ANY_SIZE => return Err(format!("the recipes do not agree on {}", source.name)),
            Some(_) => {}
            None => all.push(source.clone()),
        }
    }
    Ok(all)
}

/// Before the game looks for its packs.
pub fn stage(title_base: usize, mod_dir: &str) -> Result<(), String> {
    let folder = Path::new(mod_dir);
    let _ = fs::create_dir_all(folder.join(INTERIORS));
    let orders = tidy(folder);
    #[cfg(copy_files)]
    let extra = copies::wanted(folder);
    #[cfg(not(copy_files))]
    let extra = Vec::new();
    if orders.is_empty() && extra.is_empty() {
        return Ok(());
    }
    let sources = match needed(&orders, extra) {
        Ok(sources) => sources,
        Err(problem) => {
            log::error(&problem);
            return Ok(());
        }
    };
    log::info(&format!("{} packs are to be made from {} files of the game: {}", orders.len(), sources.len(), orders.iter().map(|order| &order.name[..]).collect::<Vec<_>>().join(", ")));
    borrow::stage(title_base, sources)?;
    *FOLDER.lock().unwrap_or_else(|broken| broken.into_inner()) = Some(folder.to_owned());
    *ORDERS.lock().unwrap_or_else(|broken| broken.into_inner()) = orders;
    Ok(())
}

fn make(folder: &Path, order: &Order, copies: &Copies) -> Result<usize, String> {
    let pack = folder.join(WAITING).join(&order.name);
    let mut size = 0;
    order.recipe.make(
        |source| copies.get(&source.name).filter(|copy| copy.len() == source.size).map(|copy| &copy[..]),
        |path, data| {
            let file = pack.join(path);
            size += data.len();
            let parent = file.parent().unwrap_or(&pack);
            fs::create_dir_all(parent).and_then(|()| fs::write(&file, data)).map_err(|problem| format!("{}: {problem}", file.display()))
        },
    )?;
    if !is_shared(&order.name) && !pack.join(INTERIOR).is_file() {
        return Err("the recipe does not say what the interior is".into());
    }
    fs::write(pack.join(MADE_FROM), format!("{:08x}\r\n", order.sum)).map_err(|problem| problem.to_string())?;
    Ok(size)
}

fn make_all(folder: &Path, orders: &[Order], copies: &Copies) -> String {
    let (mut made, shared) = (0, orders.iter().filter(|order| is_shared(&order.name)).count());
    for order in orders {
        let started = Instant::now();
        match make(folder, order, copies) {
            Ok(size) => {
                made += usize::from(!is_shared(&order.name));
                log::info(&format!("{}: the pack is made, {} KB in {:.1} s", order.name, size >> 10, started.elapsed().as_secs_f64()));
            }
            Err(problem) => {
                log::error(&format!("{}: the pack cannot be made: {problem}", order.name));
                let _ = fs::remove_dir_all(folder.join(WAITING).join(&order.name));
                if is_shared(&order.name) {
                    // The buildings would have holes without it: they stay as they are.
                    made = 0;
                    break;
                }
            }
        }
    }
    let failed = orders.len() - shared - made;
    log::info(&format!("{made} packs are ready for the next start, {failed} are not"));
    match (made, failed) {
        (0, _) => "VI Interiors could not prepare its buildings: see addon-packs.log in its folder".into(),
        (_, 0) => "VI Interiors is done. Now restart the game: close it and start it again, and the buildings are open".into(),
        _ => format!("VI Interiors is done with {made} buildings. Now restart the game: close it and start it again. {failed} failed: see addon-packs.log"),
    }
}

/// Every frame.
///
/// # Safety
/// Only on the script thread.
pub unsafe fn frame(frame: u32, seconds: f64, ready: bool) {
    if let Some(message) = MESSAGE.lock().unwrap_or_else(|broken| broken.into_inner()).as_mut()
        && ready
        && message.is_due(seconds)
    {
        vicehook::notify(&message.text);
    }
    // SAFETY: the caller's.
    let Some(copies) = (unsafe { borrow::frame(frame, seconds, ready) }) else { return };
    let orders = std::mem::take(&mut *ORDERS.lock().unwrap_or_else(|broken| broken.into_inner()));
    let Some(folder) = FOLDER.lock().unwrap_or_else(|broken| broken.into_inner()).take() else { return };
    std::thread::spawn(move || {
        let message = match copies {
            Ok(copies) => {
                #[cfg(copy_files)]
                copies::write(&folder, &copies);
                make_all(&folder, &orders, &copies)
            }
            Err(problem) => {
                log::error(&format!("no packs are made: {problem}. The next start tries again"));
                "VI Interiors could not prepare its buildings yet. The next start tries again".into()
            }
        };
        say(message, 3);
    });
}

/// How long it takes: 205 buildings took 40 seconds on one computer; a slow drive takes longer.
fn preparing(count: usize) -> String {
    let long = if count > 60 { "about a minute" } else { "less than a minute" };
    format!("VI Interiors is preparing {count} buildings, only this once. It takes {long}. You are told when it is time to restart the game")
}

/// Tells the player, once in the world, that the packs are being made.
pub fn in_world() {
    let count = ORDERS.lock().unwrap_or_else(|broken| broken.into_inner()).iter().filter(|order| !is_shared(&order.name)).count();
    if count > 0 {
        say(preparing(count), 1);
    }
}

/// For making recipes (`build.py --copies`): copies the game's files that `copies.txt` asks for to the folder `copies`. Each line is the store's
/// number, the short and the long hash, all in hexadecimal, and a name for the copy.
#[cfg(copy_files)]
mod copies {
    use super::*;

    pub fn wanted(folder: &Path) -> Vec<Source> {
        let text = fs::read_to_string(folder.join("copies.txt")).unwrap_or_default();
        let sources = text.lines().filter_map(|line| {
            let [store, short, long, name] = line.split_whitespace().collect::<Vec<_>>().try_into().ok()?;
            let (store, short_hash, hash) = (u8::from_str_radix(store, 16).ok()?, u32::from_str_radix(short, 16).ok()?, u64::from_str_radix(long, 16).ok()?);
            Some(Source { name: name.into(), store, short_hash, hash, size: borrow::ANY_SIZE, crc: 0 })
        });
        sources.collect()
    }

    /// Each with a head: the store (4 bytes), the hashes (4 and 8), and the size of its first part (8).
    pub fn write(folder: &Path, copies: &Copies) {
        let _ = fs::create_dir_all(folder.join("copies"));
        for source in wanted(folder) {
            let Some(copy) = copies.get(&source.name) else { continue };
            let system = borrow::SYSTEM_SIZES.lock().unwrap_or_else(|broken| broken.into_inner()).get(&source.name).copied().unwrap_or(0);
            let head = [&u32::from(source.store).to_le_bytes()[..], &source.short_hash.to_le_bytes(), &source.hash.to_le_bytes(), &system.to_le_bytes()].concat();
            if let Err(problem) = fs::write(folder.join("copies").join(format!("{}.bin", source.name)), [head, copy.clone()].concat()) {
                log::error(&format!("{}: {problem}", source.name));
            }
        }
        log::info(&format!("{} files of the game are copied", copies.len()));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use miniz_oxide::deflate::compress_to_vec_zlib;

    /// A recipe for a pack with nothing of the game's.
    fn recipe(files: &[(&str, &str)]) -> Vec<u8> {
        let mut body = vec![0, 0];
        body.extend_from_slice(&(files.len() as u16).to_le_bytes());
        for (path, text) in files {
            body.push(path.len() as u8);
            body.extend_from_slice(path.as_bytes());
            body.push(0);
            body.extend_from_slice(&(text.len() as u32).to_le_bytes());
            body.extend_from_slice(text.as_bytes());
        }
        [&b"VIR1"[..], &(body.len() as u32).to_le_bytes(), &compress_to_vec_zlib(&body, 6)].concat()
    }

    fn folder(name: &str) -> PathBuf {
        let folder = std::env::temp_dir().join(format!("vi-interiors-{}-{name}", std::process::id()));
        let _ = fs::remove_dir_all(&folder);
        fs::create_dir_all(folder.join(RECIPES)).unwrap();
        folder
    }

    fn text(path: PathBuf) -> String {
        fs::read_to_string(path).unwrap()
    }

    #[test]
    fn a_message_waits_and_is_said_so_many_times() {
        let mut message = Message { text: String::new(), times: 2, wait: FIRST };
        let said: Vec<u32> = (1..200).filter(|_| message.is_due(1.0)).collect();
        assert_eq!(said, [10, 55]);
    }

    #[test]
    fn a_pack_is_made_once_and_goes_with_its_recipe() {
        let folder = folder("made");
        let file = folder.join("recipes/int_a.recipe");
        fs::write(&file, recipe(&[("setup2.xml", "one"), (INTERIOR, "{1}")])).unwrap();
        let orders = tidy(&folder);
        assert_eq!(orders.len(), 1);
        assert!(make_all(&folder, &orders, &Copies::new()).contains("restart the game"));
        assert!(!folder.join("pack/int_a").exists(), "the game may still use the old one");
        // The next start.
        assert!(tidy(&folder).is_empty());
        assert_eq!(text(folder.join("pack/int_a/setup2.xml")), "one");
        assert_eq!(text(folder.join("interiors/int_a.json")), "{1}");
        assert!(!folder.join(WAITING).exists());
        assert!(tidy(&folder).is_empty(), "it is there");
        // A newer recipe: the old pack stays until the new one is made.
        fs::write(&file, recipe(&[("setup2.xml", "two"), (INTERIOR, "{2}")])).unwrap();
        let orders = tidy(&folder);
        assert_eq!((orders.len(), text(folder.join("pack/int_a/setup2.xml"))), (1, "one".into()));
        make_all(&folder, &orders, &Copies::new());
        assert!(tidy(&folder).is_empty());
        assert_eq!((text(folder.join("pack/int_a/setup2.xml")), text(folder.join("interiors/int_a.json"))), ("two".into(), "{2}".into()));
        // Without its recipe.
        fs::remove_file(file).unwrap();
        assert!(tidy(&folder).is_empty());
        assert!(!folder.join("pack/int_a").exists() && !folder.join("interiors/int_a.json").exists());
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn a_shared_pack_has_no_interior_and_comes_first() {
        let folder = folder("shared");
        fs::write(folder.join("recipes/int_a.recipe"), recipe(&[("setup2.xml", "one"), (INTERIOR, "{1}")])).unwrap();
        fs::write(folder.join("recipes/vi_shared_homes.recipe"), recipe(&[("setup2.xml", "models")])).unwrap();
        let orders = tidy(&folder);
        assert_eq!(orders.iter().map(|order| &order.name[..]).collect::<Vec<_>>(), ["vi_shared_homes", "int_a"]);
        assert!(make_all(&folder, &orders, &Copies::new()).starts_with("VI Interiors is done. "));
        assert!(tidy(&folder).is_empty() && tidy(&folder).is_empty(), "both are there, also at the start after that");
        assert_eq!(text(folder.join("pack/vi_shared_homes/setup2.xml")), "models");
        assert_eq!(names(&folder.join(INTERIORS)), ["int_a.json"]);
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn without_the_shared_models_no_building_is_made() {
        let folder = folder("not-shared");
        fs::write(folder.join("recipes/int_a.recipe"), recipe(&[("setup2.xml", "one"), (INTERIOR, "{1}")])).unwrap();
        fs::write(folder.join("recipes/vi_shared_homes.recipe"), recipe(&[("a", "x"), ("a/b", "a folder cannot be where a file is")])).unwrap();
        let said = make_all(&folder, &tidy(&folder), &Copies::new());
        assert!(said.contains("could not prepare"), "{said}");
        assert!(!folder.join(WAITING).join("int_a").exists());
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn a_pack_that_is_in_use_is_copied() {
        let folder = folder("in-use");
        fs::write(folder.join("recipes/int_a.recipe"), recipe(&[("levels/a", "one"), (INTERIOR, "{1}")])).unwrap();
        make_all(&folder, &tidy(&folder), &Copies::new());
        let open = fs::File::open(folder.join("new/int_a/levels/a")).unwrap();
        assert!(tidy(&folder).is_empty());
        assert_eq!(text(folder.join("pack/int_a/levels/a")), "one");
        drop(open);
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn a_pack_that_was_not_finished_is_made_again() {
        let folder = folder("broken");
        fs::write(folder.join("recipes/int_a.recipe"), recipe(&[("setup2.xml", "one"), (INTERIOR, "{1}")])).unwrap();
        fs::write(folder.join("recipes/int_b.recipe"), "nothing").unwrap();
        fs::create_dir_all(folder.join("new/int_a")).unwrap();
        fs::write(folder.join("new/int_a/setup2.xml"), "half").unwrap();
        let orders = tidy(&folder);
        assert_eq!(orders.iter().map(|order| &order.name[..]).collect::<Vec<_>>(), ["int_a"]);
        assert!(!folder.join("new").exists() && !folder.join("pack/int_a").exists());
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn a_home_goes_where_another_interior_is() {
        let folder = folder("doubles");
        let places = [("int_bayou", "[10.0, 20.0, 3.0]"), ("int_home_a", "[11.5, 20.0, 3.0]"), ("int_home_b", "[60.0, 20.0, 3.0]"), ("int_home_c", "[60.0, 21.0, 3.0]"), ("int_home_d", "[60.0, 20.0, 9.0]")];
        for (name, place) in places {
            fs::create_dir_all(folder.join(INTERIORS)).unwrap();
            fs::create_dir_all(folder.join(RECIPES)).unwrap();
            fs::create_dir_all(folder.join(PACKS).join(name)).unwrap();
            let bytes = recipe(&[(INTERIOR, &format!("{{\"inside\": {place}}}"))]);
            fs::write(folder.join(INTERIORS).join(format!("{name}.json")), format!("{{\"inside\": {place}}}")).unwrap();
            fs::write(folder.join(PACKS).join(name).join(MADE_FROM), format!("{:08x}", crc(&bytes))).unwrap();
            fs::write(folder.join(RECIPES).join(format!("{name}.recipe")), bytes).unwrap();
        }
        for _ in 0..2 {
            assert!(tidy(&folder).is_empty());
            assert_eq!(names(&folder.join(PACKS)), ["int_bayou", "int_home_b", "int_home_d"]);
            assert_eq!(names(&folder.join(INTERIORS)), ["int_bayou.json", "int_home_b.json", "int_home_d.json"]);
            assert_eq!(names(&folder.join(RECIPES)), ["int_bayou.recipe", "int_home_a.recipe.off", "int_home_b.recipe", "int_home_c.recipe.off", "int_home_d.recipe"]);
        }
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn a_withdrawn_home_goes() {
        let folder = folder("withdrawn");
        fs::create_dir_all(folder.join(RECIPES)).unwrap();
        fs::create_dir_all(folder.join(PACKS).join(WITHDRAWN[0])).unwrap();
        fs::write(folder.join(RECIPES).join(format!("{}.recipe", WITHDRAWN[0])), recipe(&[(INTERIOR, "{}")])).unwrap();
        for _ in 0..2 {
            assert!(tidy(&folder).is_empty());
            assert!(names(&folder.join(PACKS)).is_empty());
            assert_eq!(names(&folder.join(RECIPES)), [format!("{}.recipe.off", WITHDRAWN[0])]);
        }
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn a_pack_from_elsewhere_is_left_alone() {
        let folder = folder("others");
        fs::create_dir_all(folder.join("pack/int_c")).unwrap();
        fs::write(folder.join("pack/int_c/setup2.xml"), "").unwrap();
        assert!(tidy(&folder).is_empty());
        assert!(folder.join("pack/int_c/setup2.xml").exists());
        fs::remove_dir_all(folder).unwrap();
    }
}
