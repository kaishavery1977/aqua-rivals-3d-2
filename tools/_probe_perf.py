"""Performance gate for the visual upgrade.

Boots the real game in a real window with vsync off, samples every screen and a
full gameplay soak at each effects preset, and reports frame time together with
scene complexity.  Screenshots go to screenshots/<AQUA_SHOT_DIR>/ (default
"baseline").

The important measurement is the gameplay soak: wild fish spawn up to the cap
during normal play, so a 2-second sample hides half the cost.  Each preset runs
a fresh level for AQUA_SOAK seconds (default 16) before it is judged.

Run:
    python tools/_probe_perf.py              # report only, always exits 0
    python tools/_probe_perf.py --strict     # exit 1 when over budget

Budget (see UPGRADE_PLAN.md):
    gameplay avg <= 16.6 ms, p95 <= 20 ms, geoms <= 300, CPU update <= 8 ms
"""
import os
import sys
import time
import random

from panda3d.core import Filename, PNMImage, loadPrcFileData

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

loadPrcFileData("", "\n".join([
    "audio-library-name null",
    "notify-level error",
]))

import save_manager  # noqa: E402
import settings  # noqa: E402

SHOT_DIR = os.path.join(ROOT, "screenshots",
                        os.environ.get("AQUA_SHOT_DIR", "baseline"))
TEMP_SAVE = os.path.join(HERE, "_probe_perf_save.json")
SOAK = float(os.environ.get("AQUA_SOAK", "16"))
STRICT = "--strict" in sys.argv
settings.SAVE_FILE = TEMP_SAVE

# Same species, same spawn order, same geometry count on every run so the
# numbers are comparable between phases.
random.seed(20251025)

data = save_manager.default_save()
st = data["settings"]
st["fullscreen"] = False
st["vsync"] = False
st["music_volume"] = 0.0
st["sfx_volume"] = 0.0
st["quality"] = "high"
st["graphics_quality"] = "high"
save_manager.save(data, TEMP_SAVE)

import game as game_mod  # noqa: E402


class Task:
    cont = 1


g = game_mod.Game()
os.makedirs(SHOT_DIR, exist_ok=True)


# ------------------------------------------------------------------ helpers
def hidden_chain(np):
    cur = np
    while not cur.isEmpty():
        if cur.isHidden():
            return True
        cur = cur.getParent()
    return False


def scene_stats(root):
    """Visible GeomNodes.  One geom is roughly one draw call."""
    nodes = geoms = faces = 0
    for np in root.findAllMatches("**/+GeomNode"):
        if hidden_chain(np):
            continue
        node = np.node()
        nodes += 1
        geoms += node.getNumGeoms()
        for i in range(node.getNumGeoms()):
            geom = node.getGeom(i)
            for p in range(geom.getNumPrimitives()):
                faces += geom.getPrimitive(p).getNumFaces()
    return {"nodes": nodes, "geoms": geoms, "faces": faces}


def ui_items():
    """DirectGui is PGItem-based, so UI draw calls are not GeomNodes."""
    return len(g.aspect2d.findAllMatches("**/+PGItem"))


def population():
    total = sum(len(tank.wild) for tank in g.tanks.values())
    total += sum(len(player.owned) for player in g.players.values())
    return total


def freeze_spawns():
    g.spawn_timer = 1e9


SHOT_W = 960
SHOT_H = 540


def shot(name):
    g.finish_transition()
    g.graphicsEngine.renderFrame()
    g.graphicsEngine.renderFrame()
    image = PNMImage()
    g.win.getScreenshot(image)
    # The game runs at 1280x720; the documentation pack is 960x540.  Besides
    # being a sane size for docs, some image viewers trip over the larger
    # Panda-written PNG and show tiled rows.
    small = PNMImage(SHOT_W, SHOT_H, 3)
    small.quickFilterFrom(image)
    path = os.path.join(SHOT_DIR, name)
    small.write(Filename.fromOsSpecific(path))


def set_effects(level):
    g.save["settings"]["graphics_quality"] = level
    g.apply_quality_live()


# ------------------------------------------------------------------ stages
stages = []


def stage(label, setup, seconds, screenshot=None, warmup=0.0):
    stages.append({"label": label, "setup": setup, "seconds": seconds,
                   "shot": screenshot, "warmup": warmup, "warm": 0.0,
                   "samples": [], "elapsed": 0.0,
                   "render": None, "ui": 0, "fish": 0, "first": None})


stage("menu", lambda: (g.show_menu(), freeze_spawns()), 1.5, "01_menu.png",
      warmup=0.35)
stage("level select", lambda: (g.show_level_select(), freeze_spawns()), 1.2,
      "02_level_select.png", warmup=0.35)
stage("collection", lambda: (g.show_collection(), freeze_spawns()), 1.2,
      "03_collection.png", warmup=0.35)
stage("how to play", lambda: (g.show_how_to(), freeze_spawns()), 1.2,
      "04_how_to_play.png", warmup=0.35)
stage("settings", lambda: (g.show_settings(), freeze_spawns()), 1.2,
      "05_settings.png", warmup=0.35)
stage("controls", lambda: (g.show_controls(), freeze_spawns()), 1.2,
      "06_controls.png", warmup=0.35)


def play(level):
    def run():
        g.start_level(3)
        set_effects(level)
    return run


stage("gameplay low", play("low"), SOAK, "07_gameplay.png", warmup=2.5)
stage("gameplay medium", play("medium"), SOAK, warmup=2.5)
stage("gameplay high", play("high"), SOAK, warmup=2.5)
stage("results", lambda: g.end_level("time"), 1.2, "08_results.png",
      warmup=0.35)

state = {"i": 0, "count": 0, "ready": False, "setup_frame": True}


# ------------------------------------------------------------------ CPU cost
CPU = {}


def run_cpu_sample():
    g.fixed_dt = 1.0 / 60.0
    started = time.perf_counter()
    for _ in range(180):
        g.update(Task())
    CPU["ms"] = (time.perf_counter() - started) / 180.0 * 1000.0
    g.fixed_dt = None


# ------------------------------------------------------------------ driver
def driver(task):
    if not state["ready"]:
        state["ready"] = True
        stages[0]["setup"]()
        state["setup_frame"] = True
        return task.cont

    cur = stages[state["i"]]
    state["count"] += 1

    # Skip the frame that ran setup and the one after it.  The frame that
    # first draws a freshly built screen also uploads its textures and font
    # atlases; record that one-time cost instead of letting it pollute the
    # steady-state averages.
    if state["setup_frame"]:
        if state["count"] == 1 and cur["first"] is None:
            cur["first"] = g.clock.getDt() * 1000.0
        if state["count"] >= 2:
            state["setup_frame"] = False
            state["count"] = 0
        return task.cont

    dt = g.clock.getDt()
    if 0.0 < dt < 0.5:
        if cur["warm"] < cur["warmup"]:
            cur["warm"] += dt
        else:
            cur["samples"].append(dt)
            cur["elapsed"] += dt

    if cur["elapsed"] >= cur["seconds"]:
        cur["render"] = scene_stats(g.render)
        cur["ui"] = ui_items()
        cur["fish"] = population()
        if cur["label"] == "gameplay high":
            run_cpu_sample()
        if cur["shot"]:
            shot(cur["shot"])
        state["i"] += 1
        if state["i"] >= len(stages):
            report()
            cleanup()
            os._exit(0 if (not STRICT or report.failed == 0) else 1)
        stages[state["i"]]["setup"]()
        state["count"] = 0
        state["setup_frame"] = True
    return task.cont


# ------------------------------------------------------------------ report
def summarize(samples):
    v = sorted(samples)
    n = len(v)
    return (sum(v) / n * 1000.0,
            v[min(n - 1, int(n * 0.95))] * 1000.0,
            v[-1] * 1000.0,
            1.0 / (sum(v) / n))


def report():
    gsg = g.win.getGsg()
    print("", flush=True)
    print("AQUA RIVALS 3D  -  performance probe", flush=True)
    print("%s | %s | %s" % (gsg.getDriverVendor(), gsg.getDriverRenderer(),
                            gsg.getDriverVersion()), flush=True)
    print("window %dx%d   vsync off   audio off   soak %.0fs"
          % (g.win.getXSize(), g.win.getYSize(), SOAK), flush=True)
    print("", flush=True)
    header = ("%-16s %6s %7s %7s %7s %6s %5s %6s %7s %6s"
              % ("stage", "frames", "avg ms", "p95 ms", "max ms", ">20ms",
                 "fps", "fish", "geoms", "UI"))
    print(header, flush=True)
    print("-" * len(header), flush=True)
    rows = {}
    for item in stages:
        if not item["samples"]:
            continue
        avg, p95, mx, fps = summarize(item["samples"])
        jank = sum(1 for x in item["samples"] if x > 0.020)
        r = item["render"]
        rows[item["label"]] = (avg, p95, mx, fps, jank, r, item)
        print("%-16s %6d %7.2f %7.2f %7.2f %6s %5.0f %6d %7d %6d" % (
            item["label"], len(item["samples"]), avg, p95, mx,
            "%d%%" % int(100.0 * jank / len(item["samples"])), fps,
            item["fish"], r["geoms"], item["ui"]), flush=True)
    print("", flush=True)
    print("CPU update (gameplay high): %.2f ms/frame" % CPU.get("ms", 0.0),
          flush=True)
    first = [(item["label"], item["first"]) for item in stages
             if item["first"] is not None]
    if first:
        print("first draw after setup (one-time upload, excluded): "
              + ", ".join("%s %.0f ms" % (label, ms) for label, ms in first),
              flush=True)
    print("", flush=True)

    checks = []
    gp = rows.get("gameplay high")
    if gp:
        avg, p95, mx, fps, jank, r, item = gp
        checks.append(("gameplay avg <= 16.6 ms", avg <= 16.6, "%.2f ms" % avg))
        checks.append(("gameplay p95 <= 20.0 ms", p95 <= 20.0, "%.2f ms" % p95))
        checks.append(("gameplay geoms <= 300", r["geoms"] <= 300,
                       "%d" % r["geoms"]))
    checks.append(("CPU update <= 8.0 ms", CPU.get("ms", 99.0) <= 8.0,
                   "%.2f ms" % CPU.get("ms", 0.0)))

    failed = 0
    for label, ok, detail in checks:
        if not ok:
            failed += 1
        print("  %-26s %s  %s" % (label, "PASS" if ok else "FAIL", detail),
              flush=True)
    report.failed = failed
    print("", flush=True)
    print("verdict: %s" % ("within budget" if not failed
                           else "%d over budget" % failed), flush=True)
    print("cost model: frame_ms ~= 5.0 + 0.026 * geoms  (draw-call bound)",
          flush=True)


report.failed = 0


def cleanup():
    if os.path.exists(TEMP_SAVE):
        os.remove(TEMP_SAVE)


g.taskMgr.add(driver, "perf_probe")
g.run()
