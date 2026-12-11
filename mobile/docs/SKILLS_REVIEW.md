# Skills review — what was applied to Aqua Rivals 3D

Two skill packs are installed in this workspace (113 skills total):

- `Unity-Technologies/skills` → `.agents/skills/` for the Unity families.
- `gamedev-skills/awesome-gamedev-agent-skills` → the engine-neutral and
  Godot / Unreal / Roblox / web-engine families in the same folder.

Freebuff also ships account skills (frontend-design, find-skills, mcp-builder,
skill-creator, executing-plans, shadcn-ui).

This game is **Python + Panda3D** (desktop) with an Android port in
`Aqua_Rivals_Mobile/`. That makes most of the pack engine-specific and unusable
here, and a small set genuinely transferable. Everything below is sorted by what
actually happened, not by what sounds useful.

## 1. Applied — code changed in this project

| Skill | What it changed |
| --- | --- |
| `game-ui-ux` | Type scale raised across Level Select, Collection and Results (names 15→19, mission/status 13→15, rarity 12→14, results rows 28→32 pitch) so no phone label sits under the 18 px/1080p floor. Stepper +/− targets grew from 51×36 to 96×66 device px so they clear 48 dp. Rarity is never colour-only: every card prints COMMON / UNCOMMON / RARE as well as tinting it (colour-blind-safe state). The HUD score pulse that skills call for already existed (`ui.HUD.pulse`). |
| `input-systems` | Same touch-target work as above for the settings steppers; the two thumb clusters already provide per-pointer ids, which is the skill's multi-touch requirement. |
| `audio-design` | `audio.play(name, pid, rate)` now takes a playback-rate multiplier, and the phone build varies `catch` / `coin` / `chain` by ±6 % so a chain of catches stops sounding like one sample on repeat. |
| `save-systems` | `platform_save.verify_save_integrity()` keeps `save_data.json.bak` from the last save that parsed, and restores it when the live file is truncated by a kill mid-write (Android does this routinely). Boot logs `save integrity: intact / restored / no-backup`. |
| `performance-optimization` | A one-shot boot watchdog logs `fps avg … worst frame … ms` after five seconds, so performance claims have a number instead of an impression. |
| `game-feel` | Feedback is layered and tiered: catch → sound + toast + score pulse (existing); the pause card now ducks music to 45 % so the pause reads as a state change; STOP DEMO and the quit/campaign overlays confirm visually. Screen shake and hit-stop were deliberately **not** added — this is a calm aquarium game and the skill itself warns against permanent or routine exaggeration. |
| `frontend-design` | Typography restraint and one-scarce-accent discipline: one display face, one body face, gold reserved for the primary action, and the loudest element on each screen is the title only. Guided the Results/Collection type pass and stopped the earlier "everything glows" drift. |
| `project-auditor-fixes` | The P1/P2/P3 audit structure itself (`docs/MOBILE_AUDIT.md`): fix the cause, verify on the device, report what is blocked. |

## 2. Applicable, not applied yet

These fit the engine but the work is not done, so they are listed as open:

- `level-design` — level 10 reuses level 1 pacing; a pass over objective mixes
  (catch / grow / feed ratios) is still pending.
- `ai-behavior-trees-utility-ai` — the rival AI is a fixed priority list; a
  utility score per action would make HARD feel less scripted.
- `camera-systems` — the phone camera is a fixed framing; no follow/deadzone
  work has been done.
- `physics-tuning` — fish steering constants are hand-tuned, not measured.
- `optimize-audio`, `audio-setup-mixers` — one music bus and one SFX bus; a
  proper mixer with per-category levels is not built.
- `localization` — every string is still English in source.
- `procedural-gen` — fish geometry is procedurally built already, but no
  authored variety rules (the skill's noise/variation approach) were applied.
- `itch-publish`, `steam-publish` — distribution, not requested.

## 3. Not applicable to this project

Engine-specific packs — the API surface does not exist in Panda3D:

- **Unity (14):** `unity-*`, `urp-postprocessing`,
  `validate-urp-render-graph-renderer-feature`, `migrate-birp-to-urp`,
  `shader-graph-create-custom-node`, `optimize-text-mesh-pro`,
  `levelplay-unity-integration`, `new-unity-project`,
  `unity-tilemap-2d`, `asset-transformer-toolkit`,
  `generate-editor-search-query`.
- **Godot (16):** `godot-2d-movement`, `godot-3d-essentials`,
  `godot-animation`, `godot-audio`, `godot-csharp`, `godot-export`,
  `godot-gdscript`, `godot-gdscript-headless-testing`, `godot-multiplayer`,
  `godot-nodes-scenes`, `godot-physics`, `godot-resources`, `godot-shaders`,
  `godot-signals-groups`, `godot-tilemap`, `godot-ui-control`.
- **Unreal (7):** `unreal-behavior-trees`, `unreal-blueprints`,
  `unreal-cpp-gameplay`, `unreal-enhanced-input`, `unreal-niagara`,
  `unreal-packaging`, plus the Unreal rows in the level/gameplay packs.
- **Roblox (9):** `roblox-characters`, `roblox-datastores`, `roblox-luau`,
  `roblox-networking`, `roblox-physics`, `roblox-simulator-economy`,
  `roblox-studio-workflow`, `roblox-ui`, `roblox-datastores` sessions.
- **Other engines (12):** `bevy-ecs`, `defold-core`, `ebitengine-game`,
  `love2d-core`, `phaser-core`, `phaser-arcade-physics`, `pixijs-rendering`,
  `threejs-gltf-loading`, `threejs-materials-lighting`, `threejs-scene-setup`,
  `pygame-core`, `build-gtk`.

Genre and content templates — this is a 2.5D aquarium collector, so the
genre packs have no structure to contribute: `card-game`, `tower-defense`,
`puzzle`, `roguelike`, `rpg`, `platformer`, `fps-shooter`, `survival-crafting`,
`visual-novel`, `craft-game-floors`, `dialogue-systems` (no dialogue),
`2d-pixel-perfect`, `sprite-editor`, `sprite-segment-3x3grid`,
`manage-sprite-atlas`, `create-tile-palette-or-rule-tiles`, `create-game-assets`,
`create-2d-physics`, `physics-3d-collision`, `game-jam`, `prototype-fast`
(the project is far past prototype), `build-live-game`, `router`.

Services that the game does not use: `implement-in-app-purchases`,
`setup-multiplayer-services`, `setup-vivox-voice-chat`, `initialize-ai-navigation`.

Freebuff account skills: `shadcn-ui` (React components — this is DirectGUI),
`mcp-builder` (no MCP server wanted), `skill-creator` (nothing to author),
`find-skills` (used once, to install the two packs), `executing-plans`
(no plan document to execute).

## Honest summary

Of 119 skills, **8 produced code changes here**, 8 more are applicable but
unstarted, and the remaining 103 are engine-, genre- or service-specific and
cannot be applied to a Panda3D Python game without pretending. Nothing in this
document is a claim that a skill was followed end to end; each row names the
concrete change so it can be checked in the diff.
