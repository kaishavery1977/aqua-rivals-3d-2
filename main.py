"""Start Aqua Rivals 3D.

Run from the game folder:  python main.py
"""
import os
import sys
import time
import traceback


def _crash_log(text):
    """Append the traceback next to the save file; None if nothing is writable."""
    try:
        import settings          # no ShowBase yet: safe before the game starts
        path = os.path.join(settings.DATA_DIR, "crash.log")
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text)
        return path
    except Exception:
        return None


def _pre_window_mode():
    """Ask for the saved window mode before Panda creates the window.

    A 1280x720 decorated window that then switches to borderless fullscreen
    flashes: the player sees a small framed window, then a resize.  Declaring
    the mode up front means the window is born in its final shape and nothing
    is restyled once it is on screen.

    This must run *after* `game` is imported, because the last PRC entry wins
    and game.py sets a default size of its own.  A capture tool that picks its
    own size (AQUA_WIN_W/H) opts out.
    """
    if os.environ.get("AQUA_WIN_W") or os.environ.get("AQUA_WIN_H"):
        return
    try:
        from save_manager import load as load_save
        if not load_save()["settings"].get("fullscreen"):
            return
    except Exception:
        return
    lines = []
    if sys.platform == "darwin":
        lines.append("fullscreen #t")
    else:
        try:
            import ctypes
            width = int(ctypes.windll.user32.GetSystemMetrics(0))
            height = int(ctypes.windll.user32.GetSystemMetrics(1))
        except Exception:
            return
        if width < 640 or height < 360:
            return
        lines += ["undecorated #t", "win-size %d %d" % (width, height),
                  "win-origin 0 0"]
    try:
        from panda3d.core import loadPrcFileData
        loadPrcFileData("", "\n".join(lines))
    except Exception:
        pass


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        from game import Game
        _pre_window_mode()
        # The startup intro plays for a real player and is skipped by the
        # verification tools (which build Game() directly).
        game = Game(show_intro=True)
        game.run()
    except Exception:
        report = traceback.format_exc()
        traceback.print_exc()
        # A crash on a machine we cannot see is only fixable if the report
        # carries the platform, the Python version and the full traceback.
        header = """
---- %s | %s | Python %s | %s ----
""" % (time.strftime("%Y-%m-%d %H:%M:%S"), sys.platform,
       sys.version.split()[0], " ".join(sys.argv))
        path = _crash_log(header + report)
        print()
        print("Aqua Rivals 3D could not start.")
        if path:
            print("The full error was saved to: %s" % path)
        print("Make sure you installed the requirements:  pip install -r requirements.txt")
        print("Then run this file from the game folder:  python main.py")
        try:
            print()
            input("Press Enter to close...")
        except Exception:
            pass
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
