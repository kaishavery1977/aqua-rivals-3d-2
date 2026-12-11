# Mobile plan — phase by phase

## Scope

- New mobile workspace: `Aqua_Rivals_Mobile/` inside the repo.
- Desktop build is **untouchable input only**: `AquaRivals3D.exe`,
  `aqua.spec`, `installer.iss`, and the desktop game modules in `Aqua3D/`
  are read by mobile work, not edited by it.
- Target order: **Android-first**, iOS later if asked.
- Mobile default mode: **single-player vs AI**, because a phone user has one
  set of thumbs. Local two-player on one phone is a later optional phase.

## What moves as-is (no rewrite)

- `settings.py` — all numbers, species, levels, objectives, economy,
  `QUALITY`, `apply_quality_live`, `single_player`, `ai_difficulty`.
- `fish.py`, `player.py`, `mission_manager.py`, `level_manager.py`,
  `score_manager.py`, `save_manager.py`, `audio.py` — logic, not platform.
- `game.py` state machine, boot queue, camera rig, save, settings, intro
  logic.
- `art3d.py`, `ui_art.py` — procedural fish/crab/building data and palette.

## What changes for mobile

- Platform layer: window/entry point, single active camera, touch input,
  phone-appropriate quality and performance, Android packaging, phone save
  path.

---

## Phase 1 — phone-mode desktop boot

Goal: prove the core game boots on a phone-shaped window with one camera and
the home menu, single-player vs AI, with save round-tripping, **before** any
Android packaging.

Deliverable: a phone-mode desktop debug run where the window opens at phone
aspect, one tank + home menu appear, and the save round-trips.

Work:
- One active camera instead of the desktop dual-display split. Reuse existing
  lens/aspect/FOV logic; leave split-screen in the desktop build.
- Phone-shaped default window (landscape for a side-swimming game) and
  recompute lens aspect the same way the desktop code already does.
- Drop the Windows fullscreen-borderless path; phone apps are fullscreen by
  default.
- Keep the intro boot queue and loading bar tuned for a smaller screen and
  slower cold start; get the menu under a transition instead of a blank screen.
- Platform save path layer: desktop keeps its current behavior; mobile writes
  the save into the app's private data dir, not next to whatever the unpack
  folder happens to be.

## Phase 2 — touch controls for a thumb

Goal: make the game playable end to end on a phone-shaped window with touch,
not just startable.

Deliverable: the game is playable with touch on a phone-shaped window.

Work:
- Virtual joystick or D-pad for movement (up/down/left/right).
- One or two big touch buttons for catch/feed and inspect (map to existing
  action/interact).
- Input layer that emits the same action set desktop keyboard input gives, so
  `player.py`, the AI, and menus stay untouched. Desktop keeps keyboard;
  mobile adds touch.
- Layout controls in screen corners/edges, out of the play area and out of the
  fish panels, big enough for thumbs.
- Optional drag-to-pan camera as a touch input that nudges the camera target,
  layered on top of the existing camera rig.

## Phase 3 — phone-friendly art and performance

Goal: hold a steady target frame rate on real phone hardware at the default
quality.

Deliverable: the phone build runs at the target frame rate at the default
mobile quality on real phone hardware.

Work:
- Default the mobile build to a lower mobile quality preset than the desktop
  default.
- Cap crowds, bubbles, plant density, caustics, specks, and fish detail for
  phone so the GPU isn't asked to draw a desktop-grade scene.
- Profile the procedural fish build on target, not just desktop, and keep
  per-fish build cost low.
- Consider atlasing where it's cheap and reduce many small decodes at boot.
  This is tightening the existing prewarm queue, not rewriting it.

## Phase 4 — Android packaging

Goal: an Android package that installs on a real phone and boots into the home
menu. "Done" means a real device boot, not an emulator only.

Deliverable: an Android package that boots on a real phone into the home menu.

Work:
- Build or obtain an Android-ready Panda3D for the pinned version, or an
  Android-ready Panda3D distribution if one exists.
- Wrap the Python game in an Android app shell with a real activity/entry point
  so the phone launches it as an app.
- Bundle game assets for Android: LuckiestGuy-Regular.ttf, ComicNeue-* fonts,
  sounds, procedurally-built art that must ship.
- Handle phone lifecycle: pause on incoming call / app switch, resume without
  losing state, quit without corrupting the save. The save code already
  validates and clamps, which is exactly what mobile needs.
- Orientation and resolution handling for real phones, not just the debug
  window.

Risk note: this is the gating phase. Panda3D on Android is doable in principle
but is not a simple "pip install and you have an APK" story in 2026, and the
docs I'd normally rely on are not returning cleanly right now. Phase 4 waits
until Phase 1 boots and Phase 2 makes the game playable; we do not pretend
earlier phases "solve" mobile.

## Phase 5 — phone UX after boot

Goal: make the phone experience feel like a phone app, not a desktop game
shrunk onto a phone.

Deliverable: first-open players understand the touch controls, and the phone
lifecycle is handled cleanly.

Work, in order:
1. Touch-control onboarding for first-open players, extending the existing
   `how_to` screen rather than building a new manual.
2. Touch control customization later if the game stays long-term.
3. Orientation choice later if both portrait and landscape work cleanly.
4. Phone-friendly settings screen (volume, quality, controls, audio). Settings
   data is already in `save_data.json`; the screen is the only new bit.
5. Pause/resume that survive phone interruptions cleanly.
6. Optional shared-device two-player on one phone later, if wanted.

---

## Sequence rule

Do the phases in order. Each phase has a deliverable that must be true before
the next phase starts. Phase 4 is the gate: if it cannot build and boot on a
real device, the mobile deliverable waits on that.
