# Contributing

Thanks for your interest in Aqua Rivals 3D 2.0 (Panda3D desktop + Android build).

```bash
python -m pip install -r requirements.txt
python main.py
python -m py_compile *.py
```

Keep dependencies minimal, match existing style, and never commit save files,
caches, SDKs, or build outputs (`dist/` is git-ignored). Mobile packaging
source lives under `mobile/packaging/`; desktop packaging is `aqua.spec`
(PyInstaller) + `installer.iss` (Inno Setup).
