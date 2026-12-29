package processing.mode.rust;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

/**
 * Loads {@code lib/<platform>/libjava-tree-sitter} from the jar.
 *
 * <p>That one library holds the java-tree-sitter JNI bridge, the tree-sitter
 * runtime and the Rust grammar, all linked statically by {@code native/build.sh}.
 * Nothing is taken from the system, so a distro tree-sitter update can't
 * break the mode. Needs nothing from Processing: RustCli uses it too.
 */
final class NativeLib {
  private static volatile boolean loaded = false;

  private NativeLib() {}

  /** True once the library is loaded and parsing will work. */
  static boolean isLoaded() { return loaded; }

  /** Load it, once. Returns the file it was loaded from (null if it already was). */
  static synchronized Path load() throws IOException {
    if (loaded) return null;
    String os = System.getProperty("os.name", "").toLowerCase();
    String arch = System.getProperty("os.arch", "").toLowerCase();
    boolean arm = arch.contains("aarch64") || arch.contains("arm64");
    final String platform, name;
    if (os.contains("win")) {
      platform = "windows-x86-64";
      name = "java-tree-sitter.dll";
    } else if (os.contains("mac")) {
      platform = arm ? "macos-arm64" : "macos-x86-64";
      name = "libjava-tree-sitter.dylib";
    } else {
      platform = arm ? "linux-arm64" : "linux-x86-64";
      name = "libjava-tree-sitter.so";
    }
    String resource = "lib/" + platform + "/" + name;
    try (InputStream in = NativeLib.class.getClassLoader().getResourceAsStream(resource)) {
      if (in == null)
        throw new IOException(resource + " is not in the jar. Run native/build.sh, then gradle jar.");
      // Written under a name of its own and then moved into place, so that two
      // copies starting at once never load a half-written file. The user name
      // keeps two users on one machine from fighting over /tmp.
      Path file = Files.createTempFile("rustmode-", "-" + name);
      Files.copy(in, file, StandardCopyOption.REPLACE_EXISTING);
      Path shared = file.resolveSibling("rustmode-" + System.getProperty("user.name", "user") + "-" + name);
      try {
        file = Files.move(file, shared, StandardCopyOption.REPLACE_EXISTING);
      } catch (IOException inUse) {
        // Windows, with another Processing open: it can't be replaced
        file.toFile().deleteOnExit();
      }
      System.load(file.toAbsolutePath().toString());
      loaded = true;
      return file;
    }
  }
}
