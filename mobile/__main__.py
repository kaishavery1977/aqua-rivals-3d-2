"""Mobile entry point (Phase 1 phone-mode desktop debug bootstrap).

Run this as a module from the desktop project root:

    python -m Aqua_Rivals_Mobile

It launches the desktop `Game` configured for a phone-shaped window, a single
active 3D camera, and the single-player-vs-AI default so Phase 1 can verify:

- the phone-aspect window opens at the expected size,
- one tank + the home menu appear under one camera,
- the default mode is single-player vs AI,
- the save round-trips (a settings change written here is readable again).

This is *not* the Android-packaged app. Android packaging is Phase 4 and is
deferred until Phase 1 boots and Phase 2 makes the game playable with touch.

The desktop game modules (game.py, settings.py, ui.py, save_manager.py, ...) are
imported from the parent project by virtue of running this from the project root.
"""
import os
import sys
import time
import traceback

try:
    HERE = os.path.abspath(os.path.dirname(__file__))
except NameError:
    # A frozen build (bdist_apps / Android) runs as "__main__" and defines no
    # __file__. Without this the app raised NameError and aborted on launch.
    HERE = os.path.abspath(os.getcwd())
PROJECT_ROOT = os.path.dirname(HERE)

# Desktop modules live at the project root; the mobile layer sits in game/ and
# controls/. A frozen build resolves these through the freezer, not a file path.
sys.path.insert(0, PROJECT_ROOT)
for _sub in ("game", "controls"):
    sys.path.append(os.path.join(HERE, _sub))

PACKAGE_ID = "com.aquarivals.mobile"


# ---------------------------------------------------------------------------
# Startup log
# ---------------------------------------------------------------------------
# A phone has no terminal, and a Python exception during boot closes the app
# with nothing on screen. Every boot appends a line to startup.log so a
# "it crashes on the intro" report can be turned into a real traceback. The
# external copy is the one a file manager (or adb pull) can reach:
#
#   Android/data/com.aquarivals.mobile/files/startup.log
def _log_dirs():
    dirs = []
    try:
        import platform_save
        private = platform_save.app_private_data_dir()
        if private:
            dirs.append(private)
    except Exception:
        pass
    for root in ("/storage/emulated/0", "/sdcard"):
        dirs.append(os.path.join(root, "Android", "data", PACKAGE_ID, "files"))
    return dirs


def _log(text):
    """Append *text* to every writable startup log, then echo to stdout."""
    written = []
    for directory in _log_dirs():
        try:
            os.makedirs(directory, exist_ok=True)
            path = os.path.join(directory, "startup.log")
            with open(path, "a", encoding="utf-8") as handle:
                handle.write(text)
            written.append(path)
        except Exception:
            continue
    print("[AQUA-MOBILE] log -> %s" % (written or "nowhere"), flush=True)
    return written


def _main():
    _log("\n=== boot %s ===\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
    import mobile_app  # noqa: E402  (path setup above must run first)

    # Before anything reads the save: point it at app-private storage (no-op on
    # desktop) and restore the backup if the last write was cut short.
    try:
        import platform_save
        import settings as desktop_settings
        platform_save.redirect_save_path(desktop_settings)
        print("[AQUA-MOBILE] save integrity: %s" %
              platform_save.verify_save_integrity(desktop_settings.SAVE_FILE),
              flush=True)
    except Exception as exc:
        print("[AQUA-MOBILE] save integrity check skipped: %r" % (exc,),
              flush=True)

    game = mobile_app.mobile_boot(show_intro=True)
    # Window resizes are applied on the next frame(s), so step a few frames
    # before reporting a size that would otherwise read as the pre-resize one.
    for _ in range(6):
        try:
            game.taskMgr.step()
        except Exception:
            break
    print("Mobile Phase 1 boot: phone-mode desktop debug run started.")
    print("Window handle:", getattr(game, "win", None))
    try:
        print("Window size:", game.win.getXSize(), "x", game.win.getYSize())
    except Exception as e:
        print("Could not read window size:", e)
    print("Single player default:", game.single_player)
    try:
        active = 0
        for cam in (game.cam, game.cam2):
            dr = cam.node().getDisplayRegion(0)
            if dr is not None and dr.is_active():
                active += 1
        print("Active cameras:", active)
    except Exception as e:
        print("Could not count active cameras:", e)
    print()
    print("Mobile boot complete - entering the game loop.")

    # Hand control to the Panda3D main loop. This does not return; without
    # it the packaged Android app boots, prints, and exits immediately,
    # which on a phone looks exactly like a crash on launch.
    game.run()


if __name__ == "__main__":
    try:
        _main()
    except SystemExit:
        raise
    except BaseException:
        trace = traceback.format_exc()
        print(trace, flush=True)
        _log("boot failed:\n" + trace)
        raise
