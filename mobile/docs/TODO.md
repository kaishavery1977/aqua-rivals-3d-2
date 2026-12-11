# Mobile todo

Current phase: **Phase 1 — phone-mode desktop boot**.

## Phase 1

- [ ] Finish reading the desktop code Phase 1 depends on:
  - `Aqua3D/game.py` — window defaults, `_setup_cameras`, `_setup_televisions`,
    `_lens_aspect`, `_on_screen_aspect_ratio`, `run_game`, `showcase`, state
    transitions, boot queue, save path.
  - `Aqua3D/main.py` — desktop entry point and defaults.
  - `Aqua3D/input.py` — existing input device and bindings.
  - `Aqua3D/save_manager.py` — where the save lives and how it loads/saves.
- [ ] Create mobile bootstrap:
  - `Aqua_Rivals_Mobile/game/__init__.py`
  - `Aqua_Rivals_Mobile/game/mobile_app.py`
  - `Aqua_Rivals_Mobile/game/platform_save.py`
  - `Aqua_Rivals_Mobile/__main__.py`
- [ ] Run the phone-mode desktop boot and confirm:
  - window opens at phone aspect,
  - one tank + home menu appear,
  - save round-trips.

## Phase 2

- [ ] Not started.

## Phase 3

- [ ] Not started.

## Phase 4

- [ ] Not started.

## Phase 5

- [ ] Not started.
