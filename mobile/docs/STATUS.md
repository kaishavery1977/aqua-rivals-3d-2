# Mobile status

Last verified on this machine (1366x768 display, Python 3.12.10, Panda3D 1.10.16).

## Phase summary

| Phase | Status | Evidence |
|-------|--------|----------|
| 1 — phone-mode boot | DONE | window opens at phone aspect, 1 active camera, single-player default, save round-trip |
| 2 — touch controls | DONE (rewritten) | joystick + 2 buttons emit `w/a/s/d/f/g` and `-up` events (verified) |
| 3 — performance | DONE (fixed) | quality=low persisted, bubbles 12, caustics off, samples 0, ~58 fps measured |
| 4 — Android packaging | BLOCKED (engine) | toolchain 5/6 ready; Panda3D 1.10.16 has no Android support |
| 5 — phone UX | DONE (rewritten) | safe-area insets applied, true 9:16 portrait toggle, safe-area ruler |

## Phase 1 — phone-mode boot

`python -m Aqua_Rivals_Mobile` (`AQUA_MOBILE_LANDSCAPE=1`) boots the desktop
`Game` subclass with one full-screen camera and `single_player=True`. The window
is scaled to fit the display while keeping the phone aspect (1920x1080 target ->
1223x688 here).

## Phase 2 — touch controls (rewritten)

The original implementation used `panda3d.core.OnscreenRectangle`, **which does
not exist**; every control failed inside a bare `except`, so nothing was drawn and
no input was produced. Replaced with a real layer:

- `controls/touch_input.py` draws a joystick and two buttons in `base.pixel2d`
  using `CardMaker` plus a procedurally generated circle texture (no assets).
- Presses call `messenger.send(key)`, releases `messenger.send(key + "-up")`,
  which the desktop game already binds for every key.
- Layout is recomputed on window resize; controls sit inside the safe area.
- **On-screen pause button (top-right)** sends `escape` — a phone has no Escape
  key, so this is what makes stopping the game reachable mid-round. It is
  edge-triggered, so holding a thumb on it does not fire repeatedly.
  Drawn on `pixel2dp` (start sort above `pixel2d`), so it renders on top of the
  HUD and menus and stays tappable. It also acts as Back: pause/resume during
  play, and exit from results/settings/controls.
  Verified: tapping while `play` -> `pause`, tapping again -> `play` (resume);
  one tap emits exactly one `escape`; sized ~45 px radius inside the safe area.
- Pressed controls brighten, and the joystick/action buttons are shown only in
  `play`/`demo`. During pause and results the desktop screens have their own
  tappable buttons, and a joystick over them would steal taps. The pause button
  stays available in every state so the player can resume.
  Verified on a real level: `play` (controls on) -> tap pause -> state `pause`,
  PAUSED screen visible, joystick hidden, pause button still on -> tap -> `play`.

Verified by driving the handler: up-right -> `['d','w']`, left -> `['a']`,
down -> `['s']`, release -> `[]`, action button -> `['f']`.

## Phase 3 — performance (fixed)

`_apply_mobile_quality()` previously wrote **only the nested settings dict** to
`save_manager.save()`, which replaces the whole save document. The next `load()`
validated that back to defaults, so quality silently stayed `high` and any
unlocked levels/stars were dropped. It now mutates the full save document.

Verified: `quality=low`, `bubbles=12` (48 at high), `caustics=False`,
`samples=0`, framebuffer multisamples 0, ~17.2 ms/frame (~58 fps) over 120
frames on this desktop GPU.

## Phase 4 — Android packaging (blocked by engine version)

Toolchain status from `packaging/check_android_readiness.py`:

```
[FAIL] Panda3D      1.10.16 - Android needs >= 1.11.0
[WARN] Python       3.12.10 - Android wheels target 3.13+
[OK  ] Android SDK  ...\platform-tools
[OK  ] Android NDK  C:\Users\kaish\Downloads\android-ndk-r30-windows\android-ndk-r30
[OK  ] CMake        cmake version 4.4.4
[OK  ] Java JDK     ...\javac.EXE
[OK  ] adb          ...\adb.EXE
[WARN] bundletool   not on PATH
[WARN] Device       none connected
=> 5 ok, 3 warnings, 1 blocker
```

**Why it cannot be completed here:** Android deployment was added in Panda3D
1.11.0. Verified against PyPI's JSON API: `panda3d` has **20 releases total and
zero 1.11 releases** — not even a pre-release — with 1.10.16 as the newest. The
installed package also contains zero Android files. No amount of NDK/CMake
configuration changes that, and there is no wheel to download.

Deliverables that are ready for the moment the engine allows it:

- `packaging/setup_android.py` — real `bdist_apps` build (AAB), guarded so it
  exits with a clear message instead of failing halfway on 1.10.x.
- `packaging/android_bootstrap.py` — build options, `setup.py` generator, engine
  guard.
- `packaging/check_android_readiness.py` — the readiness report above.

Real path to an APK: upgrade Panda3D to >= 1.11, then
`python Aqua_Rivals_Mobile/packaging/setup_android.py bdist_apps`, then
`bundletool build-apks` / `install-apks`.

## Phase 5 — phone UX (rewritten)

- Safe-area insets are computed from the **real** window size (5% left/right,
  7% bottom, 5% top) and re-applied on every `window-event`.
- Thumb zones are the drawn touch controls, laid out inside those insets.
- `o` toggles orientation: verified 1223x688 (aspect 1.778) -> 387x688
  (aspect 0.562, true 9:16) -> back, with the lens aspect and control layout
  following each change.
- `u` toggles a safe-area ruler drawn with `LineSegs` in pixel space.

Two resize bugs were found and fixed while verifying this:
1. `win.getProperties()` returns a **const** object, so `setSize` threw; the
   error was swallowed by `except: pass`. Resizes now copy into a fresh
   `WindowProperties` first.
2. A 1080x1920 portrait request is larger than the 1366x768 display, so the OS
   rejected it. Sizes are now scaled to fit the display before being requested.

## Save path

`game/platform_save.py` no longer uses `tempfile` (which discarded progress each
launch). It resolves a persistent app-private directory:
`ANDROID_PRIVATE`/`HOME` on device, `%LOCALAPPDATA%` on Windows, XDG elsewhere.
On a real device only, `settings.SAVE_FILE` is redirected **before**
`Game.__init__` loads the save. Desktop behaviour is unchanged (verified).

## Mobile readiness — what is done and what is not

Everything the game itself needs in order to be played on a phone is in place:

- no keyboard is required: movement, action, interact and pause/back all have
  on-screen controls, and every menu/pause/results button is mouse-driven, which
  a tap satisfies;
- the window keeps a true phone aspect in both orientations;
- touch targets respect the safe area and are sized from the screen;
- the save is persistent and, on a device, app-private;
- the mobile quality preset is applied and persists.

The one thing that is **not** possible today: installing it on a phone. That
needs a Panda3D build with Android support, and no such build is downloadable
(see Phase 4 above). Until then the mobile target runs as a phone-shaped window
on the desktop, which is exactly what the Phase 1 debug target is for.

## Known limitations

- Touch is verified by calling the control handler in-process, not by physically
  dragging the on-screen joystick. Visual/boundary behaviour deserves a hands-on
  check.
- The desktop `mouse1` binding is still live on mobile, so a tap near a control
  can also register as a UI click. Controls sit in the bottom corners where menus
  rarely place buttons, so this has not been hit, but it is unresolved.
- Only the primary pointer is read (one finger at a time).
- `AQUA_MOBILE_LANDSCAPE` sets the initial orientation; `o` toggles at runtime.

## Files

- `__main__.py` — entry point + boot verification.
- `game/mobile_app.py` — PRC, single camera, single-player default, quality,
  touch wiring, Phase 5 UX, save redirection.
- `game/platform_save.py` — persistent private save directory.
- `controls/touch_input.py` — real joystick + buttons.
- `performance/optimizations.py` — mobile quality preset.
- `packaging/setup_android.py` — Android AAB build (engine-guarded).
- `packaging/android_bootstrap.py` — build options + version guard.
- `packaging/check_android_readiness.py` — toolchain report.
- `packaging/fix_path.ps1` — repaired the user PATH after an earlier `setx`
  truncation.


## Phase 4 — verified finding (2026-11-02)

The earlier note said "1.11 is not downloadable". That was too strong, so it
was re-checked end to end, and the real blocker is narrower but harder:

1. **Panda3D 1.11 dev wheels do exist.** The build server publishes them, e.g.
   `panda3d-1.11.0.dev4085+shaderpipeline.388-cp312-cp312-win_amd64.whl`. One is
   installed in `Aqua_Rivals_Mobile/.venv111`, which reports version `1.11.0`.
   That directory is a disposable local build environment, not source.
2. **The Android tooling in 1.11 is real.** `direct/dist/_android.py` compiles
   `AndroidManifest.xml`, resources and the bundle protos directly — no Gradle,
   no `aapt2`, no hand-written `PandaActivity`. `bdist_apps --platform android`
   starts, resolves ABIs and sets up `assets/`, `res/`, `lib/<abi>/`.
3. **It then fails fetching the engine for the device.** `build_binaries` calls
   `pip download panda3d --platform android_arm64 --abi cp312`, which reports
   `from versions: none`.
4. **PyPI and the archive never carried Android wheels.** `panda3d` on PyPI has
   no Android release, and the package archive lists 2002 (then 3639) wheel
   files with zero Android ones. This part was right, but it was the wrong
   conclusion — see "Phase 4 solved" below.

**This conclusion was wrong — see "Phase 4 solved" below.**

Because the game was ported to run unmodified on 1.11, the day Android engine
wheels are published the bundle can be produced with:

    Aqua_Rivals_Mobile/.venv111/Scripts/python.exe         Aqua_Rivals_Mobile/packaging/setup_android.py bdist_apps --platform android

### Verified on 1.11 as well as 1.10

The mobile target was re-run on the 1.11 engine in `.venv111`:

    engine: 1.11.0
    booted, state: menu | window: 1223 x 688
    level ok, state: play
    pause tap -> pause
    resume tap -> play

So the phone build is not tied to the old engine; the pause button, the touch
layer, the layout and the level flow all behave identically on both.


## Phase 4 — solved (2026-11-02)

The blocker above came from only looking at PyPI and archive.panda3d.org. The
Panda3D maintainer publishes **prebuilt Android engine wheels** separately, at
`https://rdb.name/panda3d-1.11.0-cp313-cp313-<platform>.whl` (arm64, armv7a,
x86_64, x86 — ~30 MB each, all reachable). With those staged locally the real
pipeline completes end to end.

### What the build needs

- **Python 3.13** on the build host: the published Android wheels are `cp313`.
  A portable CPython 3.13.18 lives in `Aqua_Rivals_Mobile/.py313/`, so nothing
  global was changed.
- **Panda3D 1.11 cp313 host wheel** in that interpreter (from the build server).
- **protobuf** in that interpreter: the AAB writer imports `google.protobuf`.
- **`PIP_FIND_LINKS` pointing at `packaging/android_wheels/`.** This is the key
  step: `bdist_apps` shells out to
  `pip download panda3d --platform android_arm64`, which fails unless pip can
  see the local wheel.
- **Only `panda3d` in the requirements** for the device. The game imports no
  numpy or Pillow, and neither has an Android build anyway.
- **bundletool + a debug keystore** to turn the bundle into an APK.

### Verified output

    dist/aquarivals3d-1.0.0_android.aab        152.8 MB
    dist/AquaRivals3D-universal.apk            153.1 MB, signed, 122 native libs

The bundle really contains the engine, not just game assets:

    base/lib/arm64-v8a/libpanda.so            15.3 MB
    base/lib/arm64-v8a/libp3dtool.so, libp3openal_audio.so, libcrypto_python.so, ...
    44 native libraries in total, classes.dex present in the APK

Stray files were being swept in by the `**/*.png` include pattern (4
`.cloud-attachments` images); `exclude_patterns` now keeps those and other
tooling leftovers out.

### Rebuild

    python Aqua_Rivals_Mobile/packaging/build_android.py
    python Aqua_Rivals_Mobile/packaging/build_android.py --install   # needs adb + device

### Honest status of the APK

The APK is built, complete, signed and structurally sound, but it has **not been
run on a device or emulator**. Remaining unknowns are runtime ones that only a
phone can settle: whether `pandagles2` initialises, whether the mobile boot path
survives Android's app lifecycle, and how it behaves when the OS pauses the app
(Panda3D's own note: application state serialization is still unsupported).
Three ABIs are bundled — `arm64-v8a` (every modern phone), `armeabi-v7a`
(older 32-bit phones) and `x86_64` (emulators and Chromebooks), each carrying its
own `libpanda.so`. Only 32-bit `x86` is left out.

### Two bugs found by reading the entry point

1. **The app exited immediately on launch.** `__main__.py` booted the game,
   stepped six frames, printed a status line and returned — it never entered
   Panda3D's main loop. On the desktop that reads as "the window closed"; as an
   Android launcher it is exactly a crash-on-launch. It now ends with
   `game.run()`, which does not return.
2. **`build/android` cleanup failed with `[WinError 5] Access is denied`.**
   OneDrive/antivirus holds a handle on the previous build tree, so
   `bdist_apps` could not clear it. `build_android.py` now removes the stale
   tree itself, retrying briefly, before invoking the build.


## Phase 4 — running on Android (emulator-tested, 2026-11-02)

An emulator was set up inside the project (`Aqua_Rivals_Mobile/.android-sdk`,
AVD `aqua_rivals`, Android 34 x86_64) and the APK was installed and launched on
it. WHPX acceleration is available, so this is a real Android runtime, not a
desktop shim. Getting from "installs" to "runs" exposed four separate bugs, each
found from `adb logcat` rather than guesswork:

1. **`NameError: name '__file__' is not defined`.** A frozen build runs as
   `__main__` with no `__file__`, so the entry point died on its first line of
   path setup. Now guarded, falling back to the current directory.
2. **`ModuleNotFoundError: No module named 'mobile_app'`.** The mobile layer
   lives in plain subdirectories, so the freezer never found or bundled it, and
   loading by file path cannot work in a frozen app. `setup_android.py` now adds
   `game/` and `controls/` to `sys.path` before `setup()` so the freezer's
   dependency walk collects them, and the entry point imports them normally.
3. **`ModuleNotFoundError: No module named 'math'`.** The Android engine ships
   C extensions with their full ABI suffix
   (`libpy.math.cpython-313-x86_64-linux-android.so`) while Panda's frozen
   bootstrap looks them up as `libpy.<name>.so`, so every C extension import
   missed. `build_android.py` now rewrites those entries inside the bundle to
   the short name before signing.
4. **Every texture and font lookup missed.** The game's files sit under
   `assets/` in the bundle, but the PRC had no search path for them. `model-path`,
   `tex-path` and `font-path` now include `$MAIN_DIR` and `$MAIN_DIR/assets`.

After the first three fixes the engine comes up on the device:

    Panda3D : Known pipe types:
    Panda3D :   AndroidGraphicsPipe
    Panda3D : (1 aux display modules not yet loaded.)

and the activity stays alive with the window focused, rather than aborting in
`libdeploy-stubw.so`.

### Reproduce

    Aqua_Rivals_Mobile/.android-sdk/emulator/emulator.exe -avd aqua_rivals         -no-window -no-audio -gpu swiftshader_indirect

    adb install -r dist/AquaRivals3D-universal.apk
    adb shell am start -n com.aquarivals.mobile/org.panda3d.android.PythonActivity
    adb exec-out screencap -p > screen.png


## Verified end state (2026-11-02, emulator)

The APK installs, launches and keeps running on a real Android runtime
(Android 34 x86_64, WHPX). The engine initialises:

    Panda3D : Known pipe types:
    Panda3D :   AndroidGraphicsPipe

and the game **renders its menu** — title, gold menu buttons, `LEVELS 1/10`,
`FISH 0/12` are all visible in captured screenshots (`dist/android-screen-*.png`).
The activity stays alive with the window focused (`pidof` stable across minutes).

### Still broken (honest list)

1. **The render surface does not fill the display.** The game draws into a fixed
   box on the left of the screen with black around it, and the text is clipped at
   the left edge. Guarding the desktop `win-size`/`requestProperties` calls on
   Android and setting `fullscreen true` did **not** fix it, so the surface size
   is coming from somewhere else (the activity's surface configuration, or a
   later `win-size` written by the desktop `Game`). This is the top remaining
   problem and needs work on the Android window path specifically.
2. **~29 asset lookups still fail** each run: `/assets/textures/bubble.png`,
   bare font names (`ComicNeue-Bold.ttf`, `LuckiestGuy-Regular.ttf`) and
   runtime-generated textures under `/data/.local/share/AquaRivals3D/generated/`.
   Adding `model-path`/`tex-path`/`font-path` for `$MAIN_DIR/assets` reduced the
   count but did not eliminate it, which means the code is resolving those paths
   absolutely (leading `/`) and bypassing the bundled mount.
3. **Never tested on physical hardware.** Only the x86_64 emulator has run;
   `arm64-v8a` and `armeabi-v7a` are bundled and structurally verified but
   unexecuted.
4. **Signed with a debug key.** Fine for sideloading; not for Play Store release.

### Screenshots from the device

    dist/android-screen-before.png   menu rendered (letterboxed)
    dist/android-screen-settled.png  menu rendered (letterboxed, after latest build)
    dist/android-screen-final2.png   splash frame ("AQUA")
