package processing.mode.rust;

import processing.app.Base;
import processing.app.Mode;
import processing.app.ui.Editor;
import processing.app.ui.EditorException;
import processing.app.ui.EditorState;

import java.io.File;
import java.nio.file.Path;
import java.util.logging.Level;
import java.util.logging.Logger;

/**
 * RustMode, the Processing 4 mode plugin entry point.
 *
 * <p>Registered in {@code mode.properties}. Processing creates it once per IDE
 * session and asks it for editors, keywords and examples.
 */
public class RustMode extends Mode {

  private static final Logger LOG = Logger.getLogger(RustMode.class.getName());

  public RustMode(Base base, File folder) {
    super(base, folder);
    // macOS: files from a downloaded zip are quarantined and won't start
    RustSetup.clearQuarantine(folder);
    loadNativeTreeSitter();
  }

  public static boolean isNativeLoaded() {
    return NativeLib.isLoaded();
  }

  // ── Native library loading ────────────────────────────────────────────────────

  private void loadNativeTreeSitter() {
    try {
      Path file = NativeLib.load();
      if (file != null) LOG.info("RustMode: loaded " + file);
    } catch (Throwable t) {
      // UnsatisfiedLinkError is an Error; never let it take the mode down.
      LOG.log(Level.WARNING, "RustMode: could not load tree-sitter"
        + ". Sketches can't be parsed until this is fixed.", t);
    }
  }

  // ── Import Library menu ──────────────────────────────────────────────────────
  //
  // Rust sketches don't use Processing libraries, but Editor still asks for an
  // Import Library menu on every window focus. Mode's default rebuild walks a
  // library list this mode never fills in. Give it a disabled placeholder.

  @Override
  public void rebuildImportMenu() {
    if (importMenu == null) {
      importMenu = new javax.swing.JMenu("Import Library...");
      javax.swing.JMenuItem none = new javax.swing.JMenuItem("No libraries for Rust sketches");
      none.setEnabled(false);
      importMenu.add(none);
    }
  }

  @Override
  public javax.swing.JMenu getImportMenu() {
    rebuildImportMenu();
    return importMenu;
  }

  // ── Mode identity ────────────────────────────────────────────────────────────

  @Override
  public String getTitle() {
    return "Rust";
  }

  @Override
  public String[] getIgnorable() {
    return new String[0];
  }

  @Override
  public String getDefaultExtension() {
    return "rs";
  }

  @Override
  public String[] getExtensions() {
    return new String[]{"rs", "pde"};
  }

  // ── Editor factory ────────────────────────────────────────────────────────────

  @Override
  public Editor createEditor(Base base, String path, EditorState state)
      throws EditorException {
    return new RustEditor(base, path, state, this);
  }

  // ── Example sketches ─────────────────────────────────────────────────────────

  @Override
  public File[] getExampleCategoryFolders() {
    return new File[]{new File(getFolder(), "examples")};
  }

  // ── Status helper (used by RustBuild) ─────────────────────────────────────────

  /** Send a line of cargo output to every open RustMode editor. */
  public void statusMessage(String msg) {
    for (Editor ed : Compat.editors(base)) {
      if (ed instanceof RustEditor re) {
        re.statusMessage(msg);
      }
    }
  }
}
