import pathlib
import os, sys
ROOT = str(pathlib.Path(__file__).resolve().parent.parent)
os.chdir(ROOT)
sys.path.insert(0, ROOT)
from tools.make_audio import (
    sfx_click, sfx_hover, sfx_coin, sfx_catch, sfx_feed, sfx_grow,
    sfx_complete, sfx_victory, sfx_error, sfx_bubble, sfx_countdown,
    sfx_unlock, sfx_bubbles_loop,
    music_menu, music_gameplay, music_ambient,
    sfx_intro_sting,
)
from tools.make_audio import write_wav
OUT = os.path.join(ROOT, 'assets', 'sounds')
os.makedirs(OUT, exist_ok=True)
items = [
    ('ui_click.wav', sfx_click, 44100),
    ('ui_hover.wav', sfx_hover, 44100),
    ('coin.wav', sfx_coin, 44100),
    ('catch.wav', sfx_catch, 44100),
    ('feed.wav', sfx_feed, 44100),
    ('grow.wav', sfx_grow, 44100),
    ('mission.wav', sfx_complete, 44100),
    ('victory.wav', sfx_victory, 44100),
    ('error.wav', sfx_error, 44100),
    ('bubble.wav', sfx_bubble, 44100),
    ('countdown.wav', sfx_countdown, 44100),
    ('unlock.wav', sfx_unlock, 44100),
    ('bubbles_loop.wav', sfx_bubbles_loop, 44100),
    ('intro_sting.wav', sfx_intro_sting, 44100),
    ('music_menu.wav', music_menu, 22050),
    ('music_game.wav', music_gameplay, 22050),
    ('music_ambient.wav', music_ambient, 22050),
]
for name, fn, sr in items:
    data = fn()
    write_wav(name, data, sr=sr)
    print(f'regenerated {name}')
print('DONE')
