# lib/

The tree-sitter library Rust Mode parses sketches with, one per platform.
Without it, Run fails. It isn't in git; `gradle jar` packs what is here into
mode/RustMode.jar, and RustMode.java loads it from there.

    linux-x86-64/    libjava-tree-sitter.so
    linux-arm64/     libjava-tree-sitter.so
    macos-x86-64/    libjava-tree-sitter.dylib
    macos-arm64/     libjava-tree-sitter.dylib
    windows-x86-64/  java-tree-sitter.dll

Build the one for your computer with `native/build.sh`, then `gradle jar`.
For a release, .github/workflows/build-cache.yml builds and tests all five.
