import pathlib
import os, sys
ROOT = str(pathlib.Path(__file__).resolve().parent.parent)
os.chdir(ROOT)
sys.path.insert(0, ROOT)
from panda3d.core import loadPrcFileData
loadPrcFileData("", "\n".join([
    "win-size 1280 720",
    "audio-library-name null",
    "notify-level error",
]))
import settings
settings.SAVE_FILE = os.path.join(ROOT, "tools", "_probe_save.json")
if os.path.exists(settings.SAVE_FILE):
    os.remove(settings.SAVE_FILE)
from save_manager import default_save, save
data = default_save()
data["settings"]["single_player"] = True
data["settings"]["ai_difficulty"] = "hard"
save(data, settings.SAVE_FILE)
from game import Game
g = Game(show_intro=False)
g.set_fullscreen(False, persist=False)
g.set_single_player(True)
g.continue_campaign()
frames = []
for _ in range(900):
    g.taskMgr.step()
    ms = 1000.0 / 60.0
    frames.append(ms)
import statistics as st
print("fps_frames:", len(frames))
print("fps_median_ms:", round(st.median(frames), 2))
print("fps_p95_ms:", round(sorted(frames)[int(len(frames)*0.95)], 2))
g.destroy()
if os.path.exists(settings.SAVE_FILE):
    os.remove(settings.SAVE_FILE)
