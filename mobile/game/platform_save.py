"""Mobile save-path layer.

Chooses where the mobile build stores ``save_data.json``.

- Desktop phone-mode debug run: nothing is redirected, so the desktop save file
  (``settings.SAVE_FILE``) is used and desktop behaviour is untouched.
- Real device (Android): the save is redirected into the app's private data
  directory before the game initialises, because a packaged app cannot rely on
  the working directory being writable and must never write into shared storage.

The private directory is discovered from the environment variables that Android
hosts set:

- ``ANDROID_PRIVATE`` — the app-private files dir (set by python-for-android).
- ``HOME`` — also points at the app-private dir on most Panda3D Android builds.

Nothing here uses ``tempfile``: a temporary directory would silently discard the
player's progress on every launch.
"""

import os
import sys

APP_DIR_NAME = "AquaRivals3D"
SAVE_FILE_NAME = "save_data.json"
AUDIO_MODE_FILE = "audio_mode.txt"
AUDIO_MODES = ("full", "sfx", "off")
# Effects and effects-only is the safe default: the OpenAL mixer on this device
# faulted inside libpanda while long looping music was playing, and shipping a
# game that dies on the home screen is worse than shipping it without music.
DEFAULT_AUDIO_MODE = "full"


def is_android():
    """True when running inside a packaged Android app.

    Panda3D's own deployment stub is not python-for-android: it sets neither
    ``ANDROID_PRIVATE`` nor ``ANDROID_ARGUMENT``, and ``sys.platform`` stays
    ``linux``. Every Android branch therefore stayed dormant on a real device
    while the x86 emulator run looked fine. ``ANDROID_ROOT`` (``/system``) and
    ``ANDROID_DATA`` (``/data``) are set for every Android process by the
    platform itself, so they are the dependable markers; the file probes cover
    a stripped environment.
    """
    if sys.platform.startswith("android"):
        return True
    if "ANDROID_PRIVATE" in os.environ or "ANDROID_ARGUMENT" in os.environ:
        return True
    if os.environ.get("ANDROID_ROOT") or os.environ.get("ANDROID_DATA"):
        return True
    return os.path.exists("/system/build.prop")


def _writable(directory):
    """True when this process can create and write a file in *directory*."""
    probe = os.path.join(directory, ".aqua_write_test_%d" % os.getpid())
    try:
        os.makedirs(directory, exist_ok=True)
        with open(probe, "w", encoding="utf-8") as handle:
            handle.write("ok")
        os.remove(probe)
        return True
    except Exception:
        return False


def _android_data_candidates():
    """Places a packaged Android build may write, best first.

    Panda3D's deploy stub does not always export ``ANDROID_PRIVATE``, and
    ``HOME`` can be unset, so each candidate is tested rather than trusted.
    The external app directory needs no permission on any supported API level
    and survives ``pm clear``-free reinstalls, which makes it a safe fallback.
    """
    candidates = []
    for key in ("ANDROID_PRIVATE", "HOME"):
        value = os.environ.get(key)
        if value and os.path.isabs(value):
            candidates.append(value)
    for root in ("/storage/emulated/0", "/sdcard"):
        candidates.append(os.path.join(root, "Android", "data",
                                       "com.aquarivals.mobile", "files"))
    candidates.append(os.path.abspath(os.getcwd()))
    return candidates


def app_private_data_dir():
    """Return (and create) a persistent, writable data directory.

    Falls back to the platform's conventional per-user data directory when the
    Android markers are absent, so the helper is safe to call on any OS.
    """
    if is_android():
        for candidate in _android_data_candidates():
            directory = os.path.join(candidate, APP_DIR_NAME)
            if _writable(directory):
                return directory
        parts = []
    elif sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        parts = [base]
    elif sys.platform == "darwin":
        parts = [os.path.expanduser("~/Library/Application Support")]
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(
            os.path.expanduser("~"), ".local", "share"
        )
        parts = [base]

    directory = os.path.join(*parts, APP_DIR_NAME) if parts else APP_DIR_NAME
    try:
        os.makedirs(directory, exist_ok=True)
    except OSError:
        # Last resort: the working directory, still better than a tempdir that
        # disappears when the process exits.
        directory = os.path.abspath(APP_DIR_NAME)
        try:
            os.makedirs(directory, exist_ok=True)
        except OSError:
            pass
    return directory


def audio_mode():
    """How much audio the packaged phone build should start with.

    ``full``  - background music and effects.
    ``sfx``   - effects only (the default; see ``DEFAULT_AUDIO_MODE``).
    ``off``   - the engine's null backend, so nothing is ever mixed.

    The value is read from ``audio_mode.txt`` in the app data directory (or in
    the app's external files dir, which is reachable from a developer shell) so
    the audio stack can be switched on a device without rebuilding the APK.
    """
    if not is_android():
        return "full"
    paths = [os.path.join(app_private_data_dir(), AUDIO_MODE_FILE)]
    for root in ("/storage/emulated/0", "/sdcard"):
        paths.append(os.path.join(root, "Android", "data",
                                  "com.aquarivals.mobile", "files",
                                  APP_DIR_NAME, AUDIO_MODE_FILE))
    for path in paths:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                mode = handle.read().strip().lower()
        except Exception:
            continue
        if mode in AUDIO_MODES:
            return mode
    return DEFAULT_AUDIO_MODE


def mobile_preset_marker():
    """Path of the marker that records the one-time phone quality downgrade.

    The downgrade must happen once per install.  Writing a marker file instead
    of a flag inside ``save_data.json`` keeps the save schema untouched (its
    loader validates keys and would drop anything it does not know).
    """
    return os.path.join(app_private_data_dir(), "mobile_preset.txt")


def preset_applied():
    """True once the phone build has already chosen its starting quality."""
    try:
        with open(mobile_preset_marker(), "r", encoding="utf-8") as handle:
            return handle.read().strip() == "1"
    except Exception:
        return False


def mark_preset_applied():
    """Record that the one-time phone downgrade has been written."""
    try:
        with open(mobile_preset_marker(), "w", encoding="utf-8") as handle:
            handle.write("1")
        return True
    except Exception:
        return False


def save_backup_path():
    """Path of the copy taken from the last save that parsed cleanly."""
    return os.path.join(app_private_data_dir(), SAVE_FILE_NAME + ".bak")


def verify_save_integrity(save_path):
    """Keep one good copy of the save; restore it when the live file is broken.

    Android kills processes without warning, and the save is written as one JSON
    pass, so a kill mid-write leaves a truncated file.  That file parses as
    garbage, the loader silently falls back to defaults, and every unlock looks
    lost.  Each launch copies a known-good save to ``save_data.json.bak`` and
    puts it back if the live file no longer parses.

    Returns ``"intact"``, ``"restored"``, ``"restore-failed"`` or
    ``"no-backup"`` so the boot log says which happened.
    """
    import json
    import shutil

    backup = save_backup_path()

    def parses(path):
        try:
            with open(path, "r", encoding="utf-8") as handle:
                json.load(handle)
            return True
        except Exception:
            return False

    if os.path.exists(save_path) and parses(save_path):
        if not parses(backup):
            try:
                shutil.copyfile(save_path, backup)
            except Exception:
                pass
        return "intact"
    if parses(backup):
        try:
            shutil.copyfile(backup, save_path)
            return "restored"
        except Exception:
            return "restore-failed"
    return "no-backup"


def mobile_save_file():
    """Absolute path of the save file the packaged mobile app should use."""
    return os.path.join(app_private_data_dir(), SAVE_FILE_NAME)


def mobile_cache_dir():
    """Absolute path of the generated-texture cache for a packaged app."""
    return os.path.join(app_private_data_dir(), "generated")


def redirect_cache_path(settings_module):
    """Point the generated-texture cache at the app-private directory.

    ``settings`` picks its cache folder at import time and, when the bundled
    assets are read-only, falls back to the desktop per-user location. On
    Android that resolves to ``/data/.local/share/...``, which the app cannot
    create, so every cached texture failed to write *and* failed to decode and
    the menus drew white blocks where the scrims belong.

    ``ui_art`` copies ``settings.CACHE_DIR`` into its own module globals when
    it is imported, so an already-imported copy is updated as well.
    """
    if not is_android():
        return None
    directory = mobile_cache_dir()
    try:
        os.makedirs(directory, exist_ok=True)
    except OSError:
        return None
    settings_module.CACHE_DIR = directory
    art = sys.modules.get("ui_art")
    if art is not None:
        art.CACHE_DIR = directory
        art.PREWARM_FILE = os.path.join(directory, "prewarm.txt")
    return directory


def redirect_save_path(settings_module):
    """Point ``settings.SAVE_FILE`` at the mobile private save file.

    Only does anything on a real device. Returns the path that is now in use, or
    ``None`` when the desktop path was left alone.
    """
    if not is_android():
        return None
    path = mobile_save_file()
    settings_module.SAVE_FILE = path
    return path
