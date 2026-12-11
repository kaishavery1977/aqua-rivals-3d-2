"""JSON save file handling.

The save file is created automatically, every loaded field is validated and
clamped, and a corrupted file is moved aside (save_data.corrupt.json) instead
of crashing the game.
"""

import json
import os
import shutil

import settings


def default_save():
    return {
        "version": settings.VERSION,
        "unlocked_levels": [1],
        "completed_levels": [],
        "stars": {},
        "best_scores": {},
        "level_wins": {},
        "discoveries": [],
        "settings": {
            "music_volume": settings.DEFAULT_SETTINGS["music_volume"],
            "sfx_volume": settings.DEFAULT_SETTINGS["sfx_volume"],
            "quality": settings.DEFAULT_SETTINGS["quality"],
            "fullscreen": settings.DEFAULT_SETTINGS["fullscreen"],
            "graphics_quality": settings.DEFAULT_SETTINGS["graphics_quality"],
            "vsync": settings.DEFAULT_SETTINGS["vsync"],
            "single_player": settings.DEFAULT_SETTINGS["single_player"],
            "ai_difficulty": settings.DEFAULT_SETTINGS["ai_difficulty"],
            "intro_seen": False,
            "bindings": {str(pid): dict(settings.DEFAULT_BINDINGS[pid]) for pid in (1, 2)},
            "window_width": settings.DEFAULT_SETTINGS["window_width"],
            "window_height": settings.DEFAULT_SETTINGS["window_height"],
            "window_x": None,
            "window_y": None,
        },
        "totals": {"levels_played": 0},
    }


# ------------------------------------------------------------------ validation
def _clamp_volume(value, fallback):
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return fallback


def _clamp_int(value, fallback, low, high):
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return fallback


def _optional_int(value):
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _valid_level_list(value):
    out = []
    if isinstance(value, list):
        for item in value:
            try:
                lid = int(item)
            except (TypeError, ValueError):
                continue
            if 1 <= lid <= len(settings.LEVELS):
                out.append(lid)
    return sorted(set(out))


def _validate_bindings(raw):
    bindings = {}
    for pid in (1, 2):
        defaults = dict(settings.DEFAULT_BINDINGS[pid])
        saved = (raw or {}).get(str(pid), {}) if isinstance(raw, dict) else {}
        if not isinstance(saved, dict):
            saved = {}
        merged = {}
        used = set()
        for action in settings.ACTIONS:
            key = saved.get(action, defaults[action])
            if not isinstance(key, str) or not key or len(key) > 24:
                key = defaults[action]
            if key in used:          # never allow two actions on one key
                key = defaults[action]
            if key in used:
                key = defaults[action] + "_"
            used.add(key)
            merged[action] = key
        bindings[str(pid)] = merged
    return bindings


def validate(data):
    """Take raw loaded JSON and return a safe, complete save dict."""
    base = default_save()
    if not isinstance(data, dict):
        return base

    base["unlocked_levels"] = _valid_level_list(data.get("unlocked_levels", [1])) or [1]
    if 1 not in base["unlocked_levels"]:
        base["unlocked_levels"].insert(0, 1)
    base["completed_levels"] = _valid_level_list(data.get("completed_levels", []))

    stars = {}
    raw_stars = data.get("stars", {})
    if isinstance(raw_stars, dict):
        for key, value in raw_stars.items():
            try:
                lid = int(key)
                val = max(0, min(3, int(value)))
            except (TypeError, ValueError):
                continue
            if 1 <= lid <= len(settings.LEVELS) and val:
                stars[str(lid)] = val
    base["stars"] = stars

    scores = {}
    raw_scores = data.get("best_scores", {})
    if isinstance(raw_scores, dict):
        for key, value in raw_scores.items():
            try:
                lid = int(key)
            except (TypeError, ValueError):
                continue
            if not (1 <= lid <= len(settings.LEVELS)) or not isinstance(value, dict):
                continue
            scores[str(lid)] = {
                "p1": max(0, int(value.get("p1", 0) or 0)),
                "p2": max(0, int(value.get("p2", 0) or 0)),
            }
    base["best_scores"] = scores

    wins = {}
    raw_wins = data.get("level_wins", {})
    if isinstance(raw_wins, dict):
        for key, value in raw_wins.items():
            try:
                lid = int(key)
            except (TypeError, ValueError):
                continue
            if not (1 <= lid <= len(settings.LEVELS)) or not isinstance(value, dict):
                continue
            wins[str(lid)] = {
                "p1": max(0, int(value.get("p1", 0) or 0)),
                "p2": max(0, int(value.get("p2", 0) or 0)),
            }
    base["level_wins"] = wins

    discoveries = data.get("discoveries", [])
    if isinstance(discoveries, list):
        base["discoveries"] = sorted({d for d in discoveries
                                      if isinstance(d, str) and d in settings.SPECIES_BY_ID})

    raw_settings = data.get("settings", {})
    if not isinstance(raw_settings, dict):
        raw_settings = {}
    quality = raw_settings.get("quality", "high")
    if quality not in settings.QUALITY:
        quality = "high"
    gquality = raw_settings.get("graphics_quality",
                                settings.default_graphics_quality())
    if gquality not in settings.GRAPHICS_QUALITY_LEVELS:
        gquality = settings.default_graphics_quality()
    base["settings"] = {
        "music_volume": _clamp_volume(raw_settings.get("music_volume"),
                                      settings.DEFAULT_SETTINGS["music_volume"]),
        "sfx_volume": _clamp_volume(raw_settings.get("sfx_volume"),
                                    settings.DEFAULT_SETTINGS["sfx_volume"]),
        "quality": quality,
        "graphics_quality": gquality,
        "fullscreen": bool(raw_settings.get("fullscreen", False)),
        "vsync": bool(raw_settings.get("vsync", True)),
        # The GAME MODE flag must survive a reload, otherwise every launch
        # silently falls back to local 2-player after choosing VS AI.
        "single_player": bool(raw_settings.get(
            "single_player", settings.DEFAULT_SETTINGS["single_player"])),
        # AI difficulty must be one of the presets; anything else resets.
        "ai_difficulty": (raw_settings.get("ai_difficulty")
                          if raw_settings.get("ai_difficulty") in settings.AI_DIFFICULTIES
                          else settings.DEFAULT_SETTINGS["ai_difficulty"]),
        # Once the startup intro has played in full, later launches use the
        # short version.  Old saves simply do not have the key yet.
        "intro_seen": bool(raw_settings.get("intro_seen", False)),
        "bindings": _validate_bindings(raw_settings.get("bindings")),
        "window_width": _clamp_int(raw_settings.get("window_width"),
                                   settings.DEFAULT_SETTINGS["window_width"], 640, 7680),
        "window_height": _clamp_int(raw_settings.get("window_height"),
                                    settings.DEFAULT_SETTINGS["window_height"], 360, 4320),
        "window_x": _optional_int(raw_settings.get("window_x")),
        "window_y": _optional_int(raw_settings.get("window_y")),
    }

    totals = data.get("totals", {})
    if isinstance(totals, dict):
        try:
            base["totals"]["levels_played"] = max(0, int(totals.get("levels_played", 0)))
        except (TypeError, ValueError):
            pass
    return base


# ------------------------------------------------------------------ io
def load(path=None):
    """Load the save file, creating or repairing it when needed."""
    path = path or settings.SAVE_FILE
    if not os.path.exists(path):
        data = default_save()
        save(data, path)
        return data
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
        data = validate(raw)
        # upgrade an older save in place so new fields exist next launch
        save(data, path)
        return data
    except Exception:
        try:
            shutil.copyfile(path, path.replace(".json", ".corrupt.json"))
        except Exception:
            pass
        data = default_save()
        save(data, path)
        return data


def save(data, path=None):
    path = path or settings.SAVE_FILE
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
        os.replace(tmp, path)
        return True
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return False


def reset(path=None):
    data = default_save()
    save(data, path)
    return data
