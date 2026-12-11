"""Android App Bundle build for Aqua Rivals 3D (Panda3D ``bdist_apps``).

Run from the project root (the folder containing ``main.py`` and ``settings.py``):

    python Aqua_Rivals_Mobile/packaging/setup_android.py bdist_apps

Output: ``dist/AquaRivals3D-1.0.0_android.aab``.

REQUIREMENTS (enforced below)
-----------------------------
- Panda3D >= 1.11.0. Android deployment does not exist in 1.10.x, which is what
  this project currently runs, so this build refuses to start instead of
  producing a broken bundle halfway through.
- The Android renderer must be ``pandagles2``/``pandagles``; ``pandagl`` is
  desktop-only.

After the bundle is produced, convert it to an installable APK:

    bundletool build-apks \
        --bundle dist/AquaRivals3D-1.0.0_android.aab \
        --output packages.apks \
        --ks debug.ks --ks-key-alias androiddebugkey --ks-pass pass:android

    bundletool install-apks --apks packages.apks

See ``docs/STATUS.md`` for the full Phase 4 status.
"""

import os
import sys

# Make the project root importable so `assets`, `settings` etc. resolve.
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

# The mobile layer sits in plain subdirectories (no packages). Put them on
# sys.path so the freezer can find, and therefore freeze, these modules: a
# frozen app cannot import .py files that were never frozen into the binary.
for _sub in ("game", "controls"):
    _p = os.path.join(_PROJECT_ROOT, "Aqua_Rivals_Mobile", _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Refuse to run on an engine that cannot target Android.
sys.path.insert(0, _HERE)
import android_bootstrap  # noqa: E402

if not android_bootstrap.check_engine(raise_on_fail=False):
    sys.stderr.write(
        "\nCannot build for Android: %s\n"
        % (
            "installed Panda3D %s has no Android support; >= %s is required."
            % (
                ".".join(map(str, android_bootstrap._current_panda3d_version() or ())),
                ".".join(map(str, android_bootstrap.REQUIRED_ENGINE)),
            )
        )
    )
    sys.stderr.write(
        "For a complete build use Aqua_Rivals_Mobile/packaging/build_android.py, which runs this with the Python 3.13 toolchain in .py313 and stages the Android engine wheels. See docs/STATUS.md, Phase 4."
    )
    raise SystemExit(2)

from setuptools import setup  # noqa: E402

PRC_DATA = """
load-display pandagles2
aux-display pandagles
notify-level info

# The bundle keeps the game's own files under assets/, so the search paths have
# to include them or every texture and font lookup misses at runtime.
model-path $MAIN_DIR
model-path $MAIN_DIR/assets
tex-path $MAIN_DIR/assets
tex-path $MAIN_DIR
font-path $MAIN_DIR/assets/fonts
font-path $MAIN_DIR
"""

def _android_version_code():
    """A build code that always outranks the previous install.

    It was hard-coded to 1, so no APK could ever be installed as an update over
    the last one: Android refuses a package with an equal or lower code.  One
    code per minute since 2026-01-01 stays monotonic, fits the 32-bit limit for
    decades, and needs no extra file to keep in sync.
    """
    import time
    return max(1, int((time.time() - 1767225600) // 60))


def _manifest_for_build():
    """A copy of the manifest carrying this build's version code.

    Panda3D uses the template's android:versionCode verbatim, so setting
    ``android_version_code`` alone never reached the APK: the installed package
    still reported versionCode=1.  The copy keeps the tracked file untouched.
    """
    import re
    import tempfile
    source = os.path.join(_HERE, "AndroidManifest.xml")
    with open(source, "r", encoding="utf-8") as handle:
        text = handle.read()
    patched = re.sub(r'android:versionCode="\d+"',
                     'android:versionCode="%d"' % _android_version_code(),
                     text, count=1)
    target = os.path.join(tempfile.gettempdir(), "aqua_android_manifest.xml")
    with open(target, "w", encoding="utf-8") as handle:
        handle.write(patched)
    return target


setup(
    name="AquaRivals3D",
    version="1.0.0",
    options={
        "build_apps": {
            "application_id": "com.aquarivals.mobile",
            "android_version_code": _android_version_code(),
            "platforms": ["android"],
            # Only ABIs whose engine wheel sits in packaging/android_wheels;
            # every extra ABI needs its own wheel. armeabi-v7a is left out:
            # its wheel ships without libcrypto_python and nine libpy.
            # extensions, so a 32-bit install would fail to start rather than
            # fall back cleanly.
            "android_abis": ["arm64-v8a", "x86_64"],
            # panda3d only: the game imports no numpy/PIL, and neither
            # has an Android build.
            "requirements_path": os.path.join(_HERE, "requirements_android.txt"),
            # Landscape: the HUD is designed for 16:9, and the generated
            # manifest leaves orientation unset, so phones ran it portrait.
            "android_manifest_file": _manifest_for_build(),
            "gui_apps": {
                "AquaRivals3D": "Aqua_Rivals_Mobile/__main__.py",
            },
            "plugins": ["pandagles2", "pandagles", "p3openal_audio"],
            "include_modules": [],
            # Everything the game loads at runtime lives under assets/. The
            # old **/*.png and friends also swept up screenshots/, dist/ (a
            # nested copy of the built app, APK included) and
            # Aqua_Rivals_Mobile/.android-sdk (the emulator), which added ~30 MB
            # of dead payload to every install and made the build fail while
            # the emulator was running.
            "include_patterns": [
                "assets/**/*",
            ],
            "exclude_patterns": [
                "**/.cloud-attachments/**",
                "**/.freebuff/**",
                "**/__pycache__/**",
                "**/.git/**",
                "**/*.pyc",
            ],
            "extra_prc_data": PRC_DATA,
        },
    },
    classifiers=["Topic :: Games/Entertainment"],
)
