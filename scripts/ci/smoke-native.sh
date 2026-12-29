#!/usr/bin/env bash
# Loads lib/<this platform>/<java-tree-sitter library> into Java and turns a
# small sketch into Rust with it, the first thing Run does. Fails if the
# library is missing, doesn't load, or doesn't parse the sketch.
# Run native/build.sh first. Needs a JDK and curl, not Processing.
set -euo pipefail

cd "$(dirname "$0")/../.."
VERSION=$(sed -nE 's/.*ch\.usi\.si\.seart:java-tree-sitter:([0-9.]+).*/\1/p' build.gradle | head -1)
OUT=build/smoke-native
rm -rf "$OUT/classes" && mkdir -p "$OUT/classes"

fetch() { [ -s "$OUT/$1.jar" ] || curl -fsSL --retry 6 -o "$OUT/$1.jar" "https://repo1.maven.org/maven2/$2/$1.jar"; }
fetch "java-tree-sitter-$VERSION" "ch/usi/si/seart/java-tree-sitter/$VERSION"
# the library looks up classes from this one when it loads
fetch commons-collections4-4.4 org/apache/commons/commons-collections4/4.4

# relative paths, so only the separator differs on Windows
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) SEP=';' ;; *) SEP=':' ;; esac
JTS=$OUT/java-tree-sitter-$VERSION.jar$SEP$OUT/commons-collections4-4.4.jar
# Only the parts that don't need Processing. RustMode does, so a stand-in
# takes its place: RustCli loads the library itself.
mkdir -p "$OUT/stub"
echo 'package processing.mode.rust; class RustMode { static boolean isNativeLoaded() { return true; } }' > "$OUT/stub/RustMode.java"
javac --release 17 -encoding UTF-8 -cp "$JTS" -d "$OUT/classes" "$OUT/stub/RustMode.java" \
  src/java/{RustCli,RustAnalyzer,RustAnalysis,RustEmitter,SketchBinding,OverloadRewriter}.java

cat > "$OUT/sketch.rs" <<'EOF'
fn setup() {
    size(200, 200);
}

fn draw() {
    background(0);
    ellipse(mouse_x(), 100, 50, 50);
}
EOF
# "." is on the classpath so that lib/<platform>/ is found as it is in the jar
java -cp "$OUT/classes$SEP$JTS$SEP." processing.mode.rust.RustCli "$OUT/sketch.rs" "$OUT/main.rs"
grep -q 'fn main' "$OUT/main.rs" && grep -q 'ellipse' "$OUT/main.rs" || {
  echo "smoke-native: the sketch wasn't turned into a program:" >&2
  cat "$OUT/main.rs" >&2
  exit 1
}
echo "smoke-native: ok"
