"""Check whether this machine can build the Android app yet.

Run from the project root:

    python Aqua_Rivals_Mobile/packaging/check_android_readiness.py

Prints one line per requirement and exits non-zero if a hard blocker remains.
"""

import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import android_bootstrap  # noqa: E402

OK = "OK  "
BAD = "FAIL"
WARN = "WARN"

results = []


def record(state, name, detail):
    results.append((state, name, detail))


def _env_dir(var):
    value = os.environ.get(var)
    if not value:
        return None
    return value if os.path.isdir(value) else None


def _found_on_path(name):
    return shutil.which(name)


# --- 1. Engine: the hard blocker -------------------------------------------
version = android_bootstrap._current_panda3d_version()
if version is None:
    record(BAD, "Panda3D", "not importable")
elif version >= android_bootstrap.REQUIRED_ENGINE:
    record(OK, "Panda3D", ".".join(map(str, version)))
else:
    record(
        BAD,
        "Panda3D",
        ".".join(map(str, version))
        + " - Android needs >= "
        + ".".join(map(str, android_bootstrap.REQUIRED_ENGINE)),
    )

# --- 2. Python (3.13+ recommended for Android wheels) ----------------------
py = "%d.%d.%d" % sys.version_info[:3]
if sys.version_info >= (3, 13):
    record(OK, "Python", py)
else:
    record(WARN, "Python", py + " - Android wheels target 3.13+")

# --- 3. Android SDK --------------------------------------------------------
sdk = _env_dir("ANDROID_HOME") or _env_dir("ANDROID_SDK_ROOT")
if sdk:
    record(OK, "Android SDK", sdk)
else:
    record(BAD, "Android SDK", "ANDROID_HOME / ANDROID_SDK_ROOT not set")

# --- 4. NDK ----------------------------------------------------------------
ndk = _env_dir("ANDROID_NDK_ROOT")
if ndk:
    ndk_build = os.path.join(ndk, "ndk-build.cmd")
    legacy = os.path.join(ndk, "ndk-bundle", "ndk-build.cmd")
    if os.path.exists(ndk_build) or os.path.exists(legacy):
        record(OK, "Android NDK", ndk)
    else:
        record(WARN, "Android NDK", ndk + " (ndk-build.cmd not found)")
else:
    record(BAD, "Android NDK", "ANDROID_NDK_ROOT not set")

# --- 5. CMake --------------------------------------------------------------
cmake = _found_on_path("cmake") or (
    r"C:\Program Files\CMake\bin\cmake.exe"
    if os.path.exists(r"C:\Program Files\CMake\bin\cmake.exe")
    else None
)
if cmake:
    try:
        out = subprocess.run(
            [cmake, "--version"], capture_output=True, text=True, timeout=20
        ).stdout.splitlines()[0]
    except Exception:
        out = cmake
    record(OK, "CMake", out)
else:
    record(BAD, "CMake", "not found on PATH")

# --- 6. Java / JDK ---------------------------------------------------------
javac = _found_on_path("javac")
if javac:
    record(OK, "Java JDK", javac)
else:
    record(BAD, "Java JDK", "javac not found on PATH")

# --- 7. adb ----------------------------------------------------------------
adb = _found_on_path("adb")
if adb:
    record(OK, "adb", adb)
else:
    record(WARN, "adb", "not on PATH (needed for on-device testing)")

# --- 8. bundletool (needed to turn .aab into installable .apk) --------------
bundletool = _found_on_path("bundletool")
if bundletool:
    record(OK, "bundletool", bundletool)
else:
    record(WARN, "bundletool", "not on PATH (only needed after the .aab exists)")

# --- 9. Connected device ---------------------------------------------------
try:
    if adb:
        lines = subprocess.run(
            [adb, "devices"], capture_output=True, text=True, timeout=20
        ).stdout.splitlines()[1:]
        devices = [l for l in lines if l.strip() and "\tdevice" in l]
    else:
        devices = []
    if devices:
        record(OK, "Device", "%d connected" % len(devices))
    else:
        record(WARN, "Device", "none connected")
except Exception:
    record(WARN, "Device", "could not query adb")


def main():
    width = max(len(name) for _, name, _ in results)
    print("\nAndroid build readiness\n" + "=" * 60)
    for state, name, detail in results:
        print("[%s] %-*s  %s" % (state, width, name, detail))
    print("=" * 60)

    hard_failures = [r for r in results if r[0] == BAD]
    warnings = [r for r in results if r[0] == WARN]
    print(
        "%d ok, %d warning(s), %d blocker(s)"
        % (len(results) - len(warnings) - len(hard_failures), len(warnings),
           len(hard_failures))
    )
    if hard_failures:
        print("\nCannot build yet. Top blocker: %s -> %s"
              % (hard_failures[0][1], hard_failures[0][2]))
        return 1
    print("\nToolchain ready: run `python Aqua_Rivals_Mobile/packaging/"
          "setup_android.py bdist_apps`.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
