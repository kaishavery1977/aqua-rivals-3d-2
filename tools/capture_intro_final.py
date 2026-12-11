import os, sys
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
    # Run to logo phase midpoint (frame ~80-100), capture
    for frame_i in range(120):
        g.taskMgr.step()
        if intro.done:
            print('early done at frame', frame_i)
            break
        if frame_i == 85:
            g.graphicsEngine.renderFrame()
            from panda3d.core import PNMImage
            img = PNMImage()
            g.win.getScreenshot(img)
            img.write('screenshots/intro_logo_final.png')
            print('saved logoscreenshot/intro_logo_final.png at frame', frame_i)
    # Keep going to end
    for _ in range(280):
        g.taskMgr.step()
        if intro.done:
            print('intro finished at frame', _)
            break
    g.graphicsEngine.renderFrame()
    from panda3d.core import PNMImage
    img = PNMImage()
    g.win.getScreenshot(img)
    img.write('screenshots/intro_after_final.png')
    print('saved screenshots/intro_after_final.png')
else:
    print('no intro')
g.destroy()
