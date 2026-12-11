# Mobile port audit — everything that still needs to be phone-specific

Audit date: 2026-11-04. Scope: every screen, system and input path the Android
build can reach, compared against what a phone player actually needs.

This is a **plan for approval**, not a changelog. Nothing here is implemented
yet. Items already finished (fullscreen, the intro wordmark on the home screen,
OpenAL audio, the BGMI-style lobby) are marked DONE and only listed where they
still have loose ends.

## How this was audited

- Read every screen class: `menus.MainMenu`, `LevelSelect`, `Collection`,
  `HowToPlay`, `Settings`, `DeveloperInfo`, `Controls`, `Pause`, `Results`
  (`menus.py`), plus `intro.Intro`, `ui.HUD`, `demo.DemoDirector`,
  `Aqua_Rivals_Mobile/controls/touch_input.py`, `mobile_app.MobileGame`,
  `mobile_home.MobileHomeMenu`.
- Cross-checked the phone overrides in `mobile_app.py` (window, camera, quality,
  audio mode, tap bridge, safe overlay) against the desktop behaviour they
  replace.
- Checked the live device build (`com.aquarivals.mobile`, vivo I2407, Android 16,
  2392x1080) for the paths that were touched recently — fullscreen, lobby, mode
  sheet, settings, match, audio.

## Priorities

| Tag | Meaning |
| --- | --- |
| **P1** | Wrong or missing on a phone. A player hits this in the first five minutes. |
| **P2** | Works, but reads badly on a phone: too small, too keyboard-flavoured, or in the gesture zone. |
| **P3** | Polish / nice-to-have. |

Effort: **S** = under an hour, **M** = a session, **L** = multi-session.

---

## 0. System / platform layer

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| SYS-1 | P1 | S | **Android BACK exits the app instantly.** Verified on device: `KEYCODE_BACK` closed the game mid-lobby. Should behave like ESC — close the mode sheet, leave a screen, pause a match — and only quit from the lobby, ideally with a double-press confirm. Needs a `window-event`/key bridge in `mobile_app`. |
| SYS-2 | P1 | M | **No app-lifecycle handling.** Nothing handles the app losing focus (home button, notification, app switch). The match clock keeps running, music keeps playing, and returning can land mid-level. Needs pause-on-background, music stop/restore, and a resume guard. |
| SYS-3 | P1 | S | **Multi-touch is unproven.** The joystick and action buttons are driven from a single `mouseWatcherNode` position, so swimming and tapping CATCH at the same moment is likely impossible — the core game gesture. Verify two thumbs on the device; if it fails, drive the controls from Panda touch events (`touch1..touchN`) instead of the mouse bridge. |
| SYS-4 | P2 | S | **Keep-screen-on not confirmed.** No `KEEP_SCREEN_ON` anywhere in the project; the engine may set it, but the screen timeout was only suppressed by `svc power stayon` during testing. Verify, then set the flag if the display sleeps mid-match. |
| SYS-5 | P2 | S | **Dev toggles shipped live.** `o` (orientation) and `u` (safe-area ruler) are still bound in `_apply_mobile_ux`, and `_install_*_probe` prints `[AQUA-PROBE]` lines on every launch. Gate both behind one debug flag for release builds. |
| SYS-6 | P2 | S | **Safe area is a percentage, not real insets.** `_SAFE_AREA_*` are fixed fractions of the window; a punch-hole camera in landscape sits exactly where the lobby wordmark and the pause button are. Either read real insets through the activity or keep a conservative hard margin on the camera side. |
| SYS-7 | P3 | S | **Version/update scheme.** `android_version_code` is fixed at 1 in `setup_android.py`, so no update can ever be installed over the current build. Needs a version bump step in the build script. |

## 1. Intro (`intro.py`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| INT-1 | P1 | S | **"PRESS ANY KEY TO SKIP"** (`intro.py:622`) is untrue on a phone. Should read TAP TO SKIP on Android. Same file also mentions key-skipping in its docstring. |
| INT-2 | P2 | M | **Composition never verified at 2.215:1.** The intro is authored against a 16:9 design frame; the hint sits at `y = -320` and the tagline at `-56`, both of which move relative to the bottom gesture strip on the phone. Capture the intro on device and adjust anchors/budgets. |
| INT-3 | P2 | S | **Full 3.8 s intro on every cold start** even after it has been seen once. `intro_seen` already selects a shorter grammar — consider always using it on Android, or shortening `black` + `logo`. |
| INT-4 | P3 | S | **Intro audio not re-verified end-to-end** after the OpenAL fix (bed loop, ducking, sting). The probe only proved a one-shot; a full intro pass with the log would close it. |

## 2. Home / lobby (`mobile_home.py`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| HOM-1 | P1 | S | **Wordmark sits ~3 % from the left edge**, exactly where a landscape camera cutout lands. Move the lockup inside the safe area (and keep the glow inside it too). |
| HOM-2 | P2 | S | **Mode sheet overlaps the MODE card and START**, and its panel edge extends past the last row. Sheet should sit above the primary cluster and hug its rows. |
| HOM-3 | P2 | S | **CAMPAIGN row gives no progress context** ("CONTINUE THE TEN LEVELS" always). Show the actual next level and star total, like the desktop caption does. |
| HOM-4 | P2 | M | **START has no mode memory feedback.** It always starts the mode selected in the sheet, but after a campaign run the lobby still reads SINGLE PLAYER. Either persist the last chosen mode or label START with what it will do. |
| HOM-5 | P3 | S | **No route to credits.** DEVELOPER INFO is only reachable through Settings; the desktop menu has the same, so this is consistency-only. |
| HOM-6 | P3 | M | **Static lockup.** The intro assembles the same wordmark letter by letter; a short one-shot reveal (no loading bar) would tie the two screens together. |

## 3. Level select (`menus.LevelSelect`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| LVL-1 | P1 | M | **Typography is desktop-sized.** Level names 15 px, mission summaries 12 px, star chips 22 px — on the phone that is 18–22 device px, below comfortable reading. Needs a phone type scale (names ~24, summaries ~18) and a re-laid card. |
| LVL-2 | P2 | S | **BACK is a bottom-left 220x46 button** (`-520, -310`), inside the Android back-gesture lane. Move navigation to a consistent top-left arrow on every screen. |
| LVL-3 | P3 | S | **No scrolling.** Ten cards fit exactly; an eleventh level would clip. Worth a scroll/paging container before content grows. |

## 4. Fish collection (`menus.Collection`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| COL-1 | P1 | M | **Card text is 12–17 px** (name, status, rarity, value) with a 100x67 portrait — on a 6.7" screen the rarity and value rows are barely legible. Phone type scale + larger portraits. |
| COL-2 | P2 | M | **No tap-to-expand.** A collected fish deserves a detail sheet (big portrait, value, where it was caught) — this is the natural phone interaction and the desktop card has the data already. |
| COL-3 | P3 | S | **Undiscovered hints share a row with rarity** and rely on `hide()` toggling; at phone size the swapped label reads as a glitch. Give the hint its own row. |

## 5. How to play (`menus.HowToPlay`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| HTP-1 | P1 | M | **The whole screen is keyboard copy**: "W A S D swim", "F action", "G interact", "ARROWS swim", "ESC pauses", "TWO AQUARIUMS. ONE KEYBOARD." None of that is true on a phone. Rewrite for touch: left thumb joystick, CATCH/FEED and INSPECT buttons, pause button top-right. |
| HTP-2 | P1 | M | **Two 600-wide panels at 14–18 px** cannot fit on a phone legibly. Needs a single-column, paged or scrollable layout with larger type. |
| HTP-3 | P2 | S | **`refresh()` still reads `settings.DEFAULT_BINDINGS`** and rewrites key names, so even a rewritten screen would re-inject keyboard labels on a mode switch. |

## 6. Settings (`menus.Settings`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| SET-1 | P1 | S | **GAME MODE toggle offers LOCAL 2P, which the phone build cannot run** (`dr2` is disabled and `single_player` is forced on). Hide the row on Android, or label it unsupported. |
| SET-2 | P1 | S | **KEY BINDINGS opens the keyboard remap screen**, which is meaningless on a phone. Hide it and use that row for touch options instead (button size, joystick side, left-hand mode). |
| SET-3 | P1 | M | **Quality choices do not survive a restart.** `_apply_mobile_quality()` writes `quality = "low"` (and `ai_difficulty = "easy"`) into the save on *every* boot, so EFFECTS QUALITY and FISH DETAIL snap back. Downgrade once, then respect the player's choice with a device-appropriate cap. |
| SET-4 | P1 | S | **Verify sliders drag under touch.** The volume sliders rely on continuous mouse movement; the tap bridge fires on `mouse1-up`. If a drag does not move the handle, volume cannot be changed at all. |
| SET-5 | P2 | M | **Row geometry is desktop-sized**: 19 px labels, 44x38 steppers, 104x40 toggles, 380-wide sliders. On the phone the +/- hit areas are ~66x57 device px — usable but cramped; targets should be at least 48 dp and spaced. |
| SET-6 | P2 | S | **VSYNC is not a phone setting** — the surface refresh is owned by the OS/engine. Hide on Android (same treatment the FULLSCREEN row just got). |
| SET-7 | P2 | S | **Developer strip and DEVELOPER INFO button are 13 px** and sit at the very bottom, partly in the gesture lane. |
| SET-8 | P3 | S | **No master mute** although `Game.toggle_mute()` exists. A one-tap mute belongs in the pause card on a phone. |

## 7. Controls remap (`menus.Controls`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| CTL-1 | P1 | S | **Unreachable concept on a phone**: 12 "press a key" buttons for two players. Hide the screen on Android (see SET-2) and replace with a touch-layout screen. |
| CTL-2 | P2 | M | **No touch layout customisation**: button size, joystick left/right, opacity, and a "floating joystick" option are the phone equivalents of key remapping. |

## 8. Developer info (`menus.DeveloperInfo`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| DEV-1 | P2 | M | **11 px credits across a 1220-wide region** are unreadable on the phone. Needs a phone layout (stacked sheets, one column) rather than the two-column desktop page. |
| DEV-2 | P3 | S | The BUILD sheet already reports ANDROID / ABI / DEVICE / engine version correctly (`_mobile_build_info`), but the note still describes "low-power" copy written before the audio and fullscreen work. Refresh the wording. |

## 9. Pause (`menus.Pause`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| PAU-1 | P1 | S | **"ESC to resume" is printed on the pause card.** On a phone it must say tap RESUME (or show no hint at all). |
| PAU-2 | P1 | S | **Pause button collides with the AI HUD panel.** The touch pause button is placed at the top-right inset, which is exactly where `ui.HUD` draws the second player panel (`PANEL_X 332, PANEL_Y 242`, 600x186). Move the button below the panel or shrink the panel on phone. |
| PAU-3 | P3 | S | Music keeps playing unducked under the pause card; a light duck would sell the pause. |

## 10. Results (`menus.Results`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| RES-1 | P1 | S | **The button row is inside the gesture lane.** NEXT LEVEL / RETRY / LEVEL SELECT sit at `y = -250`, MAIN MENU at `-294` (~99 device px above the bottom edge), under the Android gesture pill. Raise the whole action row. |
| RES-2 | P2 | M | **Stat rows are 14 px labels with 20–26 px values** in a 1080x646 panel; the six rows read as a wall of small numbers on a phone. Larger rows, fewer per screen, or a scroll. |
| RES-3 | P3 | S | No confirmation on NEXT LEVEL, so a mistap at the end of a match jumps straight into the next level. |

## 11. In-game HUD (`ui.HUD`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| HUD-1 | P1 | M | **The timer sits at `y = 348`** (~522 px above centre, i.e. 18 px from the top edge on a 1080-tall surface) and the tip line at `y = -330` (~45 px above the bottom) — both in the cutout/gesture strips. Re-anchor the top and bottom bands of the HUD for the phone. |
| HUD-2 | P1 | S | **Tip/toast text collides with the touch controls.** Toasts run `y = -140..-188` and the demo captions use the tip line, both crossing the joystick/action cluster on a 6.7" screen. Move the feed to the top-centre or shorten it. |
| HUD-3 | P2 | M | **Everything is desktop-scaled**: 15 px objective rows (5 max at 19 px pitch), 12–13 px coin/heart icons, 20–24 px player headers. A phone HUD wants the score and timer bigger, the objective list shorter. |
| HUD-4 | P2 | S | **Happiness/heart row is decorative on phone** and competes for space with the objective list; consider hiding it at low quality. |
| HUD-5 | P3 | S | No safe-area awareness; with a notch the left panel can slide under the camera. |

## 12. Demo (`demo.py`)

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| DEM-1 | P1 | S | **Captions are keyboard instructions**: "Player 1 swims with W A S D", "press F / L to catch", "ESC to return to the menu". Rewrite for touch, and stop prefixing every caption with "DEMO - ESC to skip". |
| DEM-2 | P2 | S | The demo ends after 42 s with no on-screen exit other than the pause button; add a visible STOP control while `state == "demo"`. |

## 13. Local two-player

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| L2P-1 | P1 | S/M | **The lobby offers LOCAL 2-PLAYER but the build cannot run it**: `_apply_mobile_camera` disables `dr2` and `_apply_mobile_defaults` forces `single_player = True`. Either remove the row (S) or build a real two-thumb split-screen with two control clusters (L). This needs your decision. |

## 14. Campaign / level flow

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| CAM-1 | P2 | S | **Continue jumps straight in** with no "Level 4 - Coral Garden" confirmation; on a phone that is a surprise start. Show the target level on the CAMPAIGN row and in a short pre-level card. |
| CAM-2 | P2 | S | `end_level` is already patched so the AI cannot end a match in five seconds; that mobile rule should be visible somewhere (How to play says "complete every objective first to win instantly", which no longer applies on phone). |

## 15. Audio

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| AUD-1 | P1 | S | **Volume sliders unverified under touch** (same root as SET-4). Music volume, sfx volume and the mute path all need one device pass. |
| AUD-2 | P2 | M | **No audio focus / interruption handling**: another app's music keeps playing under the game, and a phone call does not duck anything. |
| AUD-3 | P2 | S | **Music does not stop when the app is backgrounded** (see SYS-2). |
| AUD-4 | P3 | S | No mute control in the HUD or pause card (see SET-8). |

## 16. Performance / quality

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| PER-1 | P1 | M | **Settings vs forced preset** (root cause of SET-3): `_apply_mobile_quality` must run once, not every boot, and must not silently switch AI difficulty after the player changed it. |
| PER-2 | P2 | M | **No frame-rate visibility or adaptive fallback.** There is no FPS readout on phone and no automatic step-down if the device throttles. A dev-gated FPS counter plus a "reduce effects when below 25 fps" rule would protect the experience. |
| PER-3 | P2 | S | **Boot cost not measured on device.** `_install_art_timing` logs textures over 40 ms but nothing reports total boot time; the intro hides a variable amount of work. |

## 17. Packaging / release hygiene

| ID | Pri | Effort | Item |
| --- | --- | --- | --- |
| PKG-1 | P2 | S | App label is `AquaRivals3D` (no spaces) in `AndroidManifest.xml`; the launcher entry should read "Aqua Rivals 3D". |
| PKG-2 | P2 | S | Probes and debug prints are compiled into the release APK (see SYS-5). |
| PKG-3 | P3 | S | No adaptive icon / splash asset pass for Android; the launcher shows the default. |
| PKG-4 | P3 | S | Save data has no backup story (Android auto-backup, or export). Losing the shoal on reinstall is a real risk for a collection game. |

---

## Recommended order

**Phase A — things a player hits immediately (P1, mostly small)**
SYS-1 BACK, SYS-2 lifecycle, SYS-3 multi-touch verification, SET-1/SET-2 hide the two dead rows, SET-3/PER-1 settings persistence, PAU-1/PAU-2 pause text and button placement, RES-1 results buttons, HUD-1/HUD-2 HUD edges and tips, INT-1 skip text, HTP-1/DEM-1 keyboard copy, L2P-1 decision, SET-4/AUD-1 slider verification.

**Phase B — phone type scale and layout pass (P1/P2, medium)**
LVL-1, COL-1, HTP-2, SET-5, RES-2, HUD-3, DEV-1, HOM-2 — one shared phone type scale plus per-screen re-layout, done once across every screen rather than screen by screen.

**Phase C — phone-native interactions (P2)**
COL-2 tap-to-expand card, HOM-3/HOM-4 mode context, CAM-1 pre-level card, DEM-2 stop control, CTL-2 touch layout options, SYS-6 real safe-area insets, AUD-2/AUD-3 audio focus.

**Phase D — polish (P3)**
HOM-6 animated lockup, INT-3 shorter intro, PAU-3 music duck, RES-3 confirm, PER-2 adaptive quality, PKG-1..4.

## Decisions needed before work starts

1. **Local 2-player**: remove the mode row on phone (fast, honest), or build split-screen with two thumb clusters (bigger job)? The lobby currently promises something the build cannot do.
2. **BACK button**: should it mean "escape/back" everywhere and only quit from the lobby, or open a quit confirmation anywhere?
3. **Phone type scale**: bump every screen's type (readable but less content per screen), or keep the desktop density and add scroll/paging instead?
4. **Quality**: is a fixed LOW preset acceptable on this device, or should the player be able to pick MEDIUM/HIGH with a warning?
