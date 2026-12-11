# 🌊 Aqua Rivals 3D — 2.0

<p align="center">
  <a href="https://github.com/kaishavery1977">
    <img src="docs/social-preview.png" width="100%" alt="Aqua Rivals 3D 2.0 — Python + Panda3D desktop and Android. Click to view Kais Havery on GitHub.">
  </a>
</p>

<p align="center">
  <a href="https://github.com/kaishavery1977"><b>👤 View all my projects on GitHub (@kaishavery1977)</b></a>
  &nbsp;·&nbsp; <a href="https://github.com/kaishavery1977?tab=repositories">All repositories</a>
</p>

<p align="center"><b>The 2.0 evolution of Aqua Rivals 3D — same Panda3D game core,<br>
now with a packaged Windows installer and an Android build pipeline.</b></p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Panda3D-1.10-8B5CF6?style=for-the-badge" alt="Panda3D">
  <img src="https://img.shields.io/badge/Platform-Windows%20%2B%20Android-blue?style=for-the-badge" alt="Windows + Android">
  <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="MIT License">
</p>

> This curated repository publishes the **2.0 source line**: the expanded
> desktop core (~13k lines), the Android packaging project (`mobile/`),
> PyInstaller + Inno Setup desktop packaging, and the QA/perf tooling.
> The original 1.x game lives in [aqua-rivals-3d](https://github.com/kaishavery1977/aqua-rivals-3d).

## 🖼️ Screenshots

| Main menu | Gameplay |
| :---: | :---: |
| <img src="docs/images/menu.png" width="420" alt="Main menu"> | <img src="docs/images/gameplay.png" width="420" alt="Split-screen gameplay"> |

| Results | Attract/demo mode |
| :---: | :---: |
| <img src="docs/images/results.png" width="420" alt="Results"> | <img src="docs/images/demo.png" width="420" alt="Demo mode"> |

## 🚀 Run (desktop)

```bash
python -m pip install -r requirements.txt
python main.py
```

## 📦 Packaging

| Target | How |
|---|---|
| Windows app | `aqua.spec` (PyInstaller — bundles Panda3D + `assets/`, runs without Python) |
| Windows installer | `installer.iss` (Inno Setup) |
| Android | `mobile/packaging/` — Panda3D Android runtime build (AAB/APK); SDKs/venvs are **not** vendored, see `mobile/README.md` |

Build outputs (`dist/`, installers, APK/AAB) are intentionally **not**
committed — build them from source. Verified artifacts from development
include a Windows setup executable and Android AAB/APK builds.

## ✨ What's new in 2.0

- Expanded core: animated intro (`intro.py`, ~1.2k lines), richer menus/HUD (`menus.py`, `ui.py`), procedural art/audio pipelines (`art3d.py`, `ui_art.py`, `audio.py`)
- Split-screen 3D with merged-geometry fish and a strict frame budget (details in the 1.x repo README)
- Android port line under `mobile/` (controls, performance probes, packaging) sharing the same game logic
- QA tooling in `tools/` — perf/layout/intro gates and screenshot verification

## 🗂️ Layout

| Path | Role |
|---|---|
| `*.py` (root) | Desktop game core (state machine, tanks, fish, UI, saves, settings) |
| `mobile/` | Android port: game glue, controls, packaging, docs |
| `tools/` | Verification/benchmark utilities (text scripts) |
| `assets/fonts|sounds|textures|brand/` | Runtime assets (generated cache excluded — rebuilt on launch) |
| `docs/images/` | Curated screenshots |

## 📄 License

MIT — © 2026 Kais Havery.
