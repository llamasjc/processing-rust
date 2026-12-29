#!/usr/bin/env python3
"""
Makes RustMode-<version>.zip, ready to upload as a release, next to the
RustMode folder. One command, nothing pushed, nothing changed in the repo:

    scripts/create-release.py

The version is prettyVersion in mode.properties (0.1.0); change it there
when you want a new one.

It zips what's in your RustMode folder, like CppMode's script: the caches
you already have in cache/ (the same ones your IDE uses) plus the jar.

1. Checks cache/<platform>/{cpu,libprocessing}. A cache goes in only if it
   matches the engine sources and Rust version and, for libprocessing, was
   built from the pinned commit. Anything stale or missing is listed with
   the command that rebuilds it; nothing is built unless you ask.
   cache/*/libprocessing-fork (built from ~/lp-fork for your IDE) never
   goes in.
2. Builds the mode jar (gradle jar) and checks that it has the tree-sitter
   library of every platform. Run fails without it, so a missing one stops
   the release. native/build.sh builds the one for this computer; --ci gets
   all of them.
3. Zips the folder.

Keep the caches fresh in your own copy with:
    scripts/build-cache.py all             # cpu + your fork (for your IDE)
    scripts/build-cache.py all --upstream  # cpu + pinned (what ships)
They share one target folder, so Bevy compiles once.

    --build-cache  rebuild stale caches for this platform first
    --ci           also fetch every platform's cache and tree-sitter library
                   from GitHub first
    --partial      zip even if other platforms' tree-sitter libraries are
                   missing (to try the zip on this computer, not to publish)
"""
import importlib.util, json, os, shutil, subprocess, sys, tempfile, time, zipfile, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLATFORMS = ["linux-x86-64", "linux-arm64", "macos-x86-64", "macos-arm64", "windows-x86-64"]
RENDERERS = ["cpu", "libprocessing"]
# what RustMode.java loads from the jar on each platform
NATIVE_LIBS = {
    "linux-x86-64": "libjava-tree-sitter.so",
    "linux-arm64": "libjava-tree-sitter.so",
    "macos-x86-64": "libjava-tree-sitter.dylib",
    "macos-arm64": "libjava-tree-sitter.dylib",
    "windows-x86-64": "java-tree-sitter.dll",
}
SKIP_DIRS = {".git", ".github", "dist", "release-notes", "artifacts", "target", "build", ".gradle", "__pycache__"}
WORKFLOW = "build-cache.yml"
LP_SKIP = {p for p in os.environ.get("RUSTMODE_LP_SKIP", "").replace(",", " ").split() if p}
# libprocessing caches that also get a zip of their own, though RustMode.zip has them
LP_ZIP = {p for p in os.environ.get("RUSTMODE_LP_ZIP", "").replace(",", " ").split() if p}

_spec = importlib.util.spec_from_file_location("build_cache", ROOT / "scripts" / "build-cache.py")
bc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bc)


def cache_ok(plat, rend):
    """A cache RustMode would use: same engine sources and Rust version."""
    meta = ROOT / "cache" / plat / rend / "cache.json"
    if not meta.is_file():
        return False
    try:
        m = json.loads(meta.read_text())
    except ValueError:
        return False
    if m.get("engine_hash") != bc.engine_hash(ROOT):
        return False
    if m.get("rustc") != bc.toolchain() and not str(m.get("rustc", "")).startswith(bc.toolchain()):
        return False
    if rend == "libprocessing" and m.get("libprocessing") != "pinned":
        return False
    return True


def local_caches(build):
    plat = bc.platform_dir()
    stale = [r for r in RENDERERS if not cache_ok(plat, r)]
    for r in RENDERERS:
        print(f"{plat}/{r}: {'stale or missing' if r in stale else 'ok, goes in'}")
    if stale and not build:
        print(f"  rebuild with: scripts/build-cache.py {stale[0] if len(stale) == 1 else 'all'} --upstream"
              "  (or rerun with --build-cache)")
    for rend in stale if build else []:
        t = time.time()
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build-cache.py"), rend, "--upstream"])
        if r.returncode != 0:
            sys.exit(f"{plat}/{rend}: the cache build failed")
        print(f"{plat}/{rend}: done in {int(time.time() - t) // 60} min")


def gh(*args):
    return subprocess.run(["gh", *args], capture_output=True, text=True)


def ci_caches():
    repo = os.environ.get("RUSTMODE_REPO") or gh("repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner").stdout.strip()
    if not repo:
        sys.exit("--ci: no GitHub repository (set RUSTMODE_REPO=owner/RustMode or add the git remote)")
    start = time.time()
    r = gh("workflow", "run", WORKFLOW, "--repo", repo)
    if r.returncode != 0:
        sys.exit(f"couldn't start {WORKFLOW}: {r.stderr.strip()}")
    run_id = None
    for _ in range(24):
        time.sleep(5)
        r = gh("run", "list", "--repo", repo, "--workflow", WORKFLOW, "--limit", "5", "--json", "databaseId,createdAt")
        for run in json.loads(r.stdout or "[]"):
            created = datetime.datetime.fromisoformat(run["createdAt"].replace("Z", "+00:00")).timestamp()
            if created >= start - 10:
                run_id = run["databaseId"]
                break
        if run_id:
            break
    if not run_id:
        sys.exit("couldn't find the workflow run")
    print(f"{WORKFLOW}: run {run_id}, checking every 30s")
    while True:
        d = json.loads(gh("run", "view", str(run_id), "--repo", repo, "--json", "status,conclusion").stdout or "{}")
        if d.get("status") == "completed":
            print(f"{WORKFLOW}: {d.get('conclusion')}")
            break
        time.sleep(30)
    for plat, lib in NATIVE_LIBS.items():
        with tempfile.TemporaryDirectory() as tmp:
            if gh("run", "download", str(run_id), "--repo", repo, "--name", f"native-{plat}", "--dir", tmp).returncode != 0:
                continue
            dest = ROOT / "lib" / plat
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy(Path(tmp) / lib, dest / lib)
            print(f"  native-{plat}: downloaded")
    for plat in PLATFORMS:
        for rend in RENDERERS:
            name = f"cache-{plat}-{rend}"
            with tempfile.TemporaryDirectory() as tmp:
                if gh("run", "download", str(run_id), "--repo", repo, "--name", name, "--dir", tmp).returncode != 0:
                    continue
                dest = ROOT / "cache" / plat / rend
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.copytree(tmp, dest)
                print(f"  {name}: downloaded")


def mode_version():
    p = ROOT / "mode.properties"
    for line in p.read_text().splitlines() if p.exists() else []:
        if line.startswith("prettyVersion="):
            return line.split("=", 1)[1].strip()
    return None


def build_jar():
    r = subprocess.run(["gradle", "jar", "-q"], cwd=ROOT)
    if r.returncode != 0:
        sys.exit("gradle jar failed")


def check_jar(partial):
    """Run needs the tree-sitter library, so don't ship a jar without it."""
    with zipfile.ZipFile(ROOT / "mode" / "RustMode.jar") as z:
        have = {i.filename for i in z.infolist() if i.file_size > 0}
    missing = [p for p, lib in NATIVE_LIBS.items() if f"lib/{p}/{lib}" not in have]
    for p in NATIVE_LIBS:
        print(f"{p}: tree-sitter library {'MISSING, Run will fail there' if p in missing else 'ok'}")
    if bc.platform_dir() in missing:
        sys.exit("RustMode.jar has no tree-sitter library for this computer. Build it with native/build.sh")
    if missing and not partial:
        sys.exit("RustMode.jar has no tree-sitter library for " + ", ".join(missing)
                 + ". Get them with --ci, or use --partial for a zip that is only for trying out.")


def make_zip(version):
    good = {(p, r) for p in PLATFORMS for r in RENDERERS if cache_ok(p, r)}
    name = "RustMode.zip"
    path = ROOT.parent / name
    if path.exists():
        path.unlink()
    n = 0
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dirpath, dirs, files in os.walk(ROOT):
            rel = Path(dirpath).relative_to(ROOT)
            if rel == Path("."):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            # cache/<platform>/<renderer>: only the ones RustMode would use,
            # minus the libprocessing caches listed in RUSTMODE_LP_SKIP
            # (those platforms build libprocessing once on first use)
            parts = rel.parts
            if len(parts) == 2 and parts[0] == "cache":
                dirs[:] = [d for d in dirs if (parts[1], d) in good
                           and not (d == "libprocessing" and parts[1] in LP_SKIP)]
            for f in files:
                full = Path(dirpath) / f
                if f.endswith((".log", ".bak")) or f.startswith("hs_err_pid"):
                    continue
                z.write(full, Path("RustMode") / full.relative_to(ROOT))
                n += 1
    print(f"\n{path}  ({path.stat().st_size // (1024 * 1024)} MB, {n} files)")
    for plat in PLATFORMS:
        have = [r for r in RENDERERS if (plat, r) in good]
        if plat in LP_SKIP and "libprocessing" in have:
            have.remove("libprocessing")
        print(f"  {plat}: {', '.join(have) if have else 'no cache (sketches build with cargo the first time)'}")
    # the libprocessing caches left out go up on their own, for the IDE to
    # download (EngineDownload.java) or to unzip by hand into the modes folder
    for plat in sorted(LP_SKIP | LP_ZIP):
        if (plat, "libprocessing") in good:
            lp_zip(plat)
    # GitHub takes release files up to 2 GiB
    if path.stat().st_size >= 2 * 1024 ** 3:
        sys.exit(f"{path.name} is {path.stat().st_size // (1024 * 1024)} MB, over the 2048 MB GitHub allows."
                 " Leave a platform's libprocessing cache out with RUSTMODE_LP_SKIP=<platform>.")
    return path


def lp_zip(plat):
    """RustMode-libprocessing-<platform>.zip: one platform's precompiled
    libprocessing engine, laid out so it unzips into RustMode/cache/<platform>/libprocessing."""
    src = ROOT / "cache" / plat / "libprocessing"
    path = ROOT.parent / f"RustMode-libprocessing-{plat}.zip"
    if path.exists():
        path.unlink()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file():
                z.write(f, Path("RustMode") / f.relative_to(ROOT))
    print(f"{path}  ({path.stat().st_size // (1024 * 1024)} MB, {plat} libprocessing engine)")


if __name__ == "__main__":
    version = mode_version()
    if "--ci" in sys.argv:
        ci_caches()
    local_caches("--build-cache" in sys.argv)
    print(f"RustMode {version or '(no prettyVersion in mode.properties)'}")
    build_jar()
    check_jar("--partial" in sys.argv)
    make_zip(version)
