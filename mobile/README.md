# Aqua Rivals 3D — Mobile (Android-first)

This folder is the **mobile build target only**. It does **not** touch the Windows
desktop build (`AquaRivals3D.exe`, `aqua.spec`, `installer.iss`). The desktop
game stays exactly as it is.

## What this is

A phone version of the same Aqua Rivals 3D game, built as a separate product
from the Windows `.exe`. The game logic itself (species, levels, economy,
objectives, AI, menus, save, procedural fish/crab art) already lives in the
repo's `Aqua3D/` modules and is portable. What changes for mobile is the
platform layer: window/entry point, single active camera, touch input,
phone-appropriate quality and performance, and the Android packaging.

## Target order

1. **Android-first.** Panda3D's Android story is the most real one we have in
   2026; iOS is a later, separate effort if asked.
2. **Single-player vs AI is the mobile default.** A phone user has one set of
   thumbs, not two keyboards. Local two-player on one phone is a later optional
   phase, not the first target.

## Phases

- **Phase 1 — phone-mode desktop boot.** Get the game booting on a
  phone-shaped window with one camera and the home menu, single-player vs AI,
  with save round-tripping, **before** any Android packaging. This proves the
  core game works at phone scale using pure game code.
- **Phase 2 — touch controls.** Map the existing actions to a virtual joystick
  / D-pad plus big touch buttons, as an input layer that emits the same action
  set desktop keyboard input gives.
- **Phase 3 — phone-friendly art and performance.** Lower mobile default
  quality, cap crowds/effects/fish detail, profile the procedural fish build.
- **Phase 4 — Android packaging.** Bundle the game with an Android-ready
  Panda3D and wrap it in a real Android app shell. This is the gating risk.
- **Phase 5 — phone UX after boot.** Touch onboarding, settings layout,
  pause/resume that survives phone interruptions, optional shared-device
  two-player later.

## Build rules

- Work in this folder. Desktop files (`Aqua3D/*.py`, `aqua.spec`,
  `installer.iss`, `dist/`, etc.) are **inputs only**, not edited by mobile
  work.
- Each phase has a concrete deliverable stated in its own docs file. No phase
  is "done" until its deliverable is actually true.
- Phase 4 is the gate. If the Android packaging cannot be made to build and boot
  on a real device, the mobile deliverable waits on that, and we don't pretend
  earlier phases "solve" mobile.

## Docs

- `docs/PLAN_PHASE_BY_PHASE.md` — the approved plan, phase by phase.
- `docs/STATUS.md` — current phase, what's done, what's next, known blockers.
- `docs/DECISIONS.md` — the decisions that shaped this plan.
- `docs/TODO.md` — the actionable todo list for the current phase.

## Source map (inputs, not edited by mobile work)

Desktop game modules live in `Aqua3D/` at the repo root:
- `Aqua3D/game.py` — state machine, boot queue, cameras, save, settings, intro
- `Aqua3D/game.py` telemetry: `PLAYER_MAX`, `TELE_MAX`, `SCREEN_W`, `SCREEN_H`,
  `ASPECT_RATIO`, `_setup_cameras`, `_lens_aspect`, `_setup_televisions`,
  `_on_screen_aspect_ratio`, `run_game`, `showcase`
- `Aqua3D/settings.py` — all tuning, species, levels, objectives, economy,
  `QUALITY`, `apply_quality_live`, `single_player`, `ai_difficulty`
- `Aqua3D/input.py` — input device and key bindings
- `Aqua3D/player.py` — movement/actions from `down_keys`
- `Aqua3D/fish.py` — procedural fish
- `Aqua3D/save_manager.py` — save load/save/reset
- `Aqua3D/audio.py` — sound
- `Aqua3D/art3d.py`, `Aqua3D/ui_art.py` — procedural art data and palette
- `Aqua3D/main.py` — desktop entry point and defaults

Fonts shipped by the game:
- `assets/fonts/LuckiestGuy-Regular.ttf`
- `assets/fonts/ComicNeue-Regular.ttf`
- `assets/fonts/ComicNeue-Bold.ttf`
