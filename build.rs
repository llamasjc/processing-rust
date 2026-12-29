// What the pinned libprocessing (our fork, see Cargo.toml) supports.
// Cargo doesn't tell a build script where a git dependency is, so this is a
// list; keep it in step with the commit in Cargo.toml.
fn pinned() {
    for f in ["lp_attribs", "lp_window_state", "lp_filter_now", "lp_depth_test"] {
        println!("cargo:rustc-cfg={f}");
    }
}

// Older libprocessing checkouts have no Texture draw command; with one of
// those, textured shapes draw untextured. LIBPROCESSING_DIR names the
// checkout the build swaps in (RustMode's IDE build and LuaMode's
// build-libprocessing.sh set it); empty or unset means the pinned commit.
fn main() {
    println!("cargo::rustc-check-cfg=cfg(lp_no_texture)");
    println!("cargo::rustc-check-cfg=cfg(lp_attribs)");
    println!("cargo::rustc-check-cfg=cfg(lp_window_state)");
    println!("cargo::rustc-check-cfg=cfg(lp_depth_test)");
    println!("cargo::rustc-check-cfg=cfg(lp_filter_now)");
    println!("cargo::rustc-check-cfg=cfg(lp_cursor_image)");
    println!("cargo::rustc-check-cfg=cfg(lp_specular)");
    println!("cargo:rerun-if-env-changed=LIBPROCESSING_DIR");
    let dir = std::env::var("LIBPROCESSING_DIR").ok().filter(|d| !d.is_empty()).map(std::path::PathBuf::from);
    let Some(dir) = dir else { return pinned() };
    // the lp-fork passes a material's own vertex attributes (attrib())
    let custom = dir.join("crates/processing_render/src/material/custom.rs");
    println!("cargo:rerun-if-changed={}", custom.display());
    if std::fs::read_to_string(&custom).is_ok_and(|s| s.contains("pub fn custom_attribute")) {
        println!("cargo:rustc-cfg=lp_attribs");
    }
    // the lp-fork reports focus, hover and position for window events
    let glfw = dir.join("crates/processing_glfw/src/lib.rs");
    println!("cargo:rerun-if-changed={}", glfw.display());
    if std::fs::read_to_string(&glfw).is_ok_and(|s| s.contains("pub fn window_state")) {
        println!("cargo:rustc-cfg=lp_window_state");
    }
    // the lp-fork can show a picture as the mouse cursor
    if std::fs::read_to_string(&glfw).is_ok_and(|s| s.contains("pub fn set_cursor_image")) {
        println!("cargo:rustc-cfg=lp_cursor_image");
    }
    // the lp-fork can run a filter without an engine update first, which
    // lets a frame be shown in one update
    let lib = dir.join("crates/processing_render/src/lib.rs");
    println!("cargo:rerun-if-changed={}", lib.display());
    if std::fs::read_to_string(&lib).is_ok_and(|s| s.contains("pub fn graphics_apply_filter_now")) {
        println!("cargo:rustc-cfg=lp_filter_now");
    }
    let file = dir.join("crates/processing_render/src/render/command.rs");
    println!("cargo:rerun-if-changed={}", file.display());
    if let Ok(src) = std::fs::read_to_string(&file) {
        // the lp-fork can turn the depth test off (hint(DISABLE_DEPTH_TEST))
        if src.contains("DepthTest(bool)") { println!("cargo:rustc-cfg=lp_depth_test"); }
        // the lp-fork has a color for the shine (specular())
        if src.contains("Specular(Color)") { println!("cargo:rustc-cfg=lp_specular"); }
        if !src.contains("NoTexture") {
            println!("cargo:rustc-cfg=lp_no_texture");
            println!("cargo:warning=your libprocessing checkout has no texture commands; textured shapes draw untextured. Update it to get textures.");
        }
    }
}
