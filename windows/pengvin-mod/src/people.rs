//! People who live in the interiors: who, what they do and where is in `people/int_X.json` or `recipes/int_X.people.json`, made by
//! `windows/generator/people.py`. They are there while the player is near, go from one thing to the next, and are left to the game as
//! soon as something happens to them. `people = 0` in `settings.ini` leaves the interiors empty.

use std::collections::BinaryHeap;
use std::path::Path;
use std::sync::Mutex;

use serde_json::Value;

use crate::hooks::Natives;
use crate::{log, vicehook};

const REQUEST_MODEL: u64 = 0x9DB9_03CF_05D7_01C5;
const HAS_MODEL_LOADED: u64 = 0x622A_2E49_ED7C_4747;
const SET_MODEL_AS_NO_LONGER_NEEDED: u64 = 0xD742_B065_B526_9106;
const SET_ENTITY_VISIBLE: u64 = 0x37B2_7ED0_E86B_4B03;
const SET_ENTITY_AS_MISSION_ENTITY: u64 = 0xF7D1_A791_23E6_3D77;
const DOES_ENTITY_EXIST: u64 = 0xD1F0_E988_2BD4_2914;
const IS_ENTITY_DEAD: u64 = 0x18AF_B445_82A4_E077;
const GET_ENTITY_COORDS: u64 = 0x6C66_0BB2_5792_A0F9;
const DELETE_PED: u64 = 0x066C_9A3A_33F1_0EBF;
const IS_PED_FLEEING: u64 = 0xC7E0_7B7D_4433_1FF4;
const IS_PED_IN_COMBAT: u64 = 0x9959_D871_B7A6_0E03;
const IS_PED_RAGDOLL: u64 = 0xA7E3_A4AA_B81B_1688;
const GET_CLOCK_HOURS: u64 = 0x3D4E_6E66_37D3_0DF7;
const TASK_START_SCENARIO_AT_POSITION: u64 = 0xCB50_C32E_B2E0_9E03;
const TASK_GO_STRAIGHT_TO_COORD: u64 = 0xB0E1_9074_2894_A84B;
const SET_PED_SHOULD_PLAY_NORMAL_SCENARIO_EXIT: u64 = 0xB0D5_2467_5C56_D663;
const TASK_COWER: u64 = 0x716F_71EA_C14E_0161;
const TASK_HANDS_UP: u64 = 0x8658_06EF_0D15_4CE6;
const IS_PED_SHOOTING: u64 = 0x32F8_0E5E_CB9E_97D7;
const IS_PLAYER_FREE_AIMING_AT_ENTITY: u64 = 0x978E_C2DA_7398_3EE3;
/// The game's own way to be afraid on a chair: the hash of `cower_chair`.
const COWER_CHAIR: u32 = 0x2E97_9F65;
const CLEAR_PED_TASKS_IMMEDIATELY: u64 = 0x834C_DF67_555C_B075;
const SET_ENTITY_COORDS_NO_OFFSET: u64 = 0x53E2_5C7A_DC65_CCAE;
const CREATE_ITEMSET: u64 = 0xCCDF_F9A5_5E50_E9F7;
const DESTROY_ITEMSET: u64 = 0xEFAB_646D_8ED4_3960;
const GET_ITEMSET_SIZE: u64 = 0x539F_E756_AA0D_1C8A;
const GET_INDEXED_ITEM_IN_ITEMSET: u64 = 0xF054_89ED_D8A5_D1D3;
/// A place, how far from there, the set they go in, and what kind: 1 for people.
const GET_ENTITIES_NEAR_POINT: u64 = 0xF9AC_E1E1_A64A_83B4;
const GET_PED_FROM_INDEXED_ITEM: u64 = 0xBF98_232B_C004_EAAC;

/// How near the player must be for the people to be there, and how far for them to go. Out of sight from the street, mostly.
const NEAR: f32 = 60.0;
const FAR: f32 = 90.0;
/// The same up and down, for a tall building: who lives on another floor is not there.
const FLOOR_NEAR: f32 = 5.0;
const FLOOR_FAR: f32 = 8.0;
/// How long a model may take, to get up from a seat, and one straight piece of a walk.
const PATIENCE: f64 = 20.0;
const GETTING_UP: f64 = 3.5;
/// How long after the start of a thing somebody must be where one does it.
const SETTLED: f64 = 2.5;
/// How long somebody may still come after ViceHook has stopped waiting for them.
const LATE: f64 = 12.0;
const LEG: f64 = 12.0;
const TRIES: u32 = 4;
/// How far the player must be from somebody who goes to another storey.
const IN_SIGHT: f32 = 8.0;
/// How near a shot of the player's makes people afraid, and how long they stay so after the last one.
const EARSHOT: f32 = 30.0;
const AFRAID: f64 = 25.0;
/// Higher than this above the floor one lies on a bed, and lower one sits.
const A_BED: f32 = 0.55;
/// More than this above or below where somebody who stands there would be, one sits or lies.
const OFF_THE_FLOOR: f32 = 0.2;
/// The middle of somebody who stands is so high above the floor.
const UPRIGHT: f32 = 1.0;
const ARRIVED: f32 = 0.45;
const SECONDS_BETWEEN_LOOKS: f64 = 0.25;
const WALK: f32 = 1.0;

type Place = [f32; 3];

/// One thing that somebody does.
struct Act {
    scenario: u32,
    at: Place,
    /// In radians.
    heading: f32,
    seconds: [f64; 2],
    /// From which hour until which, which may be past midnight; always if they are the same.
    hours: [u32; 2],
    /// The place, by its number, where one stands before and after it.
    stand: usize,
}

struct Person {
    model: u64,
    acts: Vec<Act>,
    phase: Phase,
    ped: [u64; 2],
    act: usize,
    /// For how long the phase has lasted.
    seconds: f64,
    /// How often the game would not make this person.
    refused: u32,
    /// How often this person did not begin with the thing to do.
    restarted: u32,
}

#[derive(Debug, Clone, PartialEq)]
enum Phase {
    Away,
    Loading,
    /// ViceHook waited for them no longer, but the game may still make them.
    Late,
    /// For so many seconds.
    Doing(f64),
    /// The places still to go to, the next one last.
    Walking(Vec<usize>),
    /// Of the player, who shot or aims a weapon at them.
    Afraid,
    /// Something happened: the game has them now. Also for those who could not be made.
    LeftAlone,
}

struct Household {
    name: String,
    middle: Place,
    places: Vec<Place>,
    links: Vec<[usize; 2]>,
    people: Vec<Person>,
    /// The player is near.
    here: bool,
    /// Nobody is at home, for as long as the player is near.
    empty: bool,
}

struct Town {
    households: Vec<Household>,
    seconds: f64,
    random: u64,
    /// Whether the player has shot since the last look.
    shot: bool,
}

/// Who is where, for other mods. A list of its own: making somebody takes a few frames, in which other scripts run, and the town is locked all that time.
static THERE: Mutex<Vec<(String, Vec<[u64; 2]>)>> = Mutex::new(Vec::new());

/// Who is in an interior now.
pub fn there(name: &str) -> Vec<[u64; 2]> {
    let there = THERE.lock().unwrap_or_else(|broken| broken.into_inner());
    there.iter().find(|(known, _)| known == name).map(|(_, peds)| peds.clone()).unwrap_or_default()
}

/// The interiors that other mods keep empty. A list of its own too, as those mods run while the town is locked.
static OUT: Mutex<Vec<String>> = Mutex::new(Vec::new());

/// Says that who lives in an interior is out, or at home again. It holds from the next time that the player comes near: nobody goes or comes before their eyes.
pub fn send_out(name: &str, out: bool) {
    let mut all = OUT.lock().unwrap_or_else(|broken| broken.into_inner());
    all.retain(|known| known != name);
    if out {
        all.push(name.to_owned());
    }
}

fn are_out(name: &str) -> bool {
    OUT.lock().unwrap_or_else(|broken| broken.into_inner()).iter().any(|known| known == name)
}

static TOWN: Mutex<Town> = Mutex::new(Town { households: Vec::new(), seconds: 0.0, random: 0x9E37_79B9_7F4A_7C15, shot: false });

fn number(value: &Value) -> Option<f32> {
    value.as_f64().map(|value| value as f32).filter(|value| value.is_finite())
}

fn place(value: &Value) -> Option<Place> {
    let values = value.as_array()?.iter().map(number).collect::<Option<Vec<_>>>()?;
    values.try_into().ok()
}

fn pair<T: Copy>(value: &Value, one: impl Fn(&Value) -> Option<T>) -> Option<[T; 2]> {
    let [first, second] = value.as_array()?.as_slice() else { return None };
    Some([one(first)?, one(second)?])
}

fn code(value: &Value) -> Option<u64> {
    u64::from_str_radix(value.as_str()?.strip_prefix("0x")?, 16).ok()
}

fn household(name: &str, file: &Value) -> Option<Household> {
    let places = file.get("places")?.as_array()?.iter().map(place).collect::<Option<Vec<_>>>()?;
    let index = |value: &Value| value.as_u64().map(|at| at as usize).filter(|&at| at < places.len());
    let links = file.get("links")?.as_array()?.iter().map(|link| pair(link, index)).collect::<Option<Vec<_>>>()?;
    let act = |value: &Value| {
        Some(Act {
            scenario: code(value.get("scenario")?)? as u32,
            at: place(value.get("at")?)?,
            heading: number(value.get("heading")?)?,
            seconds: pair(value.get("seconds")?, Value::as_f64)?,
            hours: pair(value.get("hours")?, |hour| hour.as_u64().map(|hour| hour as u32))?,
            stand: index(value.get("stand")?)?,
        })
    };
    let person = |value: &Value| {
        let acts = value.get("does")?.as_array()?.iter().map(act).collect::<Option<Vec<_>>>()?;
        let model = code(value.get("model")?)?;
        (!acts.is_empty()).then_some(Person { model, acts, phase: Phase::Away, ped: [0; 2], act: 0, seconds: 0.0, refused: 0, restarted: 0 })
    };
    let people = file.get("people")?.as_array()?.iter().map(person).collect::<Option<Vec<_>>>()?;
    Some(Household { name: name.into(), middle: place(file.get("middle")?)?, places, links, people, here: false, empty: false })
}

/// Reads who lives where, for the interiors that are there.
pub fn prepare(mod_dir: &Path) {
    let mut households = Vec::new();
    for (folder, ending) in [("people", ".json"), ("recipes", ".people.json")] {
        for path in std::fs::read_dir(mod_dir.join(folder)).into_iter().flatten().flatten().map(|entry| entry.path()) {
            let Some(name) = path.file_name().and_then(|name| name.to_str()).and_then(|name| name.strip_suffix(ending)) else { continue };
            if households.iter().any(|known: &Household| known.name == name) || !mod_dir.join(format!("interiors/{name}.json")).is_file() {
                continue;
            }
            let file = std::fs::read(&path).ok().and_then(|bytes| serde_json::from_slice(&bytes).ok());
            match file.and_then(|file: Value| household(name, &file)) {
                Some(found) => households.push(found),
                None => log::warn(&format!("{name}: who lives there cannot be read from {}", path.display())),
            }
        }
    }
    if !households.is_empty() {
        let count: usize = households.iter().map(|household| household.people.len()).sum();
        log::info(&format!("{count} people live in {} interiors", households.len()));
    }
    TOWN.lock().unwrap_or_else(|broken| broken.into_inner()).households = households;
}

fn apart(one: Place, other: Place) -> f32 {
    one.iter().zip(other).map(|(a, b)| (a - b) * (a - b)).sum::<f32>().sqrt()
}

/// The shortest way over the links, the next place last; none if there is none.
fn way(places: &[Place], links: &[[usize; 2]], from: usize, to: usize) -> Option<Vec<usize>> {
    let mut best = vec![(f32::INFINITY, usize::MAX); places.len()];
    let mut todo = BinaryHeap::from([(std::cmp::Reverse(0u32), to)]);
    best[to] = (0.0, to);
    while let Some((_, at)) = todo.pop() {
        for next in links.iter().filter_map(|&[a, b]| if a == at { Some(b) } else { (b == at).then_some(a) }) {
            let length = best[at].0 + apart(places[at], places[next]);
            if length < best[next].0 {
                best[next] = (length, at);
                todo.push((std::cmp::Reverse((length * 100.0) as u32), next));
            }
        }
    }
    let mut steps = vec![from];
    while *steps.last()? != to {
        let next = best[*steps.last()?].1;
        if next == usize::MAX {
            return None;
        }
        steps.push(next);
    }
    steps.reverse();
    Some(steps)
}

fn is_time(hours: [u32; 2], hour: u32) -> bool {
    let [from, until] = hours;
    match from.cmp(&until) {
        std::cmp::Ordering::Less => (from..until).contains(&hour),
        std::cmp::Ordering::Equal => true,
        std::cmp::Ordering::Greater => hour >= from || hour < until,
    }
}

/// The next thing after `now` that is for this hour and that nobody else is at, or else `now` again.
fn next_act(acts: &[Act], now: usize, hour: u32, taken: &[Place]) -> usize {
    let free = |act: &Act| taken.iter().all(|&place| apart(place, act.at) > 0.5);
    (1..=acts.len()).map(|step| (now + step) % acts.len()).find(|&at| is_time(acts[at].hours, hour) && free(&acts[at])).unwrap_or(now)
}

/// Whether somebody is where one does this: on the seat or the bed, or on the floor at the place where one stands. The game makes people a metre too
/// high, and now and then leaves them there. Of somebody who lies it gives a place a metre above the bed.
fn is_settled(act: &Act, stand: Place, now: Place) -> bool {
    let above = act.at[2] - (stand[2] - UPRIGHT);
    let near = |height: f32, most: f32| (now[2] - height).abs() < most;
    if above <= OFF_THE_FLOOR {
        return near(act.at[2] + UPRIGHT, 0.45);
    }
    let beside = apart([now[0], now[1], 0.0], [act.at[0], act.at[1], 0.0]);
    beside < 0.4 && (near(act.at[2], 0.45) || above >= A_BED && near(act.at[2] + UPRIGHT, 0.15))
}

fn float(value: f32) -> u64 {
    u64::from(value.to_bits())
}

/// Two values of four bytes in one of eight.
fn two(low: u32, high: u32) -> u64 {
    u64::from(low) | u64::from(high) << 32
}

/// The game's calls, for one person.
struct Ped([u64; 2]);

impl Ped {
    /// # Safety
    /// On the script thread; the values after the person must be what the native takes.
    unsafe fn call<const N: usize>(&self, native: u64, values: &[u64]) -> [u64; N] {
        let all: Vec<u64> = self.0.iter().chain(values).copied().collect();
        // SAFETY: the caller's.
        unsafe { Natives.call::<N>(native, &all) }.unwrap_or([0; N])
    }

    /// # Safety
    /// As [`Self::call`].
    unsafe fn says(&self, native: u64, values: &[u64]) -> bool {
        // SAFETY: the caller's.
        let [answer] = unsafe { self.call::<1>(native, values) };
        answer as u8 != 0
    }

    /// # Safety
    /// On the script thread.
    unsafe fn at(&self) -> Place {
        // SAFETY: the caller's; the value is a flag.
        let [xy, z] = unsafe { self.call::<2>(GET_ENTITY_COORDS, &[1]) };
        [xy as u32, (xy >> 32) as u32, z as u32].map(f32::from_bits)
    }

    /// At once, with the middle of the body there.
    ///
    /// # Safety
    /// On the script thread.
    unsafe fn put(&self, place: Place) {
        let [x, y, z] = place.map(f32::to_bits);
        // SAFETY: the caller's; a 16-byte place, and flags.
        unsafe { self.call::<1>(SET_ENTITY_COORDS_NO_OFFSET, &[two(x, y), u64::from(z), 0, 0, 0, 0]) };
    }

    /// # Safety
    /// On the script thread.
    unsafe fn start(&self, act: &Act) {
        let [x, y, z] = act.at.map(f32::to_bits);
        let forever = u64::from(u32::MAX);
        // SAFETY: the caller's; a scenario's name, a 16-byte place, the direction, for how long, not from a seat, at once.
        unsafe { self.call::<1>(TASK_START_SCENARIO_AT_POSITION, &[u64::from(act.scenario), two(x, y), u64::from(z), float(act.heading), forever, 0, 1, 0, float(-1.0), 0]) };
    }

    /// # Safety
    /// On the script thread.
    unsafe fn walk_to(&self, place: Place) {
        let [x, y, z] = place.map(f32::to_bits);
        let limit = (LEG * 1000.0) as u32;
        // SAFETY: the caller's; one block of 80 bytes: the place, the speed, for how long, a flag, the direction at the end (none), how near.
        unsafe { self.call::<1>(TASK_GO_STRAIGHT_TO_COORD, &[two(x, y), u64::from(z), two(WALK.to_bits(), limit), two(0, 40000f32.to_bits()), float(0.25), 0, 0, 0, 0, 0]) };
    }

    /// beside: where one stands next to the thing one does, unless one walks.
    ///
    /// # Safety
    /// On the script thread.
    unsafe fn be_afraid(&self, player: [u64; 2], act: &Act, beside: Option<Place>, aimed_at: bool) {
        let long = ((AFRAID + 5.0) * 1000.0) as u64;
        let above = beside.map_or(0.0, |beside| act.at[2] - (beside[2] - 1.0));
        // SAFETY: the caller's; what the natives take is with their names above: for how long, of whom, and flags.
        unsafe {
            self.call::<1>(CLEAR_PED_TASKS_IMMEDIATELY, &[1, 1]);
            match beside {
                Some(_) if (OFF_THE_FLOOR..A_BED).contains(&above) => {
                    return self.start(&Act { scenario: COWER_CHAIR, at: act.at, heading: act.heading, seconds: act.seconds, hours: act.hours, stand: act.stand });
                }
                Some(beside) if above >= A_BED => {
                    self.put(beside);
                }
                _ => {}
            }
            if aimed_at {
                self.call::<1>(TASK_HANDS_UP, &[long, player[0], player[1], u64::from(u32::MAX), 0]);
            } else {
                self.call::<1>(TASK_COWER, &[long, player[0], player[1], 0]);
            }
        }
    }

    /// # Safety
    /// On the script thread.
    unsafe fn delete(&self) {
        let mut handle = self.0;
        // SAFETY: the caller's; the native takes the address of a handle, and clears it.
        unsafe { Natives.call::<1>(DELETE_PED, &[&raw mut handle as u64]) };
    }
}

impl Person {
    /// # Safety
    /// On the script thread.
    unsafe fn go(&mut self) {
        let ped = Ped(self.ped);
        // SAFETY: the caller's; only for one that is there.
        unsafe {
            if self.ped != [0; 2] && ped.says(DOES_ENTITY_EXIST, &[]) {
                ped.delete();
            }
        }
        (self.ped, self.refused, self.restarted) = ([0; 2], 0, 0);
        self.to(Phase::Away);
    }

    /// With what they do, for the first time.
    ///
    /// # Safety
    /// On the script thread, with somebody whom the game has just made.
    unsafe fn begin(&mut self, made: [u64; 2], places: &[Place], name: &str, at: usize, random: &mut u64) {
        self.ped = made;
        let (ped, act) = (Ped(made), &self.acts[self.act]);
        // SAFETY: the caller's; flags, and what the natives take.
        unsafe {
            ped.call::<1>(SET_ENTITY_VISIBLE, &[1]);
            ped.call::<1>(SET_ENTITY_AS_MISSION_ENTITY, &[1, 1]);
            ped.put(places[act.stand]);
            ped.start(act);
        }
        log::debug(&format!("{name}: person {at} is there, with thing {}", self.act));
        let long = between(random, act.seconds);
        self.to(Phase::Doing(long));
    }

    fn not_made(&mut self, name: &str, at: usize, why: &str) {
        self.refused += 1;
        if self.refused < TRIES {
            log::debug(&format!("{name}: person {at} could not be made{why}; again"));
            self.to(Phase::Loading);
        } else {
            log::warn(&format!("{name}: person {at} could not be made in {TRIES} times{why}"));
            self.to(Phase::LeftAlone);
        }
    }

    fn to(&mut self, phase: Phase) {
        (self.phase, self.seconds) = (phase, 0.0);
    }
}

/// Somebody whom the game made for this place after all: it puts people a metre above where they were asked for, and there they hang until they have
/// something to do. ours: those who have.
///
/// # Safety
/// On the script thread.
unsafe fn late_one(stand: Place, ours: &[[u64; 2]]) -> Option<[u64; 2]> {
    let [x, y, z] = [stand[0], stand[1], stand[2] + UPRIGHT].map(f32::to_bits);
    // SAFETY: the caller's; what the natives take is with their names above.
    unsafe {
        let [set] = Natives.call::<1>(CREATE_ITEMSET, &[1])?;
        let set = u64::from(set as u32);
        Natives.call::<1>(GET_ENTITIES_NEAR_POINT, &[two(x, y), u64::from(z), float(1.0), set, 1]);
        let count = Natives.call::<1>(GET_ITEMSET_SIZE, &[set]).map_or(0, |[count]| count as u32).min(40);
        let mut found = None;
        for at in 0..u64::from(count) {
            let Some([item]) = Natives.call::<1>(GET_INDEXED_ITEM_IN_ITEMSET, &[at, set]) else { break };
            let Some(ped) = Natives.call::<2>(GET_PED_FROM_INDEXED_ITEM, &[u64::from(item as u32)]) else { break };
            if ped != [0; 2] && !ours.contains(&ped) && hangs_above(Ped(ped).at(), stand) {
                found = Some(ped);
                break;
            }
        }
        Natives.call::<1>(DESTROY_ITEMSET, &[set]);
        found
    }
}

/// Whether somebody new is the one who was asked for at this place.
fn is_for(now: Place, stand: Place) -> bool {
    apart([now[0], now[1], 0.0], [stand[0], stand[1], 0.0]) < 0.3 && (now[2] - stand[2]).abs() < 1.5
}

fn hangs_above(now: Place, stand: Place) -> bool {
    apart([now[0], now[1], 0.0], [stand[0], stand[1], 0.0]) < 0.3 && (now[2] - stand[2] - UPRIGHT).abs() < 0.3
}

fn between(random: &mut u64, [least, most]: [f64; 2]) -> f64 {
    *random ^= *random << 13;
    *random ^= *random >> 7;
    *random ^= *random << 17;
    least + (most - least) * (*random >> 11) as f64 / (1u64 << 53) as f64
}

/// Every frame.
///
/// # Safety
/// On the script thread, with the player in the world.
pub unsafe fn keep(player: [u64; 2], seconds: f64) {
    let mut town = TOWN.lock().unwrap_or_else(|broken| broken.into_inner());
    town.seconds += seconds;
    if town.households.iter().any(|household| household.here) {
        // SAFETY: the caller's; the native takes a person.
        town.shot |= unsafe { Ped(player).says(IS_PED_SHOOTING, &[]) };
    }
    if town.households.is_empty() || town.seconds < SECONDS_BETWEEN_LOOKS {
        return;
    }
    let (passed, shot) = (std::mem::take(&mut town.seconds), std::mem::take(&mut town.shot));
    // SAFETY: the caller's, here and below; what the natives take is with their names above.
    let (you, hour) = unsafe { (Ped(player).at(), Natives.call::<1>(GET_CLOCK_HOURS, &[]).map_or(12, |[hour]| hour as u32)) };
    let Town { households, random, .. } = &mut *town;
    for household in households {
        let distance = apart(you, household.middle);
        if household.here && distance > FAR {
            // SAFETY: as above.
            unsafe { household.leave() };
        } else if !household.here && distance < NEAR {
            household.arrive();
        }
        if household.here && !household.empty {
            // SAFETY: as above.
            unsafe { household.live((player, you, shot), hour, passed, random) };
        }
    }
    let there = |household: &Household| {
        let peds: Vec<[u64; 2]> = household.people.iter().map(|person| person.ped).filter(|ped| *ped != [0; 2]).collect();
        (!peds.is_empty()).then(|| (household.name.clone(), peds))
    };
    *THERE.lock().unwrap_or_else(|broken| broken.into_inner()) = town.households.iter().filter_map(there).collect();
}

/// The player is another one, as after loading a save: the people are gone with the world they were in, or go now.
///
/// # Safety
/// On the script thread.
pub unsafe fn start_over() {
    let mut town = TOWN.lock().unwrap_or_else(|broken| broken.into_inner());
    for household in town.households.iter_mut().filter(|household| household.here) {
        // SAFETY: the caller's.
        unsafe { household.leave() };
    }
}

impl Household {
    /// The player comes near.
    fn arrive(&mut self) {
        self.here = true;
        self.empty = are_out(&self.name);
        if self.empty {
            log::debug(&format!("{}: another mod says that nobody is at home", self.name));
        }
    }

    /// # Safety
    /// On the script thread.
    unsafe fn leave(&mut self) {
        self.here = false;
        let ours: Vec<[u64; 2]> = self.people.iter().map(|person| person.ped).filter(|ped| *ped != [0; 2]).collect();
        for person in &mut self.people {
            // SAFETY: the caller's.
            unsafe {
                if let Some(late) = (person.phase == Phase::Late || person.refused > 0).then(|| late_one(self.places[person.acts[person.act].stand], &ours)).flatten() {
                    if person.ped == [0; 2] {
                        person.ped = late;
                    } else {
                        Ped(late).delete();
                    }
                }
                person.go();
            }
        }
        log::debug(&format!("{}: the player is far, so the people are gone", self.name));
    }

    /// # Safety
    /// On the script thread.
    unsafe fn live(&mut self, (player, you, shot): ([u64; 2], Place, bool), hour: u32, passed: f64, random: &mut u64) {
        for at in 0..self.people.len() {
            let taken: Vec<Place> = self.people.iter().enumerate().filter(|(other, person)| *other != at && person.ped != [0; 2]).map(|(_, person)| person.acts[person.act].at).collect();
            let ours: Vec<[u64; 2]> = self.people.iter().map(|person| person.ped).filter(|ped| *ped != [0; 2]).chain([player]).collect();
            let (places, links, name) = (&self.places, &self.links, &self.name);
            let person = &mut self.people[at];
            person.seconds += passed;
            let floors = (places[person.acts[person.act].stand][2] - you[2]).abs();
            if person.phase == Phase::Away && floors < FLOOR_NEAR {
                person.to(Phase::Loading);
            } else if !matches!(person.phase, Phase::Away | Phase::Late) && floors > FLOOR_FAR {
                log::debug(&format!("{name}: person {at} is on another floor, so not there"));
                // SAFETY: the caller's.
                unsafe { person.go() };
            }
            let ped = Ped(person.ped);
            // SAFETY: the caller's; what the natives take is with their names above.
            unsafe {
                if person.ped != [0; 2] && person.phase != Phase::LeftAlone {
                    let gone = !ped.says(DOES_ENTITY_EXIST, &[]);
                    if gone || ped.says(IS_ENTITY_DEAD, &[]) || ped.says(IS_PED_FLEEING, &[]) || ped.says(IS_PED_RAGDOLL, &[]) || ped.says(IS_PED_IN_COMBAT, &player) {
                        log::debug(&format!("{name}: person {at} is left to the game"));
                        person.to(Phase::LeftAlone);
                    }
                }
                if !matches!(person.phase, Phase::Away | Phase::Loading | Phase::Late | Phase::LeftAlone) {
                    let aimed_at = Natives.call::<1>(IS_PLAYER_FREE_AIMING_AT_ENTITY, &[0, person.ped[0], person.ped[1]]).is_some_and(|[so]| so as u8 != 0);
                    let now = ped.at();
                    if aimed_at || shot && apart(you, now) < EARSHOT {
                        if person.phase != Phase::Afraid {
                            log::debug(&format!("{name}: person {at} is afraid"));
                            let act = &person.acts[person.act];
                            let walks = matches!(person.phase, Phase::Walking(_));
                            ped.be_afraid(player, act, (!walks).then_some(places[act.stand]), aimed_at);
                        }
                        person.to(Phase::Afraid);
                    }
                }
                match &mut person.phase {
                    Phase::Away | Phase::LeftAlone => {}
                    Phase::Loading => {
                        if person.seconds <= passed {
                            Natives.call::<1>(REQUEST_MODEL, &[person.model, 0]);
                        }
                        let loaded = Natives.call::<1>(HAS_MODEL_LOADED, &[person.model]).is_some_and(|[loaded]| loaded as u8 != 0);
                        if !loaded && person.seconds < PATIENCE {
                            continue;
                        }
                        let any = between(random, [0.0, person.acts.len() as f64]) as usize;
                        person.act = next_act(&person.acts, any.min(person.acts.len() - 1), hour, &taken);
                        let act = &person.acts[person.act];
                        let made = if loaded { vicehook::spawn_ped(person.model, places[act.stand], act.heading) } else { None };
                        Natives.call::<1>(SET_MODEL_AS_NO_LONGER_NEEDED, &[person.model]);
                        // After a request that took too long, the next one for the same model may be answered with the person of that request.
                        let right = made.is_some_and(|made| !ours.contains(&made) && Ped(made).says(DOES_ENTITY_EXIST, &[]) && is_for(Ped(made).at(), places[act.stand]));
                        if made.is_some() && !right {
                            log::debug(&format!("{name}: somebody else was given for person {at}"));
                        }
                        match made.filter(|_| right) {
                            Some(made) => person.begin(made, places, name, at, random),
                            None if loaded => person.to(Phase::Late),
                            None => person.not_made(name, at, ", for the model did not load"),
                        }
                    }
                    Phase::Late => {
                        if let Some(made) = late_one(places[person.acts[person.act].stand], &ours) {
                            log::debug(&format!("{name}: person {at} came late, after {:.1} s", person.seconds));
                            person.begin(made, places, name, at, random);
                        } else if person.seconds > LATE {
                            person.not_made(name, at, "");
                        }
                    }
                    Phase::Afraid if person.seconds >= AFRAID => {
                        // On with the next thing, from the nearest place.
                        let now = ped.at();
                        let near = (0..places.len()).min_by(|&a, &b| apart(places[a], now).total_cmp(&apart(places[b], now))).unwrap_or(0);
                        ped.call::<1>(CLEAR_PED_TASKS_IMMEDIATELY, &[1, 1]);
                        person.act = next_act(&person.acts, person.act, hour, &taken);
                        let steps = way(places, links, near, person.acts[person.act].stand).unwrap_or_else(|| vec![near]);
                        ped.walk_to(places[near]);
                        log::debug(&format!("{name}: person {at} is calm again"));
                        person.to(Phase::Walking(steps));
                    }
                    Phase::Afraid => {}
                    Phase::Doing(long) if person.seconds >= *long => {
                        let next = next_act(&person.acts, person.act, hour, &taken);
                        if next == person.act {
                            person.seconds = 0.0;
                            continue;
                        }
                        let (from, to) = (person.acts[person.act].stand, person.acts[next].stand);
                        let Some(steps) = way(places, links, from, to) else {
                            // On another storey: over there at once, but not before the player's eyes.
                            if apart(you, ped.at()) < IN_SIGHT || apart(you, places[to]) < IN_SIGHT {
                                person.seconds = 0.0;
                                continue;
                            }
                            ped.call::<1>(CLEAR_PED_TASKS_IMMEDIATELY, &[1, 1]);
                            person.act = next;
                            ped.start(&person.acts[next]);
                            log::debug(&format!("{name}: person {at} is at thing {next}, on another storey"));
                            person.to(Phase::Doing(between(random, person.acts[next].seconds)));
                            continue;
                        };
                        ped.call::<1>(SET_PED_SHOULD_PLAY_NORMAL_SCENARIO_EXIT, &[]);
                        if let Some(&first) = steps.last() {
                            ped.walk_to(places[first]);
                        }
                        log::debug(&format!("{name}: person {at} goes to thing {next}, in {} steps", steps.len()));
                        person.act = next;
                        person.to(Phase::Walking(steps));
                    }
                    Phase::Doing(_) if person.seconds >= SETTLED && person.seconds - passed < SETTLED && person.restarted < TRIES => {
                        let act = &person.acts[person.act];
                        let now = ped.at();
                        if !is_settled(act, places[act.stand], now) {
                            person.restarted += 1;
                            log::debug(&format!("{name}: person {at} is at {now:.1?} instead of doing thing {}; again", person.act));
                            ped.call::<1>(CLEAR_PED_TASKS_IMMEDIATELY, &[1, 1]);
                            if person.restarted > 1 && person.acts.len() > 1 {
                                // This one will not do it: something else.
                                person.act = next_act(&person.acts, person.act, hour, &taken);
                            }
                            let act = &person.acts[person.act];
                            ped.put(places[act.stand]);
                            ped.start(act);
                            person.seconds = 0.0;
                        }
                    }
                    Phase::Doing(_) => {}
                    Phase::Walking(steps) => {
                        let Some(&next) = steps.last() else { continue };
                        let now = ped.at();
                        if person.seconds > GETTING_UP && (now[2] - places[next][2]).abs() > OFF_THE_FLOOR {
                            // Still on the seat, for the game has no way to get up from there.
                            ped.call::<1>(CLEAR_PED_TASKS_IMMEDIATELY, &[1, 1]);
                            ped.put(places[next]);
                            log::debug(&format!("{name}: person {at} was still at {now:.1?}, and is put beside it"));
                            continue;
                        }
                        let near = apart([now[0], now[1], 0.0], [places[next][0], places[next][1], 0.0]) < ARRIVED;
                        if !near && person.seconds < LEG {
                            continue;
                        }
                        if !near {
                            log::debug(&format!("{name}: person {at} did not reach place {next}, but {now:.1?}"));
                        }
                        steps.pop();
                        match steps.last() {
                            Some(&after) => {
                                ped.walk_to(places[after]);
                                person.seconds = 0.0;
                            }
                            None => {
                                let act = &person.acts[person.act];
                                ped.start(act);
                                let long = between(random, act.seconds);
                                person.to(Phase::Doing(long));
                            }
                        }
                    }
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const FILE: &str = r#"{"middle": [0, 0, 1], "places": [[0, 0, 1], [3, 0, 1], [3, 4, 1], [0, 4, 1]], "links": [[0, 1], [1, 2], [2, 3]],
        "people": [{"model": "0x1d63d3e6b1e6e2b1", "does": [
            {"scenario": "0x12345678", "at": [0, 1, 1], "heading": 1.5, "seconds": [10, 20], "hours": [22, 7], "stand": 0},
            {"scenario": "0x9", "at": [3, 5, 1], "heading": 0, "seconds": [10, 20], "hours": [7, 22], "stand": 2},
            {"scenario": "0xA", "at": [0, 5, 1], "heading": 0, "seconds": [10, 20], "hours": [0, 0], "stand": 3}]}]}"#;

    #[test]
    fn who_lives_there_is_read() {
        let home = household("int_a", &serde_json::from_str(FILE).unwrap()).unwrap();
        assert_eq!((home.people[0].model, home.people[0].acts[0].scenario), (0x1D63_D3E6_B1E6_E2B1, 0x1234_5678));
        let wrong = FILE.replace("\"stand\": 3", "\"stand\": 4");
        assert!(household("int_a", &serde_json::from_str(&wrong).unwrap()).is_none(), "a place that is not there");
    }

    #[test]
    fn who_is_out_stays_out_while_the_player_is_near() {
        let mut home = household("int_out", &serde_json::from_str(FILE).unwrap()).unwrap();
        home.arrive();
        send_out("int_out", true);
        assert!(home.here && !home.empty, "who is there does not go before the player's eyes");
        home.arrive();
        assert!(home.empty);
        send_out("int_out", true);
        send_out("int_out", false);
        assert!(home.empty, "and nobody comes");
        home.arrive();
        assert!(!home.empty && !are_out("int_out"));
    }

    #[test]
    fn the_way_goes_over_the_links() {
        let home = household("int_a", &serde_json::from_str(FILE).unwrap()).unwrap();
        assert_eq!(way(&home.places, &home.links, 0, 3), Some(vec![3, 2, 1, 0]));
        assert_eq!(way(&home.places, &home.links, 2, 2), Some(vec![2]));
        assert_eq!(way(&home.places, &[[0, 1]], 0, 3), None);
    }

    #[test]
    fn what_comes_next_is_for_the_hour_and_free() {
        let home = household("int_a", &serde_json::from_str(FILE).unwrap()).unwrap();
        let acts = &home.people[0].acts;
        assert!(is_time([22, 7], 23) && is_time([22, 7], 3) && !is_time([22, 7], 7) && is_time([0, 0], 12));
        assert_eq!(next_act(acts, 0, 12, &[]), 1);
        assert_eq!(next_act(acts, 1, 12, &[]), 2);
        assert_eq!(next_act(acts, 2, 12, &[]), 1);
        assert_eq!(next_act(acts, 2, 12, &[[3.0, 5.0, 1.0]]), 2, "somebody is there, so the same again");
        assert_eq!(next_act(acts, 2, 3, &[]), 0);
    }

    #[test]
    fn who_hangs_in_the_air_is_seen() {
        let act = |z| Act { scenario: 1, at: [0.0, 1.0, z], heading: 0.0, seconds: [1.0, 2.0], hours: [0, 0], stand: 0 };
        let (floor, seat, bed) = (act(5.0), act(5.46), act(5.86));
        let settled = |act: &Act, y, z| is_settled(act, [0.0, 0.0, 6.0], [0.0, y, z]);
        assert!(settled(&floor, 1.0, 6.0) && settled(&seat, 1.0, 5.47) && settled(&bed, 1.0, 6.97));
        assert!(!settled(&floor, 1.0, 7.0) && !settled(&seat, 1.0, 7.0) && !settled(&seat, 0.0, 6.0) && !settled(&bed, 0.0, 6.0));
    }

    #[test]
    fn who_was_asked_for_is_at_the_place() {
        assert!(is_for([3.05, 0.0, 2.0], [3.0, 0.0, 1.0]) && is_for([3.0, 0.0, 1.0], [3.0, 0.0, 1.0]) && !is_for([4.0, 0.0, 2.0], [3.0, 0.0, 1.0]));
    }

    #[test]
    fn who_comes_late_hangs_above_the_place() {
        assert!(hangs_above([3.05, 0.0, 2.0], [3.0, 0.0, 1.0]) && !hangs_above([3.0, 0.0, 1.0], [3.0, 0.0, 1.0]) && !hangs_above([3.5, 0.0, 2.0], [3.0, 0.0, 1.0]));
    }

    #[test]
    fn chance_stays_between() {
        let mut random = 1;
        assert!((0..1000).all(|_| (5.0..=9.0).contains(&between(&mut random, [5.0, 9.0]))));
    }
}
