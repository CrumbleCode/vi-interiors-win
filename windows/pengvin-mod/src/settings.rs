//! `settings.ini` in the mod's folder. It is written when there is none.

use std::path::Path;

const FILE: &str = "settings.ini";
const FIRST: &str = "; Settings of VI Interiors for Windows. The game reads them as it starts.\r\n\r\n\
    ; A door on the map at every interior: 1 or 0.\r\nmap_markers = 1\r\n\r\n\
    ; How near you must be to see that door, in metres. 0: you see all of them, all the time.\r\nmap_markers_within = 0\r\n\r\n\
    ; Our buildings in the darker colour that the map has for buildings you can enter: 1 or 0.\r\nmap_buildings = 1\r\n\r\n\
    ; People in the interiors: 1 or 0.\r\npeople = 1\r\n\r\n\
    ; How many of every hundred ordinary homes are locked until you break in, 0 to 100. Shops and the like are open.\r\nlocked_homes = 80\r\n\r\n\
    ; What goes in addon-packs.log: normal, or full for more detail when you look for a fault.\r\nlog = normal\r\n";

pub struct Settings(String);

impl Settings {
    pub fn read(mod_dir: &Path) -> Self {
        let file = mod_dir.join(FILE);
        Self(std::fs::read(&file).map(|bytes| String::from_utf8_lossy(&bytes).into_owned()).unwrap_or_else(|_| {
            let _ = std::fs::write(&file, FIRST);
            FIRST.into()
        }))
    }

    /// A setting's value in small letters.
    fn value(&self, name: &str) -> Option<String> {
        let mut settings = self.0.lines().filter_map(|line| line.split_once('='));
        settings.find(|(key, _)| key.trim().eq_ignore_ascii_case(name)).map(|(_, value)| value.trim().to_lowercase())
    }

    /// Whether to mark the interiors on the map; so unless it says no.
    pub fn map_markers(&self) -> bool {
        self.is_on("map_markers")
    }

    /// Whether our buildings are darker on the map; so unless it says no.
    pub fn map_buildings(&self) -> bool {
        self.is_on("map_buildings")
    }

    /// How near an interior has to be for its mark on the map, in metres; None: however far.
    pub fn map_markers_within(&self) -> Option<f32> {
        self.value("map_markers_within").and_then(|value| value.parse::<f32>().ok()).filter(|metres| metres.is_finite() && *metres > 0.0)
    }

    /// Whether there are people in the interiors; so unless it says no.
    pub fn people(&self) -> bool {
        self.is_on("people")
    }

    /// How many of every hundred homes are locked; four in five when it does not say.
    pub fn locked_homes(&self) -> u32 {
        self.value("locked_homes").and_then(|value| value.parse::<u32>().ok()).map_or(80, |value| value.min(100))
    }

    fn is_on(&self, name: &str) -> bool {
        self.value(name).is_none_or(|value| !["0", "false", "no", "off"].contains(&value.as_str()))
    }

    pub fn full_log(&self) -> bool {
        self.value("log").is_some_and(|value| value == "full")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn markers_are_seen_from_afar_unless_the_settings_say_how_near() {
        let within = |text: &str| Settings(text.into()).map_markers_within();
        assert!(within(FIRST).is_none() && within("").is_none() && within("map_markers_within = far").is_none() && within("map_markers_within = -5").is_none());
        assert_eq!(within("Map_Markers_Within = 250"), Some(250.0));
    }

    #[test]
    fn markers_are_on_unless_the_settings_say_no() {
        let on = |text: &str| Settings(text.into()).map_markers();
        assert!(on(FIRST) && on("") && on("map_markers = 1") && on("; map_markers = 0"));
        assert!(!on("map_markers = 0") && !on("[x]\r\n MAP_MARKERS=Off \r\n"));
    }

    #[test]
    fn four_in_five_homes_are_locked_unless_the_settings_say_otherwise() {
        let locked = |text: &str| Settings(text.into()).locked_homes();
        assert_eq!([FIRST, "", "locked_homes = x", "locked_homes = 0", "locked_homes=35", "locked_homes = 900"].map(locked), [80, 80, 80, 0, 35, 100]);
    }

    #[test]
    fn the_log_is_short_unless_the_settings_say_full() {
        let full = |text: &str| Settings(text.into()).full_log();
        assert!(!full(FIRST) && !full("") && !full("; log = full"));
        assert!(full("log = full") && full("map_markers = 0\r\nLog=FULL"));
    }
}
