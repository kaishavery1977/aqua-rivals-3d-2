"""One-command Android build for Aqua Rivals 3D.

Runs the real Panda3D ``bdist_apps`` pipeline and turns the resulting App
Bundle into an installable, debug-signed universal APK:

    python Aqua_Rivals_Mobile/packaging/build_android.py
    python Aqua_Rivals_Mobile/packaging/build_android.py --install

Output
------
    dist/aquarivals3d-1.0.0_android.aab   the bundle (Play Store upload format)
    dist/AquaRivals3D-universal.apk       sideload / adb install this one

Why this script exists
----------------------
Panda3D 1.11 can target Android, but ``bdist_apps`` obtains the engine for the
device by running::

    pip download panda3d --platform android_arm64

That wheel is not on PyPI and not on archive.panda3d.org. The maintainer
publishes prebuilt Android engine wheels at https://rdb.name/ instead, so this
script stages them locally and points pip at them with ``PIP_FIND_LINKS``.

Toolchain this script expects (all inside the project, nothing global):
    Aqua_Rivals_Mobile/.py313/          portable CPython 3.13, because the
                                        published Android wheels are cp313
    Aqua_Rivals_Mobile/.py313/...       host Panda3D 1.11 cp313 wheel, protobuf
    packaging/android_wheels/           the cp313 Android engine wheels
    packaging/bundletool-all-*.jar      Google bundletool
    packaging/debug.keystore            generated on first run
"""

import glob
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MOBILE = os.path.join(ROOT, "Aqua_Rivals_Mobile")

PY313 = os.path.join(MOBILE, ".py313", "python", "python.exe")
WHEELS = os.path.join(HERE, "android_wheels")
DIST = os.path.join(ROOT, "dist")
KEYSTORE = os.path.join(HERE, "debug.keystore")
APKS = os.path.join(DIST, "aquarivals3d.apks")
APK = os.path.join(DIST, "AquaRivals3D-universal.apk")

AAB_NAME = "aquarivals3d-1.0.0_android.aab"
STORE_PASS = "android"
KEY_ALIAS = "androiddebugkey"

# abi in the bundle -> platform tag Panda3D asks pip for
WHEEL_URL = "https://rdb.name/panda3d-1.11.0-cp313-cp313-{}.whl"


def log(message):
    print("[android] " + message, flush=True)


def fail(message):
    sys.stderr.write("\n[android] ERROR: " + message + "\n")
    raise SystemExit(1)


def java_tool(name):
    """Locate java/keytool without relying on PATH being set up."""
    home = os.environ.get("JAVA_HOME")
    if home:
        candidate = os.path.join(home, "bin", name + ".exe")
        if os.path.exists(candidate):
            return candidate
    found = shutil.which(name)
    if found:
        return found
    for base in (r"C:\Program Files\Java", r"C:\Program Files\Eclipse Adoptium",
                 r"C:\Program Files\Microsoft"):
        for match in sorted(glob.glob(os.path.join(base, "*", "bin", name + ".exe")),
                            reverse=True):
            return match
    return None


def find_adb():
    """Locate adb, including the winget/platform-tools install locations."""
    found = shutil.which("adb")
    if found:
        return found
    candidates = []
    for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        root = os.environ.get(var)
        if root:
            candidates.append(os.path.join(root, "platform-tools", "adb.exe"))
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        candidates.append(os.path.join(local, "Android", "Sdk", "platform-tools", "adb.exe"))
        candidates.extend(sorted(glob.glob(os.path.join(
            local, "Microsoft", "WinGet", "Packages", "Google.PlatformTools*",
            "platform-tools", "adb.exe"))))
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def bundletool_jar():
    matches = sorted(glob.glob(os.path.join(HERE, "bundletool-all-*.jar")))
    if not matches:
        fail("bundletool jar missing; download bundletool-all-<ver>.jar from "
             "https://github.com/google/bundletool/releases into packaging/")
    return matches[-1]


def ensure_wheel(platform_tag):
    """Download the Android engine wheel for one platform tag if absent."""
    target = os.path.join(WHEELS, "panda3d-1.11.0-cp313-cp313-%s.whl" % platform_tag)
    if os.path.exists(target):
        return target
    import urllib.request
    os.makedirs(WHEELS, exist_ok=True)
    url = WHEEL_URL.format(platform_tag)
    log("downloading %s" % url)
    urllib.request.urlretrieve(url, target)
    return target


def ensure_keystore(keytool):
    if os.path.exists(KEYSTORE):
        return
    log("creating debug keystore")
    subprocess.check_call([
        keytool, "-genkeypair", "-v", "-keystore", KEYSTORE,
        "-storepass", STORE_PASS, "-alias", KEY_ALIAS, "-keypass", STORE_PASS,
        "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
        "-dname", "CN=Android Debug,O=Android,C=US",
    ], stdout=subprocess.DEVNULL)



def normalise_python_module_libs(aab_path):
    """Rename bundled C-extension modules to the name Android's loader expects.

    Panda's frozen bootstrap resolves a module such as ``math`` with
    ``find_library('py.math')``, i.e. it opens ``libpy.math.so``. The deploy
    step copies CPython extensions from the Android wheel verbatim, keeping the
    full ABI suffix (``libpy.math.cpython-313-x86_64-linux-android.so``), so the
    lookup misses and the import raises ModuleNotFoundError. Rewriting the
    entries to the short name makes them loadable.
    """
    pattern = re.compile(r"^(libpy\.[A-Za-z0-9_]+)\.cpython-3\d+-[^/]*\.so$")
    tmp = aab_path + ".tmp"
    renamed = 0
    with zipfile.ZipFile(aab_path, "r") as src,             zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            name = item.filename
            base = name.rsplit("/", 1)[-1]
            match = pattern.match(base)
            if match:
                name = name[: len(name) - len(base)] + match.group(1) + ".so"
                renamed += 1
            info = zipfile.ZipInfo(name, date_time=item.date_time)
            info.compress_type = zipfile.ZIP_DEFLATED
            dst.writestr(info, src.read(item.filename))
    os.replace(tmp, aab_path)
    log("normalised %d python extension libs to libpy.<name>.so" % renamed)


def main(argv):
    install = "--install" in argv

    if not os.path.exists(PY313):
        fail("portable Python 3.13 not found at %s (the Android wheels are cp313)" % PY313)

    for platform_tag in ("android_arm64", "android_armv7a", "android_x86_64"):
        ensure_wheel(platform_tag)

    java = java_tool("java")
    keytool = java_tool("keytool")
    if not java or not keytool:
        fail("no JDK found; install one or set JAVA_HOME")

    os.makedirs(DIST, exist_ok=True)
    ensure_keystore(keytool)

    env = dict(os.environ)
    # This is what lets pip resolve `panda3d` for android_arm64 at all.
    env["PIP_FIND_LINKS"] = WHEELS

    # OneDrive / antivirus can hold a handle on the previous build tree, which
    # makes bdist_apps die with "Access is denied" while clearing build/android.
    # Clear it ourselves first, retrying briefly, instead of failing the build.
    stale = os.path.join(ROOT, "build", "android")
    for _ in range(6):
        if not os.path.isdir(stale):
            break
        shutil.rmtree(stale, ignore_errors=True)
        if os.path.isdir(stale):
            time.sleep(0.5)

    log("building app bundle (Panda3D bdist_apps)")
    subprocess.check_call(
        [PY313, os.path.join(HERE, "setup_android.py"), "bdist_apps"],
        cwd=ROOT, env=env,
    )

    aab = os.path.join(DIST, AAB_NAME)
    if not os.path.exists(aab):
        fail("bdist_apps finished but %s is missing" % aab)
    log("bundle: %s (%.1f MB)" % (aab, os.path.getsize(aab) / 1048576.0))
    normalise_python_module_libs(aab)

    log("signing + generating universal APK")
    subprocess.check_call([
        java, "-jar", bundletool_jar(), "build-apks",
        "--bundle=" + aab,
        "--output=" + APKS,
        "--ks=" + KEYSTORE,
        "--ks-key-alias=" + KEY_ALIAS,
        "--ks-pass=pass:" + STORE_PASS,
        "--key-pass=pass:" + STORE_PASS,
        "--mode=universal",
        "--overwrite",
    ])

    with zipfile.ZipFile(APKS) as archive, \
            archive.open("universal.apk") as source, open(APK, "wb") as target:
        shutil.copyfileobj(source, target)

    with zipfile.ZipFile(APK) as apk:
        names = apk.namelist()
    libs = [n for n in names if n.startswith("lib/")]
    log("apk: %s (%.1f MB, %d native libs)" % (APK, os.path.getsize(APK) / 1048576.0, len(libs)))
    if not any("libpanda.so" in n for n in libs):
        fail("APK has no engine library; the Android wheel did not get bundled")

    if install:
        adb = find_adb()
        if not adb:
            fail("adb not found; install platform-tools or set ANDROID_HOME")
        log("installing on connected device")
        subprocess.check_call([adb, "install", "-r", APK])
        subprocess.check_call([adb, "shell", "am", "start", "-n",
                               "com.aquarivals.mobile/org.panda3d.android.PythonActivity"])
    else:
        log("done. Install with:  adb install -r \"%s\"" % APK)
        log("or re-run with --install while a device is connected")


if __name__ == "__main__":
    main(sys.argv[1:])
