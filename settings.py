"""Aqua Rivals 3D - all tunable game data in one place.

Every number a designer would want to tweak lives here: window and tank
dimensions, fish species, rarity rewards, the ten campaign levels, controls
and the UI colour palette.
"""

import os
import sys

# ------------------------------------------------------------------ paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _bundle_assets():
    """Contents/Resources/assets when this is a packaged build.

    Inside a .app the modules live in the bundle and __file__ no longer sits
    next to the artwork, so a frozen build has to look where the packager put
    the assets instead of beside the source.
    """
    if not getattr(sys, "frozen", False):
        return None
    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    for candidate in (os.path.join(os.path.dirname(exe_dir), "Resources", "assets"),
                      os.path.join(exe_dir, "assets"),
                      os.path.join(BASE_DIR, "assets")):
        if os.path.isdir(candidate):
            return candidate
    return None


ASSETS = _bundle_assets() or os.path.join(BASE_DIR, "assets")
TEX_DIR = os.path.join(ASSETS, "textures")
SOUND_DIR = os.path.join(ASSETS, "sounds")
FONT_DIR = os.path.join(ASSETS, "fonts")


def _writable(path):
    """True when this process may create files in *path*.

    os.access() lies on Windows when an ACL denies the write, so the only
    reliable cross-platform test is to create something and delete it again.
    """
    # Per-process name: two instances starting together must not delete each
    # other's probe (an unlink that finds nothing would look like "read-only"
    # and send a perfectly good install to the per-user folder).
    probe = os.path.join(path, ".aqua_write_test_%d" % os.getpid())
    try:
        with open(probe, "w", encoding="utf-8") as handle:
            handle.write("ok")
        os.remove(probe)
        return True
    except Exception:
        return False


def _user_data_dir():
    """The per-user folder a packaged, unwritable install falls back to."""
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~"), "Library",
                            "Application Support", "AquaRivals3D")
    if os.name == "nt":
        root = (os.environ.get("LOCALAPPDATA")
                or os.path.join(os.path.expanduser("~"), "AppData", "Local"))
        return os.path.join(root, "AquaRivals3D")
    root = (os.environ.get("XDG_DATA_HOME")
            or os.path.join(os.path.expanduser("~"), ".local", "share"))
    return os.path.join(root, "AquaRivals3D")


# Run from source and the save and the generated-texture cache stay beside the
# game, exactly as before.  A packaged build can live in a signed .app bundle
# or a Program Files install where nothing may be written: there the save and
# the cache move to the per-user folder instead of failing to save and drawing
# untextured blocks over the menus.
DATA_DIR = BASE_DIR if _writable(BASE_DIR) else _user_data_dir()
SAVE_FILE = os.path.join(DATA_DIR, "save_data.json")
CACHE_DIR = (os.path.join(ASSETS, "generated") if DATA_DIR == BASE_DIR
             else os.path.join(DATA_DIR, "generated"))

FONT_TITLE = os.path.join(FONT_DIR, "LuckiestGuy-Regular.ttf")
FONT_BODY = os.path.join(FONT_DIR, "ComicNeue-Bold.ttf")
FONT_BODY_REGULAR = os.path.join(FONT_DIR, "ComicNeue-Regular.ttf")

# ------------------------------------------------------------------ window
WIN_W, WIN_H = 1280, 720
TITLE = "Aqua Rivals 3D"
FPS_LIMIT = 60

# ------------------------------------------------------------------ colours
UI = {
    "bg": (0.012, 0.055, 0.10, 1.0),
    "panel": (0.025, 0.12, 0.19, 0.90),
    "panel_soft": (0.04, 0.17, 0.26, 0.72),
    "stroke": (0.30, 0.78, 0.95, 0.55),
    "text": (0.90, 0.97, 1.0, 1.0),
    "muted": (0.60, 0.75, 0.84, 1.0),
    "accent": (0.35, 0.90, 1.0, 1.0),
    "gold": (1.0, 0.82, 0.30, 1.0),
    "good": (0.45, 1.0, 0.66, 1.0),
    "bad": (1.0, 0.45, 0.42, 1.0),
    "p1": (0.32, 0.72, 1.0, 1.0),
    "p1_soft": (0.32, 0.72, 1.0, 0.25),
    "p2": (1.0, 0.45, 0.45, 1.0),
    "p2_soft": (1.0, 0.45, 0.45, 0.25),
    "shadow": (0.0, 0.0, 0.0, 0.55),
    "white": (1.0, 1.0, 1.0, 1.0),
    "black": (0.0, 0.0, 0.0, 1.0),
}

PLAYER_COLORS = {
    1: {"main": (0.22, 0.60, 1.0), "dark": (0.10, 0.33, 0.62), "light": (0.62, 0.86, 1.0),
        "name": "PLAYER 1", "short": "P1", "side": "LEFT AQUARIUM"},
    2: {"main": (1.0, 0.38, 0.38), "dark": (0.62, 0.16, 0.20), "light": (1.0, 0.70, 0.66),
        "name": "PLAYER 2", "short": "P2", "side": "RIGHT AQUARIUM"},
}

# ------------------------------------------------------------------ world layout
# One big tank per player: a wide, open swimming volume with very little
# furniture inside it, so the whole aquarium reads at a glance.
TANK = {
    "width": 24.0,     # x
    "height": 15.0,    # z (Panda3D up axis)
    "depth": 9.0,      # y
    "center_x": {1: -16.0, 2: 16.0},
    "floor_z": -7.5,
    "top_z": 7.5,
    "back_y": 4.5,
    "front_y": -4.5,
}

# Playable area inside a tank (relative to tank centre).
PLAY_BOUNDS = {"x": 10.6, "z_min": -6.2, "z_max": 6.3, "y": 0.0}
FISH_BOUNDS = {"x": 11.0, "z_min": -6.6, "z_max": 6.6, "y_min": -2.2, "y_max": 2.4}

CAMERA = {
    "distance": 34.0,
    "height": 1.2,
    "fov": 44.0,
    "follow_x": 0.18,
    "follow_z": 0.30,
    "look_z": -0.4,
}

# Where scenery pieces sit on the tank bed (menu showcase).
DECOR_SPOTS = [(-7.6, 2.0, -7.45), (7.6, 2.0, -7.45), (-3.0, 3.2, -7.45), (3.0, 3.2, -7.45), (-5.0, 0.5, -7.2), (5.0, 0.5, -7.2)]

# ------------------------------------------------------------------ balance
START_COINS = 100
BASE_CAPACITY = 16

FEED_GROWTH = 0.34          # 3 feeds mature a fish
FEED_COOLDOWN = 0.5         # seconds per fish
FEED_HAPPINESS = 4.0
GROW_SCORE = 15
FEED_SCORE = 2

CATCH_RADIUS = 2.5
INTERACT_RADIUS = 3.0
PLAYER_SPEED = 9.0
PLAYER_ACCEL = 26.0

# ---------------------------------------------------------------- AI opponent
# Difficulty presets for single player, chosen on the GAME MODE row in
# Settings.  "speed" scales how fast the AI swims, "reaction" multiplies how
# long it keeps a target or patrol point (lower = faster reactions), and
# "cooldown" is the pause in seconds between its catch/feed attempts.
AI_DIFFICULTIES = ["easy", "normal", "hard"]
AI_DIFFICULTY_LABELS = {"easy": "EASY", "normal": "NORMAL", "hard": "HARD"}
AI_TUNING = {
    "easy":   {"speed": 0.70, "reaction": 1.8,  "cooldown": 0.90},
    "normal": {"speed": 1.00, "reaction": 1.0,  "cooldown": 0.45},
    "hard":   {"speed": 1.30, "reaction": 0.55, "cooldown": 0.28},
}

HAPPINESS_BASE = 50.0
HAPPINESS_PER_FISH = 2.0
HAPPINESS_DECAY = 1.6       # drift back to base per second

OBJECTIVE_COINS = 25        # bonus coins for completing an objective
OBJECTIVE_SCORE = 75
WIN_SCORE = 500

WILD = {"max": 12, "spawn_every": 1.55, "despawn_seconds": 0.0}

# ------------------------------------------------------------------ rarity
RARITIES = ["common", "uncommon", "rare", "legendary"]
RARITY_INFO = {
    "common":    {"label": "COMMON",    "color": (0.78, 0.88, 0.94),
                  "bounty": 15, "score": 10},
    "uncommon":  {"label": "UNCOMMON",  "color": (0.42, 0.95, 0.60),
                  "bounty": 25, "score": 25},
    "rare":      {"label": "RARE",      "color": (0.55, 0.68, 1.0),
                  "bounty": 45, "score": 50},
    "legendary": {"label": "LEGENDARY", "color": (1.0, 0.82, 0.30),
                  "bounty": 90, "score": 100},
}

# ------------------------------------------------------------------ fish species
# Shape numbers are in world units.  "pattern" drives the vertex-colour bands
# painted onto the procedural mesh (none, stripe, bands, spots, patches).
FISH_SPECIES = [
    {"id": "guppy", "name": "Neon Guppy", "rarity": "common", "value": 20, "speed": 2.7,
     "length": 1.25, "height": 0.50, "width": 0.32, "tail": 0.55, "dorsal": 0.30,
     "fin_scale": 1.0, "pattern": "spots",
     "body": (0.10, 0.72, 0.98), "belly": (0.98, 0.45, 0.80), "fin": (1.00, 0.56, 0.18),
     "pattern_color": (0.55, 1.00, 0.85)},
    {"id": "tetra", "name": "Blue Tetra", "rarity": "common", "value": 22, "speed": 3.4,
     "length": 1.15, "height": 0.45, "width": 0.28, "tail": 0.60, "dorsal": 0.22,
     "fin_scale": 0.9, "pattern": "stripe",
     "body": (0.20, 0.55, 0.95), "belly": (0.78, 0.93, 1.00), "fin": (0.35, 0.75, 1.00),
     "pattern_color": (0.55, 1.0, 1.0)},
    {"id": "minnow", "name": "Sapphire Minnow", "rarity": "common", "value": 18, "speed": 2.2,
     "length": 1.30, "height": 0.58, "width": 0.40, "tail": 0.50, "dorsal": 0.28,
     "fin_scale": 1.0, "pattern": "stripe",
     "body": (0.24, 0.35, 0.95), "belly": (0.74, 0.90, 1.00), "fin": (0.70, 0.42, 1.00),
     "pattern_color": (0.35, 0.98, 1.00)},
    {"id": "angel", "name": "Coral Angel", "rarity": "uncommon", "value": 40, "speed": 3.3,
     "length": 1.35, "height": 0.98, "width": 0.30, "tail": 0.62, "dorsal": 0.55,
     "fin_scale": 1.15, "pattern": "bands",
     "body": (1.00, 0.56, 0.46), "belly": (1.00, 0.80, 0.72), "fin": (1.00, 0.35, 0.35),
     "pattern_color": (1.0, 0.96, 0.86)},
    {"id": "danio", "name": "Emerald Danio", "rarity": "uncommon", "value": 45, "speed": 4.0,
     "length": 1.20, "height": 0.50, "width": 0.30, "tail": 0.58, "dorsal": 0.25,
     "fin_scale": 0.95, "pattern": "stripe",
     "body": (0.22, 0.80, 0.55), "belly": (0.70, 1.00, 0.82), "fin": (0.15, 0.65, 0.45),
     "pattern_color": (0.92, 1.0, 0.62)},
    {"id": "puffer", "name": "Lagoon Puffer", "rarity": "uncommon", "value": 42, "speed": 2.4,
     "length": 1.05, "height": 0.92, "width": 0.82, "tail": 0.42, "dorsal": 0.18,
     "fin_scale": 0.8, "pattern": "spots", "spikes": True,
     "body": (0.16, 0.82, 0.70), "belly": (0.88, 0.82, 1.00), "fin": (1.00, 0.48, 0.56),
     "pattern_color": (0.08, 0.38, 0.42)},
    {"id": "discus", "name": "Violet Discus", "rarity": "rare", "value": 80, "speed": 3.0,
     "length": 1.60, "height": 1.38, "width": 0.32, "tail": 0.55, "dorsal": 0.45,
     "fin_scale": 1.10, "pattern": "bands",
     "body": (0.58, 0.28, 0.88), "belly": (0.84, 0.64, 1.00), "fin": (0.82, 0.32, 0.94),
     "pattern_color": (0.98, 0.58, 1.0)},
    {"id": "lionfish", "name": "Ruby Lionfish", "rarity": "rare", "value": 85, "speed": 3.1,
     "length": 1.50, "height": 0.82, "width": 0.46, "tail": 0.70, "dorsal": 0.85,
     "fin_scale": 1.45, "pattern": "stripe", "big_fins": True,
     "body": (0.96, 0.22, 0.26), "belly": (1.00, 0.58, 0.52), "fin": (1.00, 0.38, 0.20),
     "pattern_color": (0.52, 0.06, 0.10)},
    {"id": "koi", "name": "Frost Koi", "rarity": "rare", "value": 90, "speed": 3.2,
     "length": 1.95, "height": 0.72, "width": 0.46, "tail": 0.80, "dorsal": 0.35,
     "fin_scale": 1.2, "pattern": "patches",
     "body": (0.95, 0.97, 1.00), "belly": (1.00, 1.00, 1.00), "fin": (0.84, 0.95, 1.00),
     "pattern_color": (1.00, 0.46, 0.14)},
    {"id": "arowana", "name": "Prism Arowana", "rarity": "legendary", "value": 150, "speed": 3.9,
     "length": 2.55, "height": 0.62, "width": 0.36, "tail": 0.85, "dorsal": 0.30,
     "fin_scale": 1.1, "pattern": "stripe", "glow": (0.42, 0.86, 1.00), "glow_scale": 2.2,
     "body": (0.14, 0.62, 0.98), "belly": (0.86, 0.64, 1.00), "fin": (1.00, 0.38, 0.72),
     "pattern_color": (0.70, 1.00, 0.78)},
    {"id": "ray", "name": "Prism Ray", "rarity": "legendary", "value": 160, "speed": 3.2,
     "length": 1.80, "height": 0.34, "width": 1.60, "tail": 1.30, "dorsal": 0.0,
     "fin_scale": 0.9, "pattern": "bands", "glow": (0.55, 0.95, 1.0), "glow_scale": 2.0,
     "body": (0.38, 0.90, 1.00), "belly": (0.78, 0.96, 1.00), "fin": (0.90, 0.52, 1.00),
     "pattern_color": (0.98, 0.66, 1.0)},
    {"id": "dragon", "name": "Abyss Dragonfish", "rarity": "legendary", "value": 170, "speed": 4.1,
     "length": 2.20, "height": 0.72, "width": 0.44, "tail": 0.95, "dorsal": 0.65,
     "fin_scale": 1.3, "pattern": "spots", "glow": (0.70, 0.42, 1.0), "glow_scale": 2.0,
     "body": (0.16, 0.22, 0.58), "belly": (0.36, 0.48, 0.92), "fin": (0.52, 0.22, 0.82),
     "pattern_color": (0.82, 0.92, 1.0)},
]

SPECIES_BY_ID = {s["id"]: s for s in FISH_SPECIES}
SPECIES_BY_RARITY = {r: [s for s in FISH_SPECIES if s["rarity"] == r] for r in RARITIES}

# ------------------------------------------------------------------ levels
LEVELS = [
    {"id": 1, "name": "First Fish", "timer": 90, "tutorial": True,
     "tagline": "Learn to swim, catch and grow your shoal.",
     "targets": {"collect": 5, "earn": 100},
     "weights": {"common": 70, "uncommon": 30},
     "speed": 1.0, "spawn": 1.75,
     "stars": [150, 400]},
    {"id": 2, "name": "Fish Collector", "timer": 90,
     "tagline": "Build a collection and grow it fast.",
     "targets": {"collect": 7, "earn": 150},
     "weights": {"common": 60, "uncommon": 40},
     "speed": 1.0, "spawn": 1.7,
     "stars": [200, 500]},
    {"id": 3, "name": "Rare Discovery", "timer": 100,
     "tagline": "A rare fish is hiding in the reef.",
     "targets": {"rare": 1, "earn": 200},
     "weights": {"common": 52, "uncommon": 33, "rare": 15},
     "speed": 1.05, "spawn": 1.65,
     "stars": [250, 600]},
    {"id": 4, "name": "Growth Race", "timer": 100,
     "tagline": "Feed your fish until they mature and bank the coins.",
     "targets": {"grow": 5, "feed": 12, "earn": 250},
     "weights": {"common": 55, "uncommon": 33, "rare": 12},
     "speed": 1.05, "spawn": 1.6,
     "stars": [300, 700]},
    {"id": 5, "name": "Feeding Frenzy", "timer": 110,
     "tagline": "Keep the tank happy - a happy tank scores.",
     "targets": {"feed": 10, "grow": 5, "earn": 300, "happiness": 60},
     "weights": {"common": 52, "uncommon": 33, "rare": 15},
     "speed": 1.1, "spawn": 1.55,
     "stars": [350, 800]},
    {"id": 6, "name": "Aquarium Expansion", "timer": 120,
     "tagline": "Grow a thriving shoal in your open reef.",
     "targets": {"own": 8, "grow": 6, "earn": 350},
     "weights": {"common": 50, "uncommon": 33, "rare": 17},
     "speed": 1.1, "spawn": 1.5,
     "stars": [400, 900]},
    {"id": 7, "name": "Rare Fish Hunt", "timer": 120,
     "tagline": "Two rare fish. No excuses.",
     "targets": {"rare": 2, "grow": 5, "earn": 450},
     "weights": {"common": 45, "uncommon": 33, "rare": 22},
     "speed": 1.15, "spawn": 1.45,
     "stars": [450, 1000]},
    {"id": 8, "name": "Speed Challenge", "timer": 80,
     "tagline": "Fast currents, little time. Go!",
     "targets": {"collect": 10, "earn": 500},
     "weights": {"common": 45, "uncommon": 35, "rare": 20},
     "speed": 1.25, "spawn": 1.15,
     "stars": [500, 1100]},
    {"id": 9, "name": "Aquarium Master", "timer": 150,
     "tagline": "Only masters keep rare fish alive.",
     "targets": {"own": 12, "own_rare": 2, "grow": 8, "earn": 650},
     "weights": {"common": 40, "uncommon": 34, "rare": 26},
     "speed": 1.2, "spawn": 1.4,
     "stars": [600, 1400]},
    {"id": 10, "name": "Aqua Championship", "timer": 300,
     "tagline": "Legendary fish. Ten thousand bubbles. One champion.",
     "targets": {"own": 12, "rare": 3, "legendary": 1, "grow": 10, "earn": 1000},
     "weights": {"common": 30, "uncommon": 32, "rare": 26, "legendary": 12},
     "speed": 1.3, "spawn": 1.3,
     "stars": [800, 2000]},
]

LEVEL_BY_ID = {lv["id"]: lv for lv in LEVELS}

# ------------------------------------------------------------------ scenery
# Fixed decorations used by the menu showcase.  Nothing here is for sale -
# the tanks come fully decorated, so the player only swims, catches and feeds.
DECORATIONS = [
    {"id": "coral", "name": "Coral Fan",
     "color": (1.00, 0.42, 0.62), "kind": "fan"},
    {"id": "kelp", "name": "Glow Kelp",
     "color": (0.35, 1.00, 0.62), "kind": "kelp"},
    {"id": "shell", "name": "Shell Cluster",
     "color": (1.00, 0.80, 0.55), "kind": "shell"},
    {"id": "chest", "name": "Treasure Chest",
     "color": (0.95, 0.70, 0.30), "kind": "chest"},
    {"id": "bubbles", "name": "Air Bubbles",
     "color": (0.85, 0.95, 1.0), "kind": "bubbles"},
    {"id": "castle", "name": "Stone Castle",
     "color": (0.65, 0.65, 0.65), "kind": "castle"},
]

# ------------------------------------------------------------------ controls
ACTIONS = ["up", "down", "left", "right", "action", "interact"]
ACTION_LABELS = {
    "up": "Swim up", "down": "Swim down", "left": "Swim left", "right": "Swim right",
    "action": "Catch / Feed", "interact": "Inspect tank",
}

DEFAULT_BINDINGS = {
    1: {"up": "w", "down": "s", "left": "a", "right": "d", "action": "f", "interact": "g"},
    2: {"up": "arrow_up", "down": "arrow_down", "left": "arrow_left", "right": "arrow_right",
        "action": "l", "interact": "k"},
}

KEY_LABELS = {
    "arrow_up": "UP", "arrow_down": "DOWN", "arrow_left": "LEFT", "arrow_right": "RIGHT",
    "space": "SPACE", "enter": "ENTER", "escape": "ESC", "tab": "TAB",
    "shift": "SHIFT", "control": "CTRL", "backspace": "BKSP",
}

# ------------------------------------------------------------------ quality
# "samples" is the MSAA level requested when the window is created.  It is 0 on
# every level because 2x MSAA measured 27 ms -> 58 ms per frame on an Intel UHD
# 620 at 1280x720, which is the difference between a steady 60 fps and 17 fps.
# Raise it here on a stronger GPU; the game picks it up on the next launch.
QUALITY = {
    "low":    {"bubbles": 12, "fish_detail": 0, "caustics": False, "no_caustic_anim": True,
               "samples": 0, "plants": 0.3, "specks": 0, "env_detail": 0,
               "label": "LOW", "graphics_quality": "low"},
    "medium": {"bubbles": 30, "fish_detail": 1, "caustics": True, "no_caustic_anim": False,
               "samples": 0, "plants": 0.8, "specks": 110, "env_detail": 1,
               "label": "MEDIUM", "graphics_quality": "medium"},
    "high":   {"bubbles": 48, "fish_detail": 2, "caustics": True, "no_caustic_anim": False,
               "samples": 0, "plants": 1.0, "specks": 150, "env_detail": 1,
               "label": "HIGH", "graphics_quality": "high"},
    "ultra":  {"bubbles": 120, "fish_detail": 3, "caustics": True, "no_caustic_anim": False,
               "samples": 0, "plants": 1.0, "specks": 220, "env_detail": 1,
               "label": "ULTRA", "graphics_quality": "ultra"},
}

DEFAULT_SETTINGS = {
    "music_volume": 0.55,
    "sfx_volume": 0.80,
    "quality": "high",
    "fullscreen": False,
    "graphics_quality": "medium",
    "vsync": True,
    # GAME MODE: False = local 2-player (two tanks), True = single player vs AI
    "single_player": False,
    # Single-player AI strength; see AI_DIFFICULTIES / AI_TUNING above.
    "ai_difficulty": "normal",
    "bindings": {1: dict(DEFAULT_BINDINGS[1]), 2: dict(DEFAULT_BINDINGS[2])},
    # remembered windowed geometry; position is None until the first run is
    # closed, which makes that first window open centred
    "window_width": WIN_W,
    "window_height": WIN_H,
    "window_x": None,
    "window_y": None,
}


# ------------------------------------------------------------------ graphics quality
GRAPHICS_QUALITY_LEVELS = ["low", "medium", "high", "ultra"]

def default_graphics_quality() -> str:
    return "medium"

def graphics_quality_name(value: str) -> str:
    return value if value in GRAPHICS_QUALITY_LEVELS else "medium"

GRAPHICS_LABELS = {
    "low": "LOW",
    "medium": "MEDIUM",
    "high": "HIGH",
    "ultra": "ULTRA",
}

# Developer credit block shown under the DATA section of Settings.
DEV_NAME = "KAIS TABREJ HAVERY"
DEV_ROLE = "DESIGN, CODE & ART"
DEV_TEAM = "SOLO PROJECT"
DEV_COURSE = "S.Y.B.Sc. COMPUTER SCIENCE"
DEV_SEMESTER = "SEM III - A.Y. 2026-2027"
DEV_ROLL = "123"
DEV_COLLEGE = "SMT. CHANDIBAI HIMATHMAL MANSUKHANI COLLEGE, ULHASNAGAR"

# Accessibility: a UI-level toggle that drops the intro blow-up and the
# wordmark bounce.  None = not decided, False = default, True = reduced.
REDUCED_MOTION = None

VERSION = 1

