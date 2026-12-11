"""Android packaging reference for Aqua Rivals 3D (Phase 4).

IMPORTANT — READ THIS FIRST
============================
Aqua Rivals 3D runs on **Panda3D 1.10.16**, which has **no Android support
whatsoever**. Android deployment was introduced in **Panda3D 1.11.0**, and as of
this writing 1.11.0 is not released on PyPI (latest stable is 1.10.16; 1.11 exists
only as preview builds). Therefore an Android APK for this project **cannot be
produced with the current engine stack**. This file documents the real,
official deployment path so that Phase 4 can be completed once the engine
requirement is met.

There is no `PandaActivity` class, no hand-written `build.gradle`, and no
`jniLibs` step in the modern flow. The earlier stub in this file was incorrect.
The real mechanism is Panda3D's setuptools `bdist_apps` command, which builds an
Android App Bundle (.aab) from a `setup.py`.

HARD REQUIREMENTS FOR ANDROID DEPLOYMENT
========================================
1. Panda3D >= 1.11.0 (Android support was added in 1.11.0; 1.10.x cannot build
   for Android). Not yet on PyPI as a stable release.
2. Python 3.13+ is recommended: it is the first Python with official Android
   support, and is what Panda3D's Android wheels are built against.
3. Android SDK + platform-tools + build tools, with ANDROID_HOME set.
4. Android NDK, with ANDROID_NDK_ROOT set (only needed if building Panda3D from
   source; not needed when using prebuilt Android wheels).
5. Renderer must be `pandagles2` (shaders) or `pandagles` (fixed-function),
   **not** `pandagl` (desktop OpenGL, unavailable on Android).
6. `bundletool` to convert the generated .aab into an installable .apk for
   on-device testing.

MACHINE STATE CHECKED ON THIS SYSTEM
====================================
- Panda3D: 1.10.16 (installed, NO Android support)
- Python: 3.12.10 (with panda3d); 3.15 present elsewhere but without panda3d
- Android NDK: r30 at C:\\Users\\kaish\\Downloads\\android-ndk-r30-windows\\android-ndk-r30
- ANDROID_NDK_ROOT: set
- CMake: 4.4.4 at C:\\Program Files\\CMake\\bin
- Android SDK Platform-Tools (adb, fastboot): installed
- Gradle: not installed (not needed; bdist_apps drives the Gradle build itself)

WHAT IS PROVIDED BELOW
======================
- `ANDROID_BUILD_OPTIONS`: the exact build_apps inputs the official guide
  requires (application_id, android_version_code, platforms, plugins, PRC data).
- `generate_setup_android_py()`: returns a ready-to-use `setup.py` for the
  Android build, matching the official Asteroids example.
- `REQUIRED_ENGINE` / `is_engine_ready()`: a guard so the build never silently
  runs on an Android-incapable Panda3D.
"""

import os
import sys


class EngineCannotBuildAndroid(RuntimeError):
    """Raised when the installed Panda3D cannot target Android."""


# Android deployment was introduced in Panda3D 1.11.0.
REQUIRED_ENGINE = (1, 11, 0)

# Renderers that exist on Android (pandagl does not).
ANDROID_RENDERERS = ("pandagles2", "pandagles")

# Build options required by the official Panda3D Android guide.
ANDROID_BUILD_OPTIONS = {
    # Uniquely identifies the app on Play Store; cannot be changed after upload.
    "application_id": "com.aquarivals.mobile",
    # Monotonic integer bumped for each upload to the Play Store.
    "android_version_code": 1,
    # Build target. Desktop platforms can be added alongside 'android'.
    "platforms": ["android"],
    # Android only has pandagles2 (GLES2/shaders) and pandagles (fixed function).
    "plugins": ["pandagles2", "pandagles", "p3openal_audio"],
    # Renderer selection: GLES2 with fixed-function fallback.
    "extra_prc_data": (
        "load-display pandagles2\n"
        "aux-display pandagles\n"
        "notify-level info\n"
    ),
    "gui_apps": {"AquaRivals3D": "Aqua_Rivals_Mobile/__main__.py"},
}

# Things a complete Android build also needs, for the record.
EXTERNAL_TOOL_REQUIREMENTS = [
    "Android SDK with ANDROID_HOME set (platform-tools, build-tools, platforms).",
    "Android NDK with ANDROID_NDK_ROOT set (only if building Panda3D from source).",
    "bundletool (to convert the .aab into an installable .apk for testing).",
    "A connected device or emulator via adb for on-device testing.",
    "Optional: an upload signing key (cert.pem + private.pem) for Play Store.",
]


def _current_panda3d_version():
    """Return the installed Panda3D version as a tuple, or None if absent."""
    try:
        import panda3d.core as p3d  # noqa: F401
    except Exception:
        return None
    version = p3d.PandaSystem.getVersionString()
    parts = []
    for token in version.split("."):
        digits = "".join(ch for ch in token if ch.isdigit())
        if digits:
            parts.append(int(digits))
        else:
            break
    return tuple(parts)


def is_engine_ready():
    """True if the installed Panda3D can build an Android app bundle."""
    version = _current_panda3d_version()
    if version is None:
        return False
    return version >= REQUIRED_ENGINE


def check_engine(raise_on_fail=True):
    """Check that the installed Panda3D supports Android deployment."""
    version = _current_panda3d_version()
    if version is None:
        message = "Panda3D is not importable; Android build impossible."
    elif version < REQUIRED_ENGINE:
        message = (
            "Installed Panda3D %s cannot build for Android. "
            "Android support requires Panda3D >= %s (currently unreleased on "
            "PyPI; latest stable is 1.10.16)."
            % (
                ".".join(map(str, version)),
                ".".join(map(str, REQUIRED_ENGINE)),
            )
        )
    else:
        return True
    if raise_on_fail:
        raise EngineCannotBuildAndroid(message)
    return False


def generate_setup_android_py():
    """Return a ready-to-use setup.py for the Android App Bundle build.

    Derived from the official Panda3D "Building for Android" guide. Use with:

        python setup_android.py bdist_apps

    which writes dist/<name>-<version>_android.aab. Convert to an installable
    .apk with bundletool, then `adb install` it.

    This only works once Pandas3D >= 1.11.0 is available.
    """
    return '''"""Android App Bundle build for Aqua Rivals 3D (Panda3D bdist_apps)."""
from setuptools import setup

PRC_DATA = """
load-display pandagles2
aux-display pandagles
notify-level info
"""

setup(
    name="AquaRivals3D",
    version="1.0.0",
    options={
        "build_apps": {
            "application_id": "com.aquarivals.mobile",
            "android_version_code": 1,
            "platforms": ["android"],
            "gui_apps": {
                "AquaRivals3D": "Aqua_Rivals_Mobile/__main__.py",
            },
            "plugins": ["pandagles2", "pandagles", "p3openal_audio"],
            "include_patterns": [
                "assets/**/*",
                "**/*.png",
                "**/*.jpg",
                "**/*.egg",
                "**/*.bam",
                "**/*.ogg",
                "**/*.wav",
                "**/*.ttf",
            ],
            "extra_prc_data": PRC_DATA,
            "icons": {"*": "assets/brand/aqua.ico"},
        },
    },
    classifiers=["Topic :: Games/Entertainment"],
)
'''


if __name__ == "__main__":
    print("Android packaging status for Aqua Rivals 3D")
    print("Installed Panda3D:", ".".join(map(str, _current_panda3d_version() or ())) or "not found")
    print("Engine can build Android:", is_engine_ready())
    print()
    if not is_engine_ready():
        check_engine(raise_on_fail=False)
        try:
            check_engine()
        except EngineCannotBuildAndroid as exc:
            print("BLOCKER:", exc)
    print()
    print("External tools still to provide:")
    for item in EXTERNAL_TOOL_REQUIREMENTS:
        print(" -", item)
