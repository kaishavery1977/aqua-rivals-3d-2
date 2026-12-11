import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
from panda3d.core import loadPrcFileData
loadPrcFileData('', 'window-type offscreen\nwin-size 1280 720\naudio-library-name null\nnotify-level error')
import settings
settings.SAVE_FILE = os.path.join(ROOT, 'tools', '_intro_save.json')
from save_manager import default_save, save
data = default_save()
data['settings']['intro_seen'] = False
save(data, settings.SAVE_FILE)
from game import Game
g = Game(show_intro=True)
intro = g.intro
print('intro is', intro)

if intro is not None:
    g.taskMgr.step()
    # Run 4 tries, capture at frame 100 each time, measure logo phase ms
    for try_i in range(4):
        # reset
        g.destroy()
        g = Game(show_intro=True)
        intro = g.intro
        g.taskMgr.step()
        start = time.perf_counter()
        for _ in range(100):
            g.taskMgr.step()
            if intro.done:
                break
        logo_ms = (time.perf_counter() - start) * 1000
        g.graphicsEngine.renderFrame()
        from panda3d.core import PNMImage
        img = PNMImage()
        g.win.getScreenshot(img)
        fn = f'screenshots/intro_logo_try{try_i}.png'
        img.write(fn)
        print(f'try {try_i}: captured {fn} at phase {intro.phase if intro else "N/A"} logo_ms={logo_ms:.1f}')
        g.destroy()
else:
    print('no intro')
