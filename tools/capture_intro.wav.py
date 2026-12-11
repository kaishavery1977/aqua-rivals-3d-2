import pathlib
import os, sys, time
ROOT = str(pathlib.Path(__file__).resolve().parent.parent)
os.chdir(ROOT)
sys.path.insert(0, ROOT)
from panda3d.core import loadPrcFileData
loadPrcFileData("", "\n".join([
    "win-size 1280 720",
    "audio-library-name null",
    "notify-level warning",
    "show-frame-rate-meter 0",
]))
import settings
settings.SAVE_FILE = os.path.join(ROOT, "tools", "_intro_capture_save.json")
if os.path.exists(settings.SAVE_FILE):
    os.remove(settings.SAVE_FILE)
from save_manager import default_save, save
data = default_save()
data["settings"]["intro_seen"] = False
save(data, settings.SAVE_FILE)
from game import Game
g = Game(show_intro=True)
g.set_fullscreen(False, persist=False)
for _ in range(400):
    g.taskMgr.step()
    time.sleep(0.016)
g.destroy()
if os.path.exists(settings.SAVE_FILE):
    os.remove(settings.SAVE_FILE)
