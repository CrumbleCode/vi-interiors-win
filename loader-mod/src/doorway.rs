//! Opens a doorway in a stock building for the interior behind it, in memory only.
//!
//! - Seen: the game's own model swap shows the pack's copy of the building, which lacks the fake door.
//! - Felt: the pieces of the fake door, its frame and threshold in the building's collision move sideways into the solid wall beside it. Moving their
//!   corners keeps the collision valid, which removing them would not.
//! - Seen into: the building's occluder, a rough solid shape that hides what is behind it from a camera outside, sinks
//!   underground. It runs through the inside of the building, so it would hide the room. Its triangles must stay as they
//!   are: the game finds the shape's upright fans by them, and crashes when there are none.

use std::sync::atomic::{AtomicBool, Ordering};

use pengvin_mod::{Host, LogLevel};

const CREATE_MODEL_SWAP: u64 = 0xDF49_0A53_EF4D_DE7C;
const REMOVE_MODEL_SWAP: u64 = 0x5EB3_47E8_7DB1_E3D9;
const PLAYER_PED_ID: u64 = 0x6471_F11F_F69D_8A77;
const GET_ENTITY_COORDS: u64 = 0x6C66_0BB2_5792_A0F9;

/// `(name, index out, flag)`: the loaded definition of a model, or null.
const FIND_MODEL: usize = 0xB_F810;

/// The store of map collision files, laid out as the map store. Its files are pointers, null when not loaded.
const COLLISION_STORE: usize = 0xAAD_3DA0;
const STORE_FILES: usize = 0x38;

/// A loaded map file: its entry's first pointer leads to a header with the file's address here.
const MAP_FILE_SIZE: usize = 0x30;
const HEADER_FILE: usize = 0x38;

/// Metres from the building. The pack stays loaded to 120 m round it, so the swap is always gone before its model is.
const SHOW_WITHIN: f32 = 95.0;
const HIDE_BEYOND: f32 = 105.0;
/// Metres round the building's origin in which the swap looks for it.
const SWAP_RADIUS: f32 = 3.0;

/// The pieces of the old doorway in one collision file: their corners as stored, 16-bit steps on each axis.
struct Panel {
    file: u64,
    /// Where the file's corner list starts.
    corners_at: usize,
    shift: [i16; 3],
    corners: &'static [(u16, [i16; 3])],
}

/// The farmhouse `ma_sfm_11_frm_house_01` and its south door. The panels are printed by doorway_panels.py.
const POSITION: [f32; 3] = [-2913.33, -1724.16, 4.437];
const BUILDING: u64 = u64::from_le_bytes([0x9A, 0x3A, 0xA9, 0xE6, 0x8C, 0x53, 0x93, 0xAC]);
const CUTOUT: u64 = u64::from_le_bytes([0xA3, 0x22, 0xC5, 0xC2, 0x7A, 0xC0, 0x80, 0x45]);
#[rustfmt::skip]
const PANELS: [Panel; 3] = [
    Panel {
        file: u64::from_le_bytes([0x01, 0x70, 0xA5, 0xB1, 0xD4, 0xED, 0x90, 0x4D]),
        corners_at: 176,
        shift: [-2210, -783, 0],
        corners: &[
            (1538, [19035, 9168, -24067]), (1539, [19035, 9127, 4805]), (1540, [19046, 9026, 4805]),
            (1541, [19047, 9026, 4234]), (1545, [19097, 9190, -12140]), (1546, [19099, 9153, 4239]),
            (1547, [19100, 9192, -24066]), (1548, [19100, 9147, 4810]), (1549, [19100, 9148, 2971]),
            (1550, [19101, 9173, -24066]), (1551, [19101, 9145, 4239]), (1553, [19110, 9092, -24070]),
            (1561, [19262, 9207, 4241]), (1562, [19262, 9244, -24064]), (1563, [19307, 9238, 2539]),
            (1564, [19307, 9258, -11704]), (1565, [19309, 9237, 2514]), (1566, [19309, 9258, -11678]),
            (1567, [19354, 9287, 2107]), (1568, [19358, 9268, -11268]), (1584, [19553, 9358, 2167]),
            (1585, [19560, 9315, -11324]), (1590, [19627, 9383, -11323]), (1591, [19630, 9339, 2168]),
            (1613, [19828, 9455, 2170]), (1614, [19835, 9412, -11321]), (1618, [19901, 9481, -11320]),
            (1620, [19904, 9437, 2171]), (1635, [20100, 9551, 2173]), (1636, [20106, 9509, -11318]),
            (1644, [20173, 9577, -11317]), (1645, [20176, 9533, 2174]), (1669, [20372, 9647, -11256]),
            (1671, [20372, 9626, 2119]), (1675, [20422, 9631, 2528]), (1676, [20422, 9652, -11664]),
            (1677, [20423, 9632, 2552]), (1678, [20423, 9653, -11691]), (1687, [20471, 9678, -24050]),
            (1688, [20472, 9632, 4255]), (1699, [20618, 9710, -12122]), (1700, [20618, 9728, -24048]),
            (1701, [20619, 9688, 4257]), (1702, [20619, 9690, 2989]), (1703, [20619, 9725, -24048]),
            (1704, [20619, 9685, 4257]), (1705, [20630, 9587, 4824]), (1711, [20683, 9708, 4828]),
            (1712, [20683, 9709, 4254]), (1713, [20693, 9652, -24051]), (1714, [20694, 9608, 4825]),
        ],
    },
    Panel {
        file: u64::from_le_bytes([0xBF, 0x5F, 0x24, 0x73, 0xCC, 0xE7, 0xD3, 0x2E]),
        corners_at: 24032,
        shift: [-1511, -273, 0],
        corners: &[
            (204, [8942, 2406, -19098]), (205, [8944, 2382, 4373]), (214, [9982, 2579, 4390]), (215, [9983, 2585, -19083]),
        ],
    },
    Panel {
        file: u64::from_le_bytes([0xE0, 0x59, 0x6B, 0x2C, 0xAF, 0x07, 0xDB, 0x24]),
        corners_at: 43920,
        shift: [-1581, -400, 0],
        corners: &[
            (633, [4394, 20512, -14951]), (640, [4454, 20127, -13954]), (641, [4454, 20128, -13934]),
            (661, [4715, 20270, -4569]), (665, [4818, 20296, -4387]), (694, [5811, 20868, -13935]),
            (698, [5870, 20484, -14950]), (699, [5871, 20484, -14932]),
        ],
    },
];

/// The building's occluder, in the map file that holds it: its points, x, y and z each, then its triangles.
const OCCLUDER_FILE: u64 = u64::from_le_bytes([0x0B, 0xBA, 0x51, 0x05, 0xEA, 0xB6, 0x88, 0x8E]);
const OCCLUDER_AT: usize = 1952;
const OCCLUDER_POINTS: usize = 33;
/// Its first point as stored, as bits, and its triangles: they tell that this is the shape meant here.
const FIRST_POINT: [u32; 3] = [0xC53640FB, 0xC4D77DB3, 0x406E4C16];
#[rustfmt::skip]
const TRIANGLES: [u8; 81] = [
    0, 1, 2, 0, 3, 4, 0, 4, 5, 0, 5, 6, 0, 6, 7, 0, 7, 8, 0, 8, 9, 0, 9, 10, 0, 1, 11,
    0, 12, 13, 0, 13, 14, 0, 14, 15, 0, 15, 16, 0, 16, 17, 0, 1, 18, 0, 19, 20, 0, 20, 21, 0, 21, 22,
    0, 22, 23, 0, 23, 24, 0, 1, 25, 0, 26, 27, 0, 27, 28, 0, 28, 29, 0, 29, 30, 0, 30, 31, 0, 31, 32,
];
/// Metres the occluder goes down: far below any floor, out of every line of sight.
const SINK: f32 = 60.0;

/// Whether the building is swapped now.
static SWAPPED: AtomicBool = AtomicBool::new(false);

/// Keeps the doorway open; call it now and then from the script thread, with the player in the world.
pub fn update(host: &Host) {
    for panel in &PANELS {
        // SAFETY: the script thread, in the build that `init` checked.
        if unsafe { open_panel(host.title_base(), panel) } {
            host.log(LogLevel::Info, &format!("doorway: opened the collision file {:016x}", panel.file.swap_bytes()));
        }
    }
    // SAFETY: as above.
    if unsafe { sink_occluder(host.title_base()) } {
        host.log(LogLevel::Info, "doorway: the building no longer hides its inside");
    }
    update_swap(host);
}

fn update_swap(host: &Host) {
    let Some(distance) = player_distance(host) else { return };
    let swapped = SWAPPED.load(Ordering::Relaxed);
    if swapped && distance > HIDE_BEYOND {
        swap_model(host, REMOVE_MODEL_SWAP);
        SWAPPED.store(false, Ordering::Relaxed);
        host.log(LogLevel::Info, "doorway: the stock building is back");
        return;
    }
    if swapped || distance > SHOW_WITHIN || !model_is_loaded(host.title_base(), CUTOUT) {
        return;
    }
    swap_model(host, CREATE_MODEL_SWAP);
    SWAPPED.store(true, Ordering::Relaxed);
    host.log(LogLevel::Info, "doorway: the building is shown without its fake door");
}

fn player_distance(host: &Host) -> Option<f32> {
    let natives = host.natives();
    // SAFETY: the script thread; the first takes nothing, the other the entity it returns, a 16-byte handle, and a flag.
    let [xy, z] = unsafe {
        let [low, high] = natives.call::<2>(PLAYER_PED_ID, &[])?;
        natives.call::<2>(GET_ENTITY_COORDS, &[low, high, 1])?
    };
    let at = [xy as u32, (xy >> 32) as u32, z as u32].map(f32::from_bits);
    Some(at.iter().zip(POSITION).map(|(a, b)| (a - b) * (a - b)).sum::<f32>().sqrt())
}

/// Creates or removes the swap; both take the same values.
fn swap_model(host: &Host, native: u64) {
    let [x, y, z] = POSITION.map(|v| u64::from(v.to_bits()));
    let values = [x | y << 32, z, u64::from(SWAP_RADIUS.to_bits()), BUILDING, CUTOUT, 1];
    // SAFETY: the script thread; a 16-byte position, a radius, two model names and a flag.
    unsafe { host.natives().call_void(native, &values) };
}

fn model_is_loaded(base: usize, model: u64) -> bool {
    let mut index = 0u32;
    // SAFETY: the signature of the title function at this address in 1.0.2.1.
    unsafe {
        let find: extern "win64" fn(u64, *mut u32, u8) -> usize = std::mem::transmute(base + FIND_MODEL);
        find(model, &mut index, 0) != 0
    }
}

/// Moves a panel's pieces aside if its file is loaded and still as stored. Whether it did.
unsafe fn open_panel(base: usize, panel: &Panel) -> bool {
    // SAFETY: the store exists once the player is in the world, and a slot holds null or a loaded file. Every corner is
    // compared with its stored place before any is written, so another file's memory is never changed.
    unsafe {
        let store = base + COLLISION_STORE;
        let Some(slot) = crate::slot_of(store, panel.file) else { return false };
        let file = *((*((store + STORE_FILES) as *const usize) + 8 * slot as usize) as *const usize);
        if file == 0 {
            return false;
        }
        let corner = |index: u16| (file + panel.corners_at + 6 * usize::from(index)) as *mut [i16; 3];
        if !panel.corners.iter().all(|&(index, stored)| corner(index).read_unaligned() == stored) {
            return false;
        }
        for &(index, stored) in panel.corners {
            let [x, y, z] = stored;
            let [dx, dy, dz] = panel.shift;
            corner(index).write_unaligned([x + dx, y + dy, z + dz]);
        }
        true
    }
}

/// Sinks the occluder if its map file is loaded and still as stored. Whether it did.
unsafe fn sink_occluder(base: usize) -> bool {
    // SAFETY: as in `open_panel`: a slot of the map store starts with null or a pointer to its loaded file's header.
    unsafe {
        let store = base + crate::MAP_STORE;
        let Some(slot) = crate::slot_of(store, OCCLUDER_FILE) else { return false };
        let header = *((*((store + STORE_FILES) as *const usize) + MAP_FILE_SIZE * slot as usize) as *const usize);
        if header == 0 {
            return false;
        }
        let file = *((header + HEADER_FILE) as *const usize);
        if file == 0 {
            return false;
        }
        let points = (file + OCCLUDER_AT) as *mut [f32; 3];
        let triangles = points.add(OCCLUDER_POINTS) as *const [u8; TRIANGLES.len()];
        if points.read().map(f32::to_bits) != FIRST_POINT || triangles.read() != TRIANGLES {
            return false;
        }
        for index in 0..OCCLUDER_POINTS {
            (*points.add(index))[2] -= SINK;
        }
        true
    }
}
