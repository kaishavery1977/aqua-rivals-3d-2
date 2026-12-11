"""Mobile application layer for Aqua Rivals 3D (Phase 1: phone-mode boot).

The desktop game lives in the parent project (game.py, settings.py, ui.py,
save_manager.py, player.py, ...) and is intentionally untouched by mobile work.
This module is the mobile-specific bootstrap that configures the same `Game`
class for a phone-shaped, single-active-camera, single-player-vs-AI default run
so Phase 1 can prove bootability before any touch-input or Android packaging work.

What Phase 1 changes relative to the desktop bootstrap:
- Phone-shaped landscape window by default (1080x1920 flipped to 1920x1080 on a
  landscape phone). No borderless fullscreen window on the desktop debug run.
- Single active 3D camera from the start. The desktop keeps both cameras live for
  split-screen; mobile disables cam2 and uses one full-screen camera.
- Default game mode is single-player vs AI in the save, so the home menu shows
  the one-thumb mode and the play path spawns an AI opponent under one camera.
- Save path layer: on a real phone this becomes an app-private data directory;
  for the phone-mode desktop debug run it reuses the existing save path so
  round-trip is verifiable without changing the desktop save behavior.
- Phase 3 performance tuning: mobile-quality graphics preset (lower object counts,
  no MSAA baseline, reduced effects) applied before window creation so the PRC
  settings take effect immediately.
- Phase 5 phone UX: thumb-zone visualization, safe-area margins,
  landscape/portrait window switching.

What Phase 1 does NOT do (those are later phases):
- Touch controls (Phase 2).
- Performance tuning beyond the phone-window/one-camera defaults (Phase 3).
- Android packaging (Phase 4).
- Phone UX / thumb-zone / safe-area work (Phase 5) — now included.
"""

import os
import sys
import time
import importlib.util

import settings  # noqa: E402
import save_manager  # noqa: E402

from panda3d.core import loadPrcFileData, Vec4, WindowProperties


# ---------------------------------------------------------------------------
# Phone-mode window defaults
# ---------------------------------------------------------------------------
# A real phone is portrait by default. Most games still land in landscape on a
# phone-shaped window for now, so Phase 1 uses a landscape phone ratio and lets
# the desktop debug run sit at that aspect. The HUD is laid out for 16:9 and
# scales with height for full-screen views, so a taller landscape phone window
# stays inside the same layout assumptions used by `_lens_aspect()`.
# Publish the fact that this is the phone build.  aquarium._phone_ui() used to
# rely on platform_save.is_android() alone, and when that could not answer the
# whole phone-only set of fixes quietly turned itself off.
try:
    import os as _os
    _os.environ["AQUA_MOBILE"] = "1"
except Exception:
    pass

_MOBILE_WIN_W = 1080
_MOBILE_WIN_H = 1920
_MOBILE_WIN_LANDSCAPE_W = _MOBILE_WIN_H
_MOBILE_WIN_LANDSCAPE_H = _MOBILE_WIN_W

# Phase 1 desktop debug run: pick the phone aspect in landscape orientation so
# the window matches the shape we are actually targeting on a phone.
_PHONE_LANDSCAPE = os.environ.get("AQUA_MOBILE_LANDSCAPE", "1") != "0"

# Phase 5 safe-area offsets (as fractions of the window size).
# These are typical values for modern phones with notches/cutouts.
_SAFE_AREA_LEFT = 0.05   # 5% from left edge
_SAFE_AREA_RIGHT = 0.05  # 5% from right edge
_SAFE_AREA_BOTTOM = 0.07  # 7% from bottom (home indicator)
_SAFE_AREA_TOP = 0.05    # 5% from top (status bar)


def _mobile_window_size():
    if _PHONE_LANDSCAPE:
        return _MOBILE_WIN_LANDSCAPE_W, _MOBILE_WIN_LANDSCAPE_H
    return _MOBILE_WIN_W, _MOBILE_WIN_H


# ---------------------------------------------------------------------------
# Sibling-module loading (this package is loaded by file path, not imported)
# ---------------------------------------------------------------------------
def _load_module(name, filename):
    """Load a module from this package directory by file name."""
    path = os.path.join(os.path.dirname(__file__), filename)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Resolve the sibling modules by name first. A frozen (Android) build has no
# .py files on disk, so the file-path loader below cannot work there, but the
# freezer does include statically imported modules.
try:
    import platform_save
except ImportError:  # imported by path, e.g. from a probe script
    platform_save = _load_module("mobile_platform_save", "platform_save.py")

try:
    import touch_input
except ImportError:  # imported by path, e.g. from a probe script
    touch_input = _load_module(
        "mobile_touch_input", os.path.join("..", "controls", "touch_input.py")
    )


import time as _boot_clock

_BOOT_EPOCH = _boot_clock.time()


def _process_age():
    """Seconds since this process started, or None off Linux.

    The module-level clock only starts when this module is imported, which is
    late in start-up (probe: 0.3 s for a boot that had already run for seconds),
    so the real age comes from /proc/self/stat's starttime against CLOCK_BOOTTIME.
    """
    try:
        import os
        with open("/proc/self/stat", "r") as handle:
            fields = handle.read().rsplit(")", 1)[1].split()
        ticks = float(fields[19])          # starttime, field 22 overall
        hz = float(os.sysconf("SC_CLK_TCK"))
        return _boot_clock.clock_gettime(_boot_clock.CLOCK_BOOTTIME) - ticks / hz
    except Exception:
        return None
# Release builds ship no [AQUA-PROBE] output and no dev toggles.  Flip this to
# True only while investigating something on the device.
DEBUG_PROBES = False


# Phone HUD geometry.  The desktop HUD's top row (timer) and bottom row (tip /
# demo caption) sit inside the Android cutout and gesture strips, and the score
# panels run into a landscape camera hole.  Patching the class constants here -
# before Game builds its HUD - keeps every screen that uses them consistent.
if platform_save.is_android():
    try:
        import ui as _ui_module
        _ui_module.HUD.PANEL_Y = 230.0
        _ui_module.HUD.OBJECTIVE_TOP = 254.0
        _ui_module.HUD.TOAST_TOP = -176.0
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Mobile save path
# ---------------------------------------------------------------------------
def mobile_save_path():
    """Return the save file the mobile build uses.

    The desktop phone-mode debug run keeps the desktop save path so desktop
    behaviour is unchanged. A packaged Android build redirects to the app's
    private data directory (see ``game/platform_save.py``).
    """
    if platform_save.is_android():
        return platform_save.mobile_save_file()
    return settings.SAVE_FILE


# ---------------------------------------------------------------------------
# Mobile quality preset (Phase 3 performance tuning)
# ---------------------------------------------------------------------------
def _apply_mobile_quality():
    """Apply mobile-performance quality (Phase 3).

    Ensures the mobile run uses low-quality graphics (fewer bubbles, no caustics,
    no MSAA) so the GPU budget is suitable for mobile hardware. Always downgrades
    the saved quality to "low" and adjusts the in-memory QUALITY dict and PRC
    multisample setting before ShowBase creates the window.

    Returns the name of the quality preset that was applied (always "low").
    """
    # ------------------------------------------------------------------
    # 1. Downgrade ONCE, then respect whatever the player picks
    # ------------------------------------------------------------------
    # NOTE: save() persists the WHOLE save document. Writing only the nested
    # settings dict would replace the save with it, and the next load() would
    # validate that back to defaults - silently undoing the downgrade (and
    # dropping unlocked levels/stars). Always mutate the full document.
    #
    # This used to run on every boot, which silently reset EFFECTS QUALITY and
    # FISH DETAIL to LOW (and AI DIFFICULTY to EASY) each time the app started,
    # so a player's choice never survived a restart.  Now a marker file records
    # that the phone has been set up, and later launches keep the saved choice.
    first_run = not platform_save.preset_applied()
    data = save_manager.load()
    st = data.setdefault("settings", {})
    if first_run:
        st["quality"] = "low"
        st["graphics_quality"] = "low"
        if platform_save.is_android():
            # The AI is tuned for a keyboard player with instant reactions. At
            # the default pace it banked level 1's objectives before a thumb
            # could move, so a fresh phone install starts on the gentler preset.
            st["ai_difficulty"] = "easy"
        save_manager.save(data)
        platform_save.mark_preset_applied()

    # ------------------------------------------------------------------
    # 2. Write PRC multisample setting for the quality actually in use
    # ------------------------------------------------------------------
    quality = str(st.get("quality", "low"))
    if quality not in settings.QUALITY:
        quality = "low"
    samples = int(settings.QUALITY[quality].get("samples", 0))
    loadPrcFileData(
        "",
        "multisamples %d" % samples,
    )

    return quality


# ---------------------------------------------------------------------------
# Mobile PRC setup
# ---------------------------------------------------------------------------
# Additive layer budget per quality tier.  The desktop presets have no entry
# for these, so the desktop keeps every layer (4 shafts, 2 glass streaks) and
# only the phone trades fillrate for frame time.  Every entry here is a
# full-height additive card over the whole tank.
_LAYER_TIERS = {
    "low":    {"shafts": 1, "streaks": 0},
    "medium": {"shafts": 2, "streaks": 1},
    "high":   {"shafts": 4, "streaks": 2},
    "ultra":  {"shafts": 4, "streaks": 2},
}


def _apply_layer_tiers():
    """Fold the phone's additive-layer budget into the quality presets.

    Runs before ShowBase builds anything, so the first tank already honours it.
    Aquarium reads these keys with desktop-preserving defaults.
    """
    for name, extra in _LAYER_TIERS.items():
        preset = settings.QUALITY.get(name)
        if preset is not None:
            preset.update(extra)


def _apply_mobile_prc():
    """Configure engine preferences for the mobile bootstrap.

    This is called only by the mobile entry path. It mirrors the desktop's
    PRC setup enough to get a window at the phone aspect, with the saved
    quality/vsync picked up exactly as the desktop does.
    """
    _apply_layer_tiers()
    win_w, win_h = _mobile_window_size()
    # Quality and samples are already set by _apply_mobile_quality() above,
    # but we read the (possibly now-mobile) saved quality to be safe.
    quality = save_manager.load()["settings"].get("quality", "high")
    _preset = settings.QUALITY.get(quality, {})
    print("[AQUA-MOBILE] layers: quality=%s shafts=%s streaks=%s" % (
        quality, _preset.get("shafts", 4), _preset.get("streaks", 2)),
        flush=True)
    samples = int(
        settings.QUALITY.get(quality, settings.QUALITY["high"])
        .get("samples", 0)
    )
    vsync = bool(
        save_manager.load()["settings"].get("vsync", True)
    )
    prc = [
        "window-title Aqua Rivals 3D",
        "textures-power-2 none",
        "textures-auto-power-2 0",
        "framebuffer-multisample %d" % (1 if samples else 0),
        "multisamples %d" % samples,
        "sync-video %d" % (1 if vsync else 0),
        "show-frame-rate-meter 0",
        "notify-level-display error",
        "notify-level-glgsg error",
    ]
    audio_mode = "full"
    if not platform_save.is_android():
        prc.insert(0, "win-size %d %d" % (win_w, win_h))
    else:
        audio_mode = platform_save.audio_mode()
        print("[AQUA-MOBILE] audio mode=%s" % (audio_mode,), flush=True)
        # A phone app has exactly one window mode, so fullscreen is not a
        # setting here.  p3android turns this flag into
        # ANativeActivity_setWindowFlags(AWINDOW_FLAG_FULLSCREEN) on the
        # activity, which is what actually hides the status bar; the manifest's
        # Theme.NoTitleBar.Fullscreen no longer does that on Android 15/16, so
        # the status bar stayed on screen and the game ran short of the top edge.
        prc.insert(0, "fullscreen true")
    if platform_save.is_android() and audio_mode != "off":
        # Panda's packaged Android config selects the null audio backend, which
        # still hands back sound objects for every WAV - so the game loads all
        # 27 files happily and plays total silence.  The OpenAL plugin is
        # packaged (lib/p3openal_audio.so), so ask for it by name.
        prc.insert(0, "audio-library-name p3openal_audio")
        # Panda's OpenAL Soft build reaches an Android device through the
        # OpenSL ES backend.  Naming it explicitly keeps OpenAL off a backend
        # this device does not have, and the log level makes a failed device
        # open say why instead of failing silently into the null manager.
        os.environ.setdefault("ALSOFT_DRIVERS", "opensl")
        os.environ.setdefault("ALSOFT_LOGLEVEL", "3")
        # Panda streams any sound bigger than this threshold instead of
        # preloading it, and the mixer thread then reads the file while it
        # plays.  On a phone that stream came out of the app bundle and faulted
        # the process seconds after the music started (SIGSEGV, SEGV_ACCERR,
        # inside libpanda from the Python thread).  Zero preloads everything:
        # the WAVs are small, and a decoded buffer cannot fault mid-track.
        prc.insert(1, "audio-preload-threshold 0")
    # On Android nothing here sizes or fullscreens the window. The activity
    # already owns a full-screen surface: a win-size below the surface makes
    # the engine render into a letterboxed box, and requesting fullscreen
    # during window creation has crashed the GLES window inside
    # GraphicsWindow::set_properties_now.
    loadPrcFileData("", "\n".join(prc))


def _log_diagnostics(game):
    """Log the Android surface and texture-cache facts once at boot.

    The packaged build cannot be poked from a shell (no debugger, no python
    on the device), so the numbers that explain a letterboxed view or an
    untextured menu are printed once and read back through logcat.
    """
    if not platform_save.is_android():
        return
    lines = ["platform=%s android=%s" % (sys.platform,
                                          platform_save.is_android())]
    lines.append("env=" + ",".join(
        "%s=%s" % (key, os.environ.get(key))
        for key in ("ANDROID_PRIVATE", "ANDROID_ARGUMENT", "ANDROID_ROOT",
                    "ANDROID_DATA", "HOME")))
    # Reading the window's size goes through ANativeWindow_getWidth in
    # libandroid, which dereferences the native surface pointer.  On a cold
    # start the surface is not attached yet, and the tombstones show exactly
    # that call faulting (0x90 = null + 0x90) from a Python -> libpanda ->
    # libpandagles2 stack.  The numbers below explain a letterboxed view, not
    # a working one, so they stay off unless a diagnostic build asks for them.
    if os.environ.get("AQUA_MOBILE_DIAG") == "1":
        try:
            win = game.win
            props = win.getProperties()
            lines.append(
                "win xsize=%d ysize=%d props_size=%s aspect=%.3f"
                % (win.getXSize(), win.getYSize(), props.getSize(),
                   (win.getXSize() / float(win.getYSize() or 1)))
            )
            lines.append(
                "pipe display=%dx%d"
                % (game.pipe.getDisplayWidth(), game.pipe.getDisplayHeight())
            )
        except Exception as exc:
            lines.append("win probe failed: %r" % (exc,))
    try:
        import ui_art
        lines.append("cache_dir=%s exists=%s writable=%s" % (
            ui_art.CACHE_DIR, os.path.isdir(ui_art.CACHE_DIR),
            os.access(ui_art.CACHE_DIR, os.W_OK)))
        probe = ui_art.side_fade(64, 8, (0.0, 0.02, 0.05), 0.9, 0.0)
        lines.append("side_fade texture=%s" % (
            "None" if probe is None else "ok %dx%d" % (
                probe.getXSize(), probe.getYSize())))
    except Exception as exc:
        lines.append("ui_art probe failed: %r" % (exc,))
    try:
        from panda3d.core import Filename, getModelPath
        path = getModelPath()
        entries = [path.getDirectory(i).toOsSpecific()
                   for i in range(path.getNumDirectories())]
        lines.append("modelpath=%s" % (entries[:6],))
        lines.append("sound_find=%s" % (
            getModelPath().findFile("sounds/ui_click.wav"),))
        lines.append("main_dir=%s" % (Filename("$MAIN_DIR").getFullpath(),))
        from panda3d.core import VirtualFileSystem
        vfs = VirtualFileSystem.getGlobalPtr()
        for root in ("/", "/assets", "/android_asset"):
            try:
                names = [f.getBasename() for f in vfs.ls(Filename(root))]
            except Exception as exc:
                names = ["ls failed %r" % (exc,)]
            lines.append("ls(%s)=%s" % (root, names[:10]))
        for root in ("/", "/assets", "/android_asset",
                     "/android_asset/assets"):
            try:
                names = [f.getBasename() for f in
                         Filename(root).getDirectoryContents()][:6]
            except Exception as exc:
                names = "err %r" % (exc,)
            lines.append("vfslist(%s)=%s" % (root, names))
        for root in ("/data/user/0/com.aquarivals.mobile",
                     "/data/user/0/com.aquarivals.mobile/assets",
                     "/data/user/0/com.aquarivals.mobile/assets/textures"):
            try:
                names = os.listdir(root)[:6]
            except Exception as exc:
                names = "err %r" % (exc,)
            lines.append("appdir(%s)=%s" % (root, names))
        for probe_dir in ("/assets", "/assets/textures", "/assets/sounds"):
            try:
                names = os.listdir(probe_dir)[:5]
            except Exception as exc:
                names = "err %r" % (exc,)
            lines.append("listdir(%s)=%s" % (probe_dir, names))
        lines.append("os_exists shadow=%s tile=%s" % (
            os.path.exists("/assets/textures/shadow.png"),
            os.path.exists("/assets/sounds/ui_click.wav")))
        from panda3d.core import TexturePool
        for cand in ("shadow.png", "textures/shadow.png",
                     "/assets/textures/shadow.png"):
            try:
                marker = TexturePool.loadTexture(cand)
                state = "None" if marker is None else (
                    "error" if marker.isError() else "ok")
            except Exception as exc:
                state = "err %r" % (exc,)
            lines.append("texpool(%s)=%s" % (cand, state))
        lines.append("cwd=%s entries=%s" % (
            os.getcwd(), os.listdir(".")[:10]))
        lines.append("rel_sound=%s rel_assets_sound=%s" % (
            os.path.exists("sounds/ui_click.wav"),
            os.path.exists("assets/sounds/ui_click.wav")))
        for probe in ("sounds/ui_click.wav", "assets/sounds/ui_click.wav",
                      "/assets/sounds/ui_click.wav",
                      "/assets/assets/sounds/ui_click.wav",
                      "$MAIN_DIR/assets/sounds/ui_click.wav",
                      "/android_asset/assets/sounds/ui_click.wav"):
            try:
                ok = vfs.exists(Filename(probe))
            except Exception as exc:
                ok = "err %r" % (exc,)
            lines.append("exists(%s)=%s" % (probe, ok))
    except Exception as exc:
        lines.append("vfs probe failed: %r" % (exc,))
    try:
        import art3d
        lines.append("assets=%r font_dir=%s exists=%s" % (
            settings.ASSETS, settings.FONT_DIR,
            os.path.isdir(settings.FONT_DIR)))
        for kind in ("title", "body"):
            font = art3d.font(kind)
            lines.append("font.%s=%s" % (
                kind,
                "None" if font is None else (font.getName() or "unnamed")))
    except Exception as exc:
        lines.append("font probe failed: %r" % (exc,))
    print("[AQUA-MOBILE] " + " | ".join(lines), flush=True)


def _mobile_build_info():
    """Developer-info content for the Android build.

    `menus.DeveloperInfo` keeps the desktop sheet in class constants, which must
    not change, so the mobile build supplies its own copy through the game. The
    screen picks it up only when the attribute exists, leaving desktop output
    byte-for-byte identical.

    Values are read from the running process rather than hard-coded: the engine
    and Python are whatever this build actually froze, and the ABI/device come
    from the Android runtime environment.
    """
    import platform as _platform

    from panda3d.core import PandaSystem

    try:
        engine = "PANDA3D " + PandaSystem.getVersionString().split()[0]
    except Exception:
        engine = "PANDA3D 1.11"
    try:
        machine = os.uname().machine.upper()
    except Exception:
        machine = ""
    device = " ".join(
        part for part in (
            os.environ.get("MANUFACTURER", ""),
            os.environ.get("MODEL", ""),
        ) if part
    ).upper()
    if not device:
        device = "ANDROID DEVICE"

    rows = [
        ("GAME", "AQUA RIVALS 3D"),
        ("ENGINE", engine),
        ("LANGUAGE", "PYTHON " + _platform.python_version()),
        ("PLATFORM", "ANDROID"),
        ("ABI", machine or "UNKNOWN"),
        ("DEVICE", device),
        ("QUALITY", "LOW - MOBILE PRESET"),
    ]
    return {
        "subtitle": "THE MAKER, THE BUILD AND THE MOBILE PORT",
        "build": rows,
        "build_note": ("Android build: on-screen touch controls, split-screen "
                       "local multiplayer, OpenAL audio, always fullscreen and "
                       "app-private saves."),
        "credits": [
            "%s (PYTHON)  -  ENGINE AND RUNTIME" % engine,
            "COMIC NEUE + LUCKIEST GUY  -  FONTS (GOOGLE FONTS, OPEN FONTS LICENCE)",
            "AQUARIUM ART, UI TEXTURES AND AUDIO  -  GENERATED FOR THIS PROJECT",
        ],
    }


# ---------------------------------------------------------------------------
# Mobile game bootstrap
# ---------------------------------------------------------------------------
from game import Game as _DesktopGame  # noqa: E402


class MobileGame(_DesktopGame):
    """The desktop `Game` configured for the mobile target.

    This intentionally subclasses the desktop Game so the mobile build reuses the
    exact desktop boot, camera, menu, HUD and level flow. The only differences
    are the window aspect, the default game mode, the single-player default, the
    addition of touch controls for mobile playability, and the application of
    mobile-performance-quality settings (Phase 3).
    Phase 5 additions: thumb-zone visualization, safe-area margins,
    landscape/portrait window switching.
    """

    def __init__(self, show_intro=None):
        # On a real device, move the save into the app-private directory
        # BEFORE Game.__init__ runs, because it loads the save file during init.
        self._mobile_save_redirect = platform_save.redirect_save_path(settings)
        # The generated-texture cache has to live somewhere writable too, or
        # every scrim/glow texture decodes to None and the menus draw white.
        self._mobile_cache_redirect = platform_save.redirect_cache_path(settings)
        if self._mobile_cache_redirect:
            # ui_art may already hold the old path; refresh it before any
            # texture is requested.
            arts = sys.modules.get("ui_art")
            if arts is not None:
                arts._ensure_dir()
        # Phase 3: apply mobile quality preset before ShowBase creates the window.
        _patch_missing_stdlib()
        _apply_mobile_quality()
        _apply_mobile_prc()
        # Patch ui.button() BEFORE Game builds the menus, otherwise no button is
        # registered and taps have nothing to fire.
        _install_tap_clicks(self)
        _install_split_hud()
        # Swap the desktop home screen for the phone one before Game builds
        # it, so the boot prewarm builds the phone layout instead of the
        # desktop panel that no longer gets shown.
        _install_mobile_home()
        super().__init__(show_intro=show_intro)
        # Force the phone-shaped window size after ShowBase creates it.
        # PRC win-size can be overridden by the display system, so we also set
        # it directly here to make sure the verification run gets the expected aspect.
        try:
            win = self.win
            # Android owns the surface size. Requesting a desktop-sized window
            # letterboxes the game into a fixed box instead of filling the
            # display, so leave the native surface alone there.
            if win.is_valid() and not platform_save.is_android():
                # getProperties() is const, so copy before mutating.
                props = WindowProperties(win.getProperties())
                props.setSize(*self._fitted_window_size(*_mobile_window_size()))
                win.requestProperties(props)
        except Exception:
            pass
        # Install touch controls after the game object is fully initialised.
        # The touch layer emits the same Panda3D event names the desktop Game
        # expects, so movement and action logic continues to work unchanged.
        # Load the touch input module via importlib so we don't depend on it
        # being a proper package (no __init__.py needed).
        # Creates the joystick/buttons and starts its own per-frame update task.
        self._touch = touch_input.TouchInput(task=None)
        # Let the touch layer hide movement controls while menus are up, and
        # keep the pause button available in every state.
        self._touch.set_state_provider(lambda: getattr(self, "state", ""))
        # One cluster in single player, two in a local match: the pads have to
        # know the mode to place themselves and to route keys per player.
        self._touch.set_mode_provider(
            lambda: bool(self.save.get("settings", {}).get("single_player", True)))
        # Apply mobile-specific configuration after init.
        self._apply_mobile_window_mode()
        self._apply_mobile_camera()
        self._apply_mobile_defaults()
        # Phase 5: apply UX configuration (thumb zones, safe-area, orientation)
        self._apply_mobile_ux()
        # Mobile Developer Info: give the in-game screen its own engine/Python/
        # ABI/device rows instead of the desktop sheet. Set right after Game is
        # fully initialised, so the in-game menu can read it immediately.
        self.mobile_build_info = _mobile_build_info()
        # Size last: window-mode/fullscreen setup above resets it otherwise.
        self._apply_mobile_window_size()
        _log_diagnostics(self)
        if DEBUG_PROBES:
            _install_audio_probe(self)
            _install_input_probe(self)
        _install_menu_animation(self)
        _install_tap_task(self)
        if DEBUG_PROBES:
            _install_level_end_probe(self)
        _apply_mobile_hud(self)
        _install_tip_copy(self)
        _install_audio_variation(self)
        _install_fps_log(self)
        _install_post_fx(self)
        _install_lifecycle(self)
        _install_demo_stop(self)
        # Boot cost: the intro hides a variable amount of work, so this is the
        # only place that can say how long start-up actually took on the phone.
        try:
            age = _process_age()
            if age is None:
                age = _boot_clock.time() - _BOOT_EPOCH
            print("[AQUA-MOBILE] boot complete in %.1fs" % age, flush=True)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Quit confirmation
    # ------------------------------------------------------------------
    def confirm_quit(self):
        """Ask before closing the game.

        A phone has no window close button, and the lobby needs an explicit way
        out that cannot be hit by accident during a match.
        """
        if getattr(self, "_quit_panel", None) is None:
            self._build_quit_panel()
        self._quit_panel.show()

    def _build_quit_panel(self):
        from direct.gui import DirectGuiGlobals as DGG
        from direct.gui.DirectGui import DirectFrame
        import ui as ui_module

        root = self.aspect2d.attachNewNode("mobile_quit")
        ui_module.blend(root)
        root.setBin("fixed", 80)
        DirectFrame(parent=root, relief=DGG.FLAT, frameColor=(0, 0, 0, 0.74),
                    frameSize=(-2, 2, -1.1, 1.1))
        ui_module.panel(root, 0, 0, 560, 320, 24, style="glass", alpha=0.94,
                        alpha_bottom=0.97, border=ui_module.C["gold"],
                        border_alpha=0.45)
        ui_module.text(root, "QUIT GAME?", 0, 96, 38, ui_module.C["white"],
                       "title", shadow=False)
        ui_module.text(root, "Your shoal is saved automatically.\n"
                             "Close Aqua Rivals 3D now?",
                       0, 28, 20, ui_module.C["muted"], shadow=False)
        ui_module.button(root, -120, -84, 200, 56, "QUIT", self._quit_now, 22,
                         variant="danger")
        ui_module.button(root, 120, -84, 200, 56, "CANCEL", self._hide_quit, 22,
                         variant="secondary")
        root.hide()
        self._quit_panel = root

    def _hide_quit(self):
        if getattr(self, "_quit_panel", None) is not None:
            self._quit_panel.hide()

    def _quit_now(self):
        self.quit_game()

    def end_level(self, reason="time"):
        """Keep the full match length on a phone.

        The shared rule ends the level the moment any player completes every
        objective. On the phone the AI got there in about five seconds (probe:
        reason=objectives, time_left=85.3, level_elapsed=4.7), so a match was
        over before the player touched the screen. Mobile keeps playing until
        the timer runs out; the winner is still decided by objectives, then by
        score, exactly as before.
        """
        if reason == "objectives" and getattr(self, "state", "") == "play":
            # The objective check keeps firing every frame while a mission
            # stays complete, so note it once instead of sixty times a second.
            if not getattr(self, "_mobile_objectives_ignored", False):
                self._mobile_objectives_ignored = True
                print("[AQUA-MOBILE] objectives complete; match runs to the timer",
                      flush=True)
            return
        return super().end_level(reason)

    def start_level(self, *args, **kwargs):
        self._mobile_objectives_ignored = False
        self._mobile_music_ducked = None
        return super().start_level(*args, **kwargs)

    # ------------------------------------------------------------------
    # Pause ducking
    # ------------------------------------------------------------------
    def pause(self):
        """Pause the match and dip the music under the card."""
        super().pause()
        if getattr(self, "state", "") != "pause":
            return
        try:
            base = float(self.save["settings"].get("music_volume", 0.0))
            if base > 0.0 and getattr(self, "_mobile_music_ducked", None) is None:
                self._mobile_music_ducked = base
                self.audio.set_volumes(music_volume=base * 0.45)
        except Exception:
            pass

    def resume(self):
        super().resume()
        if getattr(self, "state", "") != "play":
            return
        ducked = getattr(self, "_mobile_music_ducked", None)
        if ducked is None:
            return
        try:
            self.audio.set_volumes(music_volume=ducked)
        except Exception:
            pass
        self._mobile_music_ducked = None

    def _fitted_window_size(self, target_w, target_h):
        """Scale a phone-aspect target down so it fits the real display.

        A portrait phone window is 1080x1920, which no 1366x768 desktop can
        satisfy; the OS silently rejects the request and nothing changes. Scaling
        by the tightest axis keeps the phone aspect and still resizes.
        """
        try:
            pipe = self.pipe
            max_w = pipe.getDisplayWidth() - 40
            max_h = pipe.getDisplayHeight() - 80
        except Exception:
            return target_w, target_h
        if max_w <= 0 or max_h <= 0 or target_w <= 0 or target_h <= 0:
            return target_w, target_h
        scale = min(1.0, max_w / float(target_w), max_h / float(target_h))
        return max(320, int(target_w * scale)), max(320, int(target_h * scale))

    def _apply_mobile_window_size(self):
        """Request the fitted phone-aspect window size (call this LAST).

        ``_apply_mobile_window_mode`` restores the saved desktop size, so the
        phone aspect has to be requested after it or it is immediately undone.
        """
        win = getattr(self, "win", None)
        if win is None or not win.is_valid():
            return
        if platform_save.is_android():
            # Same reason as above: the Android surface already fills the screen.
            return
        try:
            props = WindowProperties(win.getProperties())
            props.setSize(*self._fitted_window_size(*_mobile_window_size()))
            win.requestProperties(props)
        except Exception:
            pass

    def set_fullscreen(self, enabled, persist=True):
        """Record the fullscreen preference without touching the window.

        The desktop implementation requests a windowed size/origin from
        ``windowed_geometry()`` when leaving fullscreen. Android's surface is
        owned by the activity and already fills the screen, so that request
        only shrinks the render area into a letterboxed box (with a stale
        origin offset) inside the surface. The flag is still stored so the
        settings screen keeps working.
        """
        if platform_save.is_android():
            try:
                self.save.setdefault("settings", {})["fullscreen"] = bool(enabled)
            except Exception:
                pass
            if persist:
                self._save()
            return
        super().set_fullscreen(enabled, persist=persist)

    def _apply_mobile_window_mode(self):
        st = self.save.get("settings", {})
        if not isinstance(st, dict):
            return
        # A phone app runs fullscreen and has no windowed mode, so the stored
        # flag says so instead of claiming a window that cannot exist.  The
        # desktop debug run keeps the windowed phone-aspect window.
        wanted = platform_save.is_android()
        st["fullscreen"] = wanted
        try:
            # Desktop-only window operation; Android has no desktop window
            # manager, so a failure here must not abort the boot.
            self.set_fullscreen(wanted, persist=False)
        except Exception:
            pass

    def _lens_aspect(self, split):
        """Give the lens the surface's aspect instead of squaring it.

        `Game._lens_aspect` finishes on a scalar `setFov(fov)`, which sets the
        horizontal and vertical angles to the same value.  The frustum then
        comes out square and the phone draws it across a 2392x1080 surface, so
        the whole tank is magnified sideways: bubbles land as wide ellipses and
        the reef reads as stretched.  The two angles go in separately here, so
        the field of view keeps the size it has always had and the aspect ratio
        alone decides the framing.
        """
        import math
        width = self.win.getXSize() or _MOBILE_WIN_W
        height = self.win.getYSize() or _MOBILE_WIN_H
        if width <= 0 or height <= 0:
            return
        aspect = (0.5 * width / height) if split else (width / float(height))
        base = math.radians(settings.CAMERA["fov"])
        if split:
            hfov = base
        else:
            # Same vertical framing the 16:9 menu has always had; only the
            # horizontal angle grows with the phone's extra width.
            v16 = 2.0 * math.atan(math.tan(base * 0.5) / (16.0 / 9.0))
            hfov = 2.0 * math.atan(math.tan(v16 * 0.5) * aspect)
        vfov = 2.0 * math.atan(math.tan(hfov * 0.5) / aspect)
        for cam in (getattr(self, "cam", None), getattr(self, "cam2", None)):
            if cam is None or cam.isEmpty():
                continue
            lens = cam.node().getLens()
            lens.setAspectRatio(aspect)
            lens.setFov(math.degrees(hfov), math.degrees(vfov))

    def _apply_mobile_camera(self):
        """One full-screen aquarium, or two side by side for a local match.

        The phone used to force one camera because two-player was not
        implemented there.  Now the mode decides, so LOCAL 2-PLAYER is a real
        split screen with one touch cluster per player.
        """
        if not hasattr(self, "dr1") or not hasattr(self, "dr2"):
            return
        if self._mobile_two_player():
            self._split_cameras()
        else:
            self.dr2.setActive(False)
            self.dr1.setDimensions(0, 1, 0, 1)
            self.dr1.setActive(True)
            self._lens_aspect(split=False)

    def _mobile_two_player(self):
        try:
            return not bool(self.save.get("settings", {}).get("single_player", True))
        except Exception:
            return False

    def _apply_mobile_defaults(self):
        st = self.save.get("settings", {})
        if not isinstance(st, dict):
            return
        # A fresh install starts in the one-thumb mode, but an existing choice
        # is kept: GAME MODE is a real switch on the phone now (split screen and
        # a second touch cluster), so it must not be overwritten every boot.
        st.setdefault("single_player", True)
        self.single_player = bool(st.get("single_player", True))

    # ===================================================================
    # Phase 5: Phone UX
    # ===================================================================

    def _apply_mobile_ux(self):
        """Wire up phone UX: safe areas, touch layout, orientation, overlay.

        The thumb zones are the on-screen joystick and action buttons drawn by
        the touch layer; this method makes sure they are laid out inside the
        safe area and stay correct when the window changes size.
        """
        self._safe_overlay = None
        self._safe_overlay_visible = False
        self._sync_mobile_layout()
        # 'o' swaps landscape/portrait, 'u' shows the safe-area ruler.  A release
        # APK ships neither: a stray press would rotate the surface or paint a
        # ruler across the game.
        if DEBUG_PROBES:
            self.accept("o", self._toggle_orientation)
            self.accept("u", self._toggle_safe_overlay)
        # Re-layout whenever the window is resized or its aspect changes.
        self.accept("window-event", self._on_mobile_window_event)

    def _sync_mobile_layout(self):
        """Recompute safe-area insets from the real window and re-layout UI."""
        win = getattr(self, "win", None)
        if win is None or not win.is_valid():
            return
        width, height = win.getXSize(), win.getYSize()
        self._safe_left = width * _SAFE_AREA_LEFT
        self._safe_right = width * _SAFE_AREA_RIGHT
        self._safe_bottom = height * _SAFE_AREA_BOTTOM
        self._safe_top = height * _SAFE_AREA_TOP

        touch = getattr(self, "_touch", None)
        if touch is not None:
            try:
                touch._relayout(width, height)
            except Exception:
                pass
        self._build_safe_area_overlay()

    def _on_mobile_window_event(self, window=None):
        self._sync_mobile_layout()

    def _toggle_safe_overlay(self):
        """Toggle a thin outline showing where the safe area ends."""
        self._safe_overlay_visible = not getattr(
            self, "_safe_overlay_visible", False
        )
        self._build_safe_area_overlay()

    def _build_safe_area_overlay(self):
        """Draw (or clear) the safe-area outline in pixel space."""
        overlay = getattr(self, "_safe_overlay", None)
        if overlay is not None:
            try:
                overlay.removeNode()
            except Exception:
                pass
            self._safe_overlay = None

        if not getattr(self, "_safe_overlay_visible", False):
            return

        win = getattr(self, "win", None)
        if win is None or not win.is_valid():
            return

        from panda3d.core import LineSegs, TransparencyAttrib

        width, height = win.getXSize(), win.getYSize()
        left = getattr(self, "_safe_left", 0.0)
        right = width - getattr(self, "_safe_right", 0.0)
        bottom = getattr(self, "_safe_bottom", 0.0)
        top = height - getattr(self, "_safe_top", 0.0)

        segs = LineSegs("mobile-safe-area")
        segs.setColor(0.20, 0.90, 1.00, 0.85)
        segs.setThickness(2.0)
        segs.moveTo(left, bottom, 0.0)
        segs.drawTo(right, bottom, 0.0)
        segs.drawTo(right, top, 0.0)
        segs.drawTo(left, top, 0.0)
        segs.drawTo(left, bottom, 0.0)

        node = base.pixel2d.attachNewNode(segs.create())
        node.setTransparency(TransparencyAttrib.MAlpha)
        node.setDepthTest(False)
        node.setDepthWrite(False)
        self._safe_overlay = node

    def _toggle_orientation(self):
        """Swap landscape/portrait dimensions and re-layout everything."""
        global _PHONE_LANDSCAPE
        _PHONE_LANDSCAPE = not _PHONE_LANDSCAPE
        new_w, new_h = self._fitted_window_size(*_mobile_window_size())

        win = getattr(self, "win", None)
        if win is not None and win.is_valid():
            try:
                # getProperties() is const; copy before changing the size.
                props = WindowProperties(win.getProperties())
                props.setSize(new_w, new_h)
                win.requestProperties(props)
            except Exception:
                pass

        try:
            self._lens_aspect(split=False)
        except Exception:
            pass

        self._sync_mobile_layout()


# ---------------------------------------------------------------------------
# Touch input and boot instrumentation
# ---------------------------------------------------------------------------
# On the phone the window moves the pointer (hover, rollover and the menu
# subtitles all react) but a finished tap never reached a DirectButton command,
# so every menu was unclickable and the joystick stayed dead. These helpers
# register each button built through ui.button() with its design-space
# rectangle so a completed tap can invoke the same command, and they log what
# the window reports for taps so device behaviour is measured, not guessed.
_TAP_TARGETS = []
_TAP_PATCHED = False
_HOME_PATCHED = False
# When DirectGui runs a button's own click, the release bridge must not run it
# again.  One timestamp for the whole UI is enough: a native click and a
# bridged tap for the same touch are always within a frame of each other.
_NATIVE_FIRE = {"at": 0.0}


def _install_art_timing():
    """Log any ui_art texture build that costs more than 40 ms.

    A cold boot generates every scrim, glow and pill; on a phone that work sits
    on the boot thread and is the prime suspect for the intermittent stall on
    the intro, so the expensive calls are named.
    """
    try:
        import time as _time
        import ui_art
    except Exception:
        return
    names = ("side_fade", "water_scrim", "radial_glow", "rounded_texture",
             "pill_texture", "knob_texture", "panel_texture",
             "button_texture", "hud_bar", "texture_for")
    for name in names:
        fn = getattr(ui_art, name, None)
        if not callable(fn) or getattr(fn, "_aqua_timed", False):
            continue

        def _wrap(orig, label):
            def wrapper(*args, **kwargs):
                start = _time.time()
                result = orig(*args, **kwargs)
                spent = (_time.time() - start) * 1000.0
                if spent > 40.0:
                    print("[AQUA-PROBE] art %s %.0fms" % (label, spent),
                          flush=True)
                return result

            wrapper._aqua_timed = True
            wrapper.__doc__ = getattr(orig, "__doc__", None)
            return wrapper

        setattr(ui_art, name, _wrap(fn, name))


def _patch_missing_stdlib():
    """Supply helpers that desktop modules use without importing.

    ``ui.HUD.refresh`` calls ``math.ceil`` but ``ui.py`` never imports math, so
    the first level start died with ``NameError: name 'math' is not defined``
    and the menu stayed on screen. The desktop files stay untouched; the
    missing name is given to the already-imported modules instead.
    """
    import math
    import random
    for name in ("ui", "menus", "game", "art3d", "intro", "hud",
                 "aquarium", "ui_art", "fish", "player"):
        module = sys.modules.get(name)
        if module is None:
            continue
        for helper_name, helper in (("math", math), ("random", random)):
            if not hasattr(module, helper_name):
                setattr(module, helper_name, helper)


def _install_tap_clicks(game):
    """Register every DirectButton built by ui.py so a tap can fire it.

    ``menus.py`` binds ``button`` at import time, so patching ``ui.button``
    catches nothing. ``ui.button`` looks up ``DirectButton`` in its own module
    globals when it runs, so replacing that name catches every button with its
    real geometry and command.
    """
    global _TAP_PATCHED
    if _TAP_PATCHED:
        return
    try:
        import ui as _ui
    except Exception as exc:
        print("[AQUA-PROBE] tap patch failed: %r" % (exc,), flush=True)
        return
    factory = getattr(_ui, "DirectButton", None)
    if factory is None:
        return

    def patched(*args, **kwargs):
        command = kwargs.get("command")
        if command is not None:
            def record(*a, _cmd=command, **k):
                _NATIVE_FIRE["at"] = time.time()
                return _cmd(*a, **k)

            kwargs["command"] = record
        widget = factory(*args, **kwargs)
        if widget is not None and command is not None:
            _TAP_TARGETS.append((widget, command))
            # Every screen's buttons register here for the life of the app.
            # The phone home alone is ~12; a cap of 160 evicted the home row
            # once the settings and collection screens had been built, which
            # left buttons that drew but no longer answered a tap.
            del _TAP_TARGETS[:-400]
        return widget

    patched.__doc__ = getattr(factory, "__doc__", None)
    _ui.DirectButton = patched
    _TAP_PATCHED = True


def _install_mobile_home():
    """Use the phone-shaped home screen instead of the desktop one.

    ``menus.MainMenu`` is looked up on the module when ``Game`` builds its
    menu, so pointing it at the phone screen swaps the layout without editing
    a desktop file and without a second copy of the menu logic: the desktop
    flow's ``main_menu.show()`` / ``.refresh()`` keep working unchanged.
    """
    global _HOME_PATCHED
    if _HOME_PATCHED:
        return
    try:
        import menus as _menus
        import mobile_home
        mobile_home.install(_menus)
    except Exception as exc:
        # Falling back is safe: the desktop menu still works, just small.
        print("[AQUA-MOBILE] phone home screen unavailable: %r" % (exc,),
              flush=True)
        return
    _HOME_PATCHED = True
    print("[AQUA-MOBILE] phone home screen installed", flush=True)


def _tap_fire(x_units, y_units):
    """Invoke the command of the registered button under this aspect2d point."""
    from panda3d.core import Point3
    root = getattr(base, "aspect2d", None)
    for widget, command in reversed(list(_TAP_TARGETS)):
        try:
            if widget.isHidden():
                continue
            bounds = widget.getBounds()
            local = widget.getRelativePoint(root, Point3(x_units, 0.0, y_units))
        except Exception:
            continue
        if not bounds:
            continue
        inside = (bounds[0] - 1e-4 <= local.x <= bounds[1] + 1e-4
                  and bounds[2] - 1e-4 <= local.z <= bounds[3] + 1e-4)
        if inside:
            if time.time() - _NATIVE_FIRE["at"] < 0.06:
                print("[AQUA-PROBE] tap: native click handled", flush=True)
                return True
            print("[AQUA-PROBE] tap hit %r" % (
                getattr(command, "__name__", command),), flush=True)
            try:
                command()
            except Exception as exc:
                print("[AQUA-PROBE] tap command failed: %r" % (exc,),
                      flush=True)
            return True
    return False


def _install_tap_task(game):
    """Fire a button command when a press and release complete as a tap."""
    from panda3d.core import MouseButton
    state = {"down": False, "since": 0.0, "moved": 0.0, "x": 0.0, "y": 0.0}

    def _tick(task):
        watcher = getattr(base, "mouseWatcherNode", None)
        if watcher is None:
            return task.cont
        try:
            down = bool(watcher.isButtonDown(MouseButton.one()))
            has = bool(watcher.hasMouse())
            mouse = watcher.getMouse() if has else None
        except Exception:
            return task.cont
        if down:
            if not state["down"]:
                state["down"] = True
                state["since"] = time.time()
                state["moved"] = 0.0
                if mouse is not None:
                    state["x"], state["y"] = mouse.x, mouse.y
            elif mouse is not None:
                state["moved"] = max(
                    state["moved"],
                    abs(mouse.x - state["x"]) + abs(mouse.y - state["y"]))
        elif state["down"]:
            # Firing happens on the mouse1-up event below instead of here.  A
            # phone tap can go down and up inside a single frame, so polling
            # for the down -> up transition missed most taps; and a stale
            # press left the old 1.5 s window rejecting the next real one.
            state["down"] = False
        return task.cont

    def _release():
        watcher = getattr(base, "mouseWatcherNode", None)
        if watcher is None or not watcher.hasMouse():
            return
        try:
            mouse = watcher.getMouse()
        except Exception:
            return
        aspect = base.getAspectRatio() or 1.0
        _tap_fire(mouse.x * aspect, mouse.y)

    # Release, not a poll: the event is delivered however short the tap is.
    base.accept("mouse1-up", _release)
    game.taskMgr.add(_tick, "aqua-tap-task")
    print("[AQUA-PROBE] tap targets registered: %d" % len(_TAP_TARGETS),
          flush=True)


def _install_audio_probe(game):
    """Report which audio backend was created, and whether a sound is real.

    A packaged build cannot be inspected from a shell, and "no sound at all"
    has two very different causes: no audio manager (null backend, every WAV
    loads as a silent placeholder) or a real manager with a dead output device.
    The class names and the decoded length tell them apart.
    """
    if not platform_save.is_android():
        return
    try:
        from panda3d.core import ConfigVariableString
        managers = list(getattr(base, "sfxManagerList", []) or [])
        print("[AQUA-MOBILE] audio managers=%r music=%r cfg=%r" % (
            [type(m).__name__ for m in managers],
            type(getattr(base, "musicManager", None)).__name__,
            ConfigVariableString("audio-library-name").getValue()), flush=True)
        # The concrete OpenAL classes have no Python wrapper, so a working
        # manager still reports the base name through type().  The C++ type
        # name is what says whether OpenAL is actually in use.
        def _tname(obj):
            try:
                return obj.get_type().get_name()
            except Exception:
                return type(obj).__name__

        print("[AQUA-MOBILE] audio types=%r music=%r" % (
            [_tname(m) for m in managers],
            _tname(getattr(base, "musicManager", None))), flush=True)
        sound = game.audio.sfx.get("ui_click")
        if sound is None:
            print("[AQUA-MOBILE] audio: ui_click failed to load", flush=True)
            return
        print("[AQUA-MOBILE] audio ui_click cls=%s length=%.2f vol=%.2f "
              "status=%s" % (
                  _tname(sound), sound.length(), sound.getVolume(),
                  sound.status()), flush=True)
        try:
            sound.play()
            print("[AQUA-MOBILE] audio play -> active=%s status=%s" % (
                sound.getActive(), sound.status()), flush=True)
        except Exception as exc:
            print("[AQUA-MOBILE] audio play failed: %r" % (exc,), flush=True)
    except Exception as exc:
        print("[AQUA-MOBILE] audio probe failed: %r" % (exc,), flush=True)


def _install_menu_animation(game):
    """Drive the home screen's own per-frame motion (the START halo pulse).

    The screen is a desktop ``menus.Screen``, which has no update hook, so the
    mobile layer gives it one only while it is actually on screen.
    """
    def _tick(task):
        menu = getattr(game, "main_menu", None)
        step = getattr(menu, "update", None)
        if step is not None:
            try:
                if not menu.root.isHidden():
                    step(game.clock.getDt())
            except Exception:
                pass
        return task.cont

    game.taskMgr.add(_tick, "aqua-menu-animation")


def _touch_tip(value):
    """Rewrite a keyboard hint as touch instructions.

    The tutorial tips live in ``game.py`` and spell out F / L / arrow keys, which
    a phone player cannot press.
    """
    import re
    if not value:
        return value
    value = re.sub(r"Swim with(\s+\S+){4}\s+\(YOU\)",
                   "Drag the LEFT pad to swim  (YOU)", value)
    value = re.sub(r"Swim with(\s+\S+){4}\s+\(P1\)\s+and\s+ARROW KEYS\s+\(P2\)",
                   "LEFT pad (P1)   and   RIGHT pad (P2)  -  drag to swim", value)
    value = re.sub(r"press\s+\S+(\s*/\s*\S+)?\s+to catch it", "tap CATCH", value)
    value = re.sub(r"^Press\s+\S+(\s*/\s*\S+)?\s+near your own fish to feed it",
                   "Swim to your own fish and tap FEED", value)
    return value


def _install_tip_copy(game):
    """Route every HUD hint through the touch rewrite."""
    hud = getattr(game, "ui", None)
    if hud is None or not platform_save.is_android():
        return
    original = hud.tip

    def tip(value, duration=6.0):
        return original(_touch_tip(value), duration)

    hud.tip = tip


def _install_audio_variation(game):
    """Vary repeated one-shots a few percent so catches never sound identical."""
    audio = getattr(game, "audio", None)
    if audio is None or not platform_save.is_android():
        return
    import random
    original = audio.play
    varied = ("catch", "coin", "chain")

    def play(name, pid=None, rate=None):
        if rate is None and name in varied:
            rate = 1.0 + random.uniform(-0.06, 0.06)
        return original(name, pid, rate)

    audio.play = play


def _install_post_fx(game):
    """One screen-space pass over the 3D view: grade, vignette, AA, bloom.

    Mobile only: the desktop keeps its untouched render path, and
    ``AQUA_POSTFX=1`` forces it on a desktop window for development.
    """
    force = os.environ.get("AQUA_POSTFX") == "1"
    if not platform_save.is_android() and not force:
        return
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        import post_fx as post_fx_module
    except Exception:
        try:
            spec = importlib.util.spec_from_file_location(
                "aqua_post_fx", os.path.join(here, "post_fx.py"))
            post_fx_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(post_fx_module)
        except Exception as exc:
            print("[AQUA-MOBILE] post-fx import failed: %r" % (exc,), flush=True)
            return
    quality = str(save_manager.load()["settings"].get("quality", "low"))
    fx = post_fx_module.install(game, tier=quality,
                               es=platform_save.is_android())
    if fx is not None:
        game._post_fx = fx


def _install_fps_log(game):
    """Log sustained frame rate once, so performance claims have a number."""
    if not platform_save.is_android():
        return
    state = {"t": 0.0, "n": 0, "done": False, "worst": 0.0,
             "task": 0.0, "worst_task": 0.0, "timed": False}

    # The whole per-frame simulation (fish, tanks, cameras, HUD) runs inside
    # Game.update, so timing that one call is the CPU half of the split; what
    # is left of the frame interval is render submission, GPU work and the
    # vsync wait.  Reported numbers are per-frame milliseconds.
    original_update = getattr(game, "update", None)

    def _timed_update(task):
        start = time.perf_counter()
        result = original_update(task)
        spent = (time.perf_counter() - start) * 1000.0
        state["task"] += spent
        if spent > state["worst_task"]:
            state["worst_task"] = spent
        return result

    if original_update is not None:
        try:
            game.taskMgr.remove("aqua_update")
            game.taskMgr.add(_timed_update, "aqua_update")
            state["timed"] = True
        except Exception as exc:
            print("[AQUA-MOBILE] frame timing off: %r" % (exc,), flush=True)

    def _tick(task):
        dt = game.clock.getDt()
        state["t"] += dt
        state["n"] += 1
        state["worst"] = max(state["worst"], dt)
        if state["t"] >= 5.0 and not state["done"]:
            state["done"] = True
            print("[AQUA-MOBILE] fps avg %.1f  worst frame %.0f ms" % (
                state["n"] / state["t"], state["worst"] * 1000.0), flush=True)
            if state["timed"]:
                frame_ms = state["t"] * 1000.0 / state["n"]
                task_ms = state["task"] / state["n"]
                print("[AQUA-MOBILE] frame split: game update %.1f ms (max "
                      "%.1f) of %.1f ms -> render/wait %.1f ms" % (
                          task_ms, state["worst_task"], frame_ms,
                          max(0.0, frame_ms - task_ms)), flush=True)
            return task.done
        return task.cont

    game.taskMgr.add(_tick, "mobile-fps-log")


def _install_demo_stop(game):
    """A visible way out of the demo.

    The demo ran for 42 s with no exit other than the pause button, which does
    not say it leaves the demo.
    """
    if not platform_save.is_android():
        return
    import ui as ui_module
    root = game.aspect2d.attachNewNode("demo_stop")
    ui_module.blend(root)
    # Left of centre under the PLAYER 1 panel: the top-left spot sat behind that
    # panel, and the bottom centre collided with the demo caption and the feed.
    root.setBin("fixed", 200)
    ui_module.button(root, -560, 60, 240, 54, "STOP DEMO", game.show_menu, 20,
                     variant="ghost")
    root.hide()
    shown = {"on": False}

    def _tick(task):
        wants = getattr(game, "state", "") == "demo"
        if wants != shown["on"]:
            shown["on"] = wants
            root.show() if wants else root.hide()
        return task.cont

    game.taskMgr.add(_tick, "mobile-demo-stop")


def _install_split_hud():
    """Hide the centred timer while a split screen is up.

    In split screen the two player panels meet at the top middle, so on a phone
    the timer label has no readable gap left (probe: it rendered behind both
    panels).  The pause button takes that seam instead.  ``ui.py`` is a desktop
    file, so the one method is wrapped here rather than edited there.
    """
    try:
        import ui as ui_module
    except Exception:
        return
    original = getattr(ui_module.HUD, "set_split_screen", None)
    if original is None or getattr(original, "_mobile_split_hud", False):
        return

    def set_split_screen(self, enabled):
        original(self, enabled)
        try:
            if enabled:
                self._timer_label.hide()
            else:
                self._timer_label.show()
        except Exception:
            pass

    set_split_screen._mobile_split_hud = True
    ui_module.HUD.set_split_screen = set_split_screen


def _apply_mobile_hud(game):
    """Move the HUD's timer and tip rows clear of the phone's edge strips.

    The panels and objective rows are placed from class constants patched at
    import time; these two are positioned with literals inside ``ui.HUD``, so
    they are nudged here instead.
    """
    hud = getattr(game, "ui", None)
    if hud is None:
        return
    try:
        import ui as ui_module
        hud._timer_label.setPos(0, ui_module.px(300))   # was 348: cutout band
        hud.tip_text.setPos(0, ui_module.px(-262))      # was -330: gesture strip
    except Exception:
        pass


def _install_lifecycle(game):
    """Pause the match when the app loses focus (home button, app switch).

    A phone can lose focus at any moment. Without this the match clock kept
    running behind the launcher and the player came back to a lost level.
    """
    if not platform_save.is_android():
        return

    # Only a real foreground -> background edge counts.  The first window-event
    # after boot reports "not foreground" while the Android surface is still
    # attaching (probe: it paused a match one second in).
    seen = {"foreground": True}
    try:
        seen["foreground"] = bool(game.win.getProperties().getForeground())
    except Exception:
        pass

    def _on_window(window=None):
        try:
            props = game.win.getProperties()
            foreground = bool(props.getForeground())
        except Exception:
            return
        was_foreground = seen["foreground"]
        seen["foreground"] = foreground
        if foreground or not was_foreground:
            return
        if getattr(game, "state", "") != "play":
            return
        try:
            game.pause()
            game.audio.stop_music()
            print("[AQUA-MOBILE] paused on focus loss", flush=True)
        except Exception:
            pass

    try:
        game.accept("window-event", _on_window)
    except Exception:
        pass


def _install_level_end_probe(game):
    """Log why a level ends, with the clock state at that moment.

    Matches were reaching the results screen a few seconds after starting, which
    says the end condition fires far too early; this names the reason and how
    much level time had actually run.
    """
    original = getattr(game, "end_level", None)
    if original is None:
        return

    def wrapped(reason="time"):
        try:
            print("[AQUA-PROBE] end_level reason=%s time_left=%.1f "
                  "level_elapsed=%.1f state=%s" % (
                      reason, getattr(game, "time_left", -1.0),
                      getattr(game, "level_elapsed", -1.0),
                      getattr(game, "state", "?")), flush=True)
        except Exception:
            pass
        return original(reason)

    game.end_level = wrapped


def _install_input_probe(game):
    """Log the input the Android window actually delivers."""
    if not platform_save.is_android():
        return
    from panda3d.core import MouseButton
    budget = {"n": 0}

    def _log_event(name, *args):
        if budget["n"] >= 60:
            return
        budget["n"] += 1
        print("[AQUA-PROBE] event=%s" % (name,), flush=True)

    for event in ("mouse1", "mouse1-up", "touch", "touch1", "touch1-down",
                  "touch1-up"):
        try:
            game.accept(event, _log_event, [event])
        except Exception:
            pass

    previous = {"b1": None, "ptr": None}

    def _poll(task):
        watcher = getattr(base, "mouseWatcherNode", None)
        if watcher is None:
            return task.cont
        try:
            b1 = bool(watcher.isButtonDown(MouseButton.one()))
        except Exception:
            b1 = None
        if b1 != previous["b1"]:
            previous["b1"] = b1
            print("[AQUA-PROBE] b1=%s" % (b1,), flush=True)
        # No per-frame base.win query here: on Android that resolves to a
        # native surface call and the surface is not always attached.
        return task.cont

    game.taskMgr.add(_poll, "aqua-input-probe")


def make_mobile_game(show_intro=None):
    """Create the Game configured for the phone-mode desktop debug run.

    This is the Phase 1 entry point for the phone-mode desktop verification run.
    """
    return MobileGame(show_intro=show_intro)


# ---------------------------------------------------------------------------
# Mobile boot helpers used by the verification run
# ---------------------------------------------------------------------------
def mobile_boot(show_intro=None):
    """Run a phone-mode desktop boot and return the configured Game.

    This is the function the Phase 1 verification run calls. It creates the
    desktop `Game` configured for a phone-shaped window, one active 3D camera,
    and the single-player default, then returns it so the caller can inspect the
    window, camera and menu state.
    """
    _install_art_timing()
    game = make_mobile_game(show_intro)
    _finalize_mobile_boot(game)
    return game


def _finalize_mobile_boot(game):
    """Finish the mobile boot so the phone-mode window is visible and stable.

    The desktop init hides the window momentarily and reveals it at the end of
    `__init__`. For the mobile verification run we make sure the phone-shaped
    window is mapped and the camera/aspect is synchronized after init, because
    the reveal can leave the window in a state that differs from the phone aspect
    we asked for.
    """
    if not hasattr(game, "win"):
        return
    try:
        if not game.win.is_valid():
            return
        if hasattr(game, "_lens_aspect"):
            game._lens_aspect(split=False)
        if hasattr(game, "_sync_window_aspect"):
            game._sync_window_aspect()
    except Exception:
        pass
