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
# only the parts that don't need Processing
javac --release 17 -encoding UTF-8 -cp "$JTS" -d "$OUT/classes" \
  src/java/{RustCli,NativeLib,RustAnalyzer,RustAnalysis,RustEmitter,SketchBinding,OverloadRewriter}.java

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

# sketch variables and local names that are spelled the same must not be mixed up
cat > "$OUT/names.rs" <<'EOF'
struct P { x: f32 }
let mut x = 1.0;
let mut i = 50;
fn draw() {
    for i in 0..4 { point(i as f32, 0.0); }
    println!("{x} {}", i);
    let p = P { x };
    println!("{}", p.x);
    match i { 0 => x, _ => 2.0 };
}
EOF
java -cp "$OUT/classes$SEP$JTS$SEP." processing.mode.rust.RustCli "$OUT/names.rs" "$OUT/names_main.rs"
for want in 'point(i as f32, 0.0)' 'println!("{x} {}", __sketch.i, x = __sketch.x)' 'P { x: __sketch.x }' \
            'println!("{}", p.x)' 'match __sketch.i { 0 => __sketch.x, _ => 2.0 }'; do
  grep -qF "$want" "$OUT/names_main.rs" || {
    echo "smoke-native: expected this in the translated sketch: $want" >&2
    cat "$OUT/names_main.rs" >&2
    exit 1
  }
done
echo "smoke-native: ok"
