//! A recipe: how to make a pack out of files that the game has, and the little that a pack has of its own. `windows/recipe.py` makes
//! recipes and says what is in them.

use std::path::{Component, Path};

use miniz_oxide::deflate::compress_to_vec_zlib;
use miniz_oxide::inflate::decompress_to_vec_zlib_with_limit;

const MAGIC: &[u8; 4] = b"VIR1";
/// No recipe is near this size; a larger number is a broken file.
const MOST_BYTES: usize = 256 << 20;
const CHUNK: usize = 0x10000;
const BLOCK: usize = 16;
const LEVEL: u8 = 6;
/// How a chunk is stored, in the last two bits of what the table says of it.
const RAW: u64 = 0;
const ZLIB: u64 = 3;

/// One of the game's files.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Source {
    pub name: String,
    /// The number of the store that the game keeps such files in.
    pub store: u8,
    pub short_hash: u32,
    pub hash: u64,
    /// In bytes, of all its parts; 0 for one that the recipe does not use.
    pub size: usize,
    pub crc: u32,
}

pub struct Recipe {
    pub sources: Vec<Source>,
    /// The rest of the recipe: the files.
    files: Vec<u8>,
}

struct Reader<'a>(&'a [u8]);

impl<'a> Reader<'a> {
    fn take(&mut self, count: usize) -> Result<&'a [u8], String> {
        let (taken, rest) = self.0.split_at_checked(count).ok_or("the recipe ends too soon")?;
        self.0 = rest;
        Ok(taken)
    }

    fn array<const N: usize>(&mut self) -> Result<[u8; N], String> {
        Ok(self.take(N)?.try_into().expect("N bytes were taken"))
    }

    fn u8(&mut self) -> Result<u8, String> {
        Ok(self.array::<1>()?[0])
    }

    fn u16(&mut self) -> Result<usize, String> {
        self.array().map(|bytes| u16::from_le_bytes(bytes).into())
    }

    fn u32(&mut self) -> Result<usize, String> {
        self.array().map(|bytes| u32::from_le_bytes(bytes) as usize)
    }

    fn text(&mut self) -> Result<String, String> {
        let length = self.u8()?.into();
        String::from_utf8(self.take(length)?.to_vec()).map_err(|_| "a name in the recipe is no text".into())
    }

    fn number(&mut self) -> Result<usize, String> {
        let (mut value, mut shift) = (0, 0);
        loop {
            let byte = self.u8()?;
            value |= usize::from(byte & 0x7F).checked_shl(shift).filter(|_| shift < 35).ok_or("a number in the recipe is too long")?;
            if byte < 0x80 {
                return Ok(value);
            }
            shift += 7;
        }
    }
}

/// The CRC-32 of zlib.
pub fn crc(data: &[u8]) -> u32 {
    const TABLE: [[u32; 256]; 8] = {
        let mut table = [[0; 256]; 8];
        let mut index = 0;
        while index < 256 {
            let (mut value, mut bit) = (index as u32, 0);
            while bit < 8 {
                value = if value & 1 == 1 { value >> 1 ^ 0xEDB8_8320 } else { value >> 1 };
                bit += 1;
            }
            table[0][index] = value;
            index += 1;
        }
        let mut row = 1;
        while row < 8 {
            let mut index = 0;
            while index < 256 {
                let before = table[row - 1][index];
                table[row][index] = before >> 8 ^ table[0][(before & 0xFF) as usize];
                index += 1;
            }
            row += 1;
        }
        table
    };
    let (eights, rest) = data.as_chunks::<8>();
    let sum = eights.iter().fold(!0u32, |sum, eight| {
        let value = u64::from_le_bytes(*eight) ^ u64::from(sum);
        (0..8).fold(0, |all, at| all ^ TABLE[7 - at][(value >> (8 * at) & 0xFF) as usize])
    });
    !rest.iter().fold(sum, |sum, byte| sum >> 8 ^ TABLE[0][((sum ^ u32::from(*byte)) & 0xFF) as usize])
}

impl Recipe {
    pub fn read(file: &[u8]) -> Result<Self, String> {
        let mut head = Reader(file);
        if &head.array::<4>()? != MAGIC {
            return Err("it is no recipe, or one for a newer version of the mod".into());
        }
        let size = head.u32()?;
        let body = decompress_to_vec_zlib_with_limit(head.0, size.min(MOST_BYTES)).map_err(|problem| format!("it is damaged: {problem}"))?;
        if body.len() != size {
            return Err("it is damaged: its size is not right".into());
        }
        let mut reader = Reader(&body);
        let sources = (0..reader.u16()?).map(|_| {
            Ok(Source {
                name: reader.text()?,
                store: reader.u8()?,
                short_hash: u32::from_le_bytes(reader.array()?),
                hash: u64::from_le_bytes(reader.array()?),
                size: reader.u32()?,
                crc: u32::from_le_bytes(reader.array()?),
            })
        });
        let sources = sources.collect::<Result<_, String>>()?;
        Ok(Self { sources, files: reader.0.to_vec() })
    }

    /// Makes the files. `source` gives the bytes of one of the game's files, `write` gets each file's path in the pack and its bytes.
    pub fn make<'a>(&self, source: impl Fn(&Source) -> Option<&'a [u8]>, mut write: impl FnMut(&Path, &[u8]) -> Result<(), String>) -> Result<(), String> {
        let sources: Vec<&[u8]> = self.sources.iter().map(|wanted| if wanted.size == 0 { Some(&[][..]) } else { source(wanted) }.ok_or_else(|| format!("{} is missing", wanted.name))).collect::<Result<_, _>>()?;
        let mut reader = Reader(&self.files);
        for _ in 0..reader.u16()? {
            let name = reader.text()?;
            let path = Path::new(&name);
            if name.is_empty() || name.contains(['\\', ':']) || !path.components().all(|part| matches!(part, Component::Normal(_))) {
                return Err(format!("{name:?} is no path in a pack"));
            }
            match reader.u8()? {
                0 => {
                    let size = reader.u32()?;
                    write(path, reader.take(size)?)?;
                }
                1 => write(path, &archive(&mut reader, &sources).map_err(|problem| format!("{name}: {problem}"))?)?,
                kind => return Err(format!("{name} is of kind {kind}, which this version of the mod does not know")),
            }
        }
        Ok(())
    }
}

/// An archive: its table, in which the places of the files are filled in, and the files.
fn archive(reader: &mut Reader, sources: &[&[u8]]) -> Result<Vec<u8>, String> {
    let size = reader.u32()?;
    let mut out = reader.take(size)?.to_vec();
    for _ in 0..reader.u16()? {
        let (place, chunks, first, total) = (reader.u32()?, reader.u32()?, reader.u32()?, reader.u32()?);
        let wanted = u32::from_le_bytes(reader.array()?);
        let content = content(reader, sources, total)?;
        if crc(&content) != wanted || first > total {
            return Err("what came out is not what should".into());
        }
        out.resize(out.len().next_multiple_of(BLOCK), 0);
        let start = out.len();
        // An empty block comes first, which counts.
        out.resize(start + BLOCK, 0);
        let mut told = Vec::new();
        for piece in content[..first].chunks(CHUNK).chain(content[first..].chunks(CHUNK)) {
            let packed = compress_to_vec_zlib(piece, LEVEL);
            let (method, stored) = if packed.len() < piece.len() { (ZLIB, &packed[..]) } else { (RAW, piece) };
            out.extend_from_slice(stored);
            let pad = stored.len().next_multiple_of(BLOCK) - stored.len();
            out.resize(out.len() + pad, 0);
            let blocks = |bytes: usize| (bytes / BLOCK) as u64;
            told.extend_from_slice(&(blocks(piece.len()) | blocks(stored.len() + pad) << 32 | (pad as u64) << 58 | method << 62).to_le_bytes());
        }
        let stored = (out.len() - start) / BLOCK;
        let mut put = |at: usize, bytes: &[u8]| -> Result<(), String> {
            out[..size].get_mut(at..at + bytes.len()).ok_or("a place is not in the table")?.copy_from_slice(bytes);
            Ok(())
        };
        let stored = u32::try_from(stored).map_err(|_| "a file is too large")?;
        put(place + 8, &stored.to_le_bytes())?;
        put(place + 12, &u32::try_from(start / BLOCK).map_err(|_| "the archive is too large")?.to_le_bytes())?;
        put(chunks, &told)?;
    }
    Ok(out)
}

fn content(reader: &mut Reader, sources: &[&[u8]], total: usize) -> Result<Vec<u8>, String> {
    if total > MOST_BYTES {
        return Err("a file is too large".into());
    }
    let mut out = Vec::with_capacity(total);
    let mut ends = vec![0usize; sources.len()];
    loop {
        let command = reader.number()?;
        let length = command >> 1;
        if out.len() + length > total {
            return Err("a file becomes too long".into());
        }
        match command {
            0 => return if out.len() == total { Ok(out) } else { Err("a file stays too short".into()) },
            _ if command & 1 == 0 => out.extend_from_slice(reader.take(length)?),
            _ => {
                let (index, moved) = (reader.number()?, reader.number()?);
                let end = ends.get_mut(index).ok_or("a copy is of an unknown file")?;
                let start = if moved & 1 == 0 { end.checked_add(moved >> 1) } else { end.checked_sub(moved.div_ceil(2)) };
                let start = start.ok_or("a copy starts before the file")?;
                out.extend_from_slice(sources[index].get(start..start + length).ok_or("a copy goes past the end of the file")?);
                *end = start + length;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const GAME_FILE: &[u8] = b"0123456789abcdefghijklmnopqrstuvwxyz";

    fn text(value: &str) -> Vec<u8> {
        [&[value.len() as u8], value.as_bytes()].concat()
    }

    fn sealed(body: &[u8]) -> Vec<u8> {
        [&MAGIC[..], &(body.len() as u32).to_le_bytes(), &compress_to_vec_zlib(body, 6)].concat()
    }

    /// A recipe of one source and the files given.
    fn recipe(files: &[Vec<u8>]) -> Vec<u8> {
        let source = [text("wall"), vec![2], 7u32.to_le_bytes().to_vec(), 9u64.to_le_bytes().to_vec(), 36u32.to_le_bytes().to_vec(), crc(GAME_FILE).to_le_bytes().to_vec()].concat();
        sealed(&[&1u16.to_le_bytes()[..], &source, &(files.len() as u16).to_le_bytes(), &files.concat()].concat())
    }

    fn plain(path: &str) -> Vec<u8> {
        [text(path), vec![0], 2u32.to_le_bytes().to_vec(), b"hi".to_vec()].concat()
    }

    /// An archive with a table of 64 bytes and one file: "abc", "XY", "bcd", "012".
    fn packed(path: &str, sum: u32) -> Vec<u8> {
        let commands = [7, 0, 20, 4, b'X', b'Y', 7, 0, 3, 7, 0, 27, 0];
        let numbers = [8u32, 40, 4, 11, sum].map(u32::to_le_bytes).concat();
        [text(path), vec![1], 64u32.to_le_bytes().to_vec(), vec![0xEE; 64], 1u16.to_le_bytes().to_vec(), numbers, commands.to_vec()].concat()
    }

    fn make(file: &[u8]) -> Result<Vec<(String, Vec<u8>)>, String> {
        let mut made = Vec::new();
        Recipe::read(file)?.make(|_| Some(GAME_FILE), |path, data| {
            made.push((path.to_string_lossy().into_owned(), data.to_vec()));
            Ok(())
        })?;
        Ok(made)
    }

    #[test]
    fn a_changed_file_of_the_game_does_only_where_it_is_not_used() {
        let sealed = recipe(&[packed("a.rpf", crc(b"abcXYbcd012"))]);
        let with = |at: usize| {
            let mut file = GAME_FILE.to_vec();
            file[at] = b'!';
            let mut made = Vec::new();
            Recipe::read(&sealed)?.make(|_| Some(&file), |_, data| { made.push(data.to_vec()); Ok(()) }).map(|()| made)
        };
        assert_eq!(with(20), make(&sealed).map(|files| files.into_iter().map(|(_, data)| data).collect::<Vec<_>>()));
        assert!(with(11).is_err(), "the b is taken from there");
    }

    #[test]
    fn the_checksum_is_zlibs() {
        assert_eq!(crc(b"123456789"), 0xCBF4_3926);
        assert_eq!(crc(b""), 0);
    }

    #[test]
    fn a_recipe_makes_its_files() {
        let made = make(&recipe(&[plain("a/b.xml"), packed("levels/c.rpf", crc(b"abcXYbcd012"))])).unwrap();
        assert_eq!(made[0], ("a/b.xml".into(), b"hi".to_vec()));
        let (path, archive) = &made[1];
        assert_eq!(path, "levels/c.rpf");
        // An empty block and two chunks, as the first part is 4 bytes long; both too short to be worth packing.
        assert_eq!(archive[64..80], [0; 16]);
        assert_eq!(&archive[80..], b"abcX\0\0\0\0\0\0\0\0\0\0\0\0Ybcd012\0\0\0\0\0\0\0\0\0");
        assert_eq!(archive[16..24], [3, 0, 0, 0, 4, 0, 0, 0], "three blocks, from the fourth on");
        assert_eq!(archive[40..48], (1u64 << 32 | 12 << 58).to_le_bytes());
        assert_eq!(archive[48..56], (1u64 << 32 | 9 << 58).to_le_bytes());
        assert!(archive[..16].iter().chain(&archive[24..40]).chain(&archive[56..64]).all(|byte| *byte == 0xEE));
    }

    #[test]
    fn a_wrong_result_is_seen() {
        assert!(make(&recipe(&[packed("c.rpf", 1)])).unwrap_err().contains("not what should"));
    }

    #[test]
    fn no_file_leaves_the_pack() {
        for path in ["../x", "a/../../x", "/x", "C:/x", "a\\x", "", "C:x"] {
            assert!(make(&recipe(&[plain(path)])).unwrap_err().contains("no path"), "{path}");
        }
    }

    #[test]
    fn a_broken_recipe_is_an_error() {
        let good = recipe(&[plain("a"), packed("c.rpf", crc(b"abcXYbcd012"))]);
        for end in 0..good.len() {
            assert!(make(&good[..end]).is_err(), "{end}");
        }
        let body = miniz_oxide::inflate::decompress_to_vec_zlib(&good[8..]).unwrap();
        for at in 0..body.len() {
            for value in [0, 1, 0x7F, 0xFF] {
                let mut other = body.clone();
                other[at] = value;
                // It may do well or fail, but not panic.
                let _ = make(&sealed(&other));
            }
        }
    }
}
