//! Tells the library its version: upstream's own, which windows/build.py passes on.

fn main() {
    println!("cargo::rerun-if-env-changed=VI_INTERIORS_VERSION");
    let version = std::env::var("VI_INTERIORS_VERSION").unwrap_or_else(|_| "of unknown version".into());
    println!("cargo::rustc-env=VI_INTERIORS_VERSION={version}");
}
