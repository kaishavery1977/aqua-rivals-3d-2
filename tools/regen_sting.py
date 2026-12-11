import pathlib
import os, sys
ROOT = str(pathlib.Path(__file__).resolve().parent.parent)
os.chdir(ROOT)
sys.path.insert(0, ROOT)
from tools.make_audio import sfx_intro_sting
from tools.make_audio import write_wav
OUT = os.path.join(ROOT, 'assets', 'sounds')
os.makedirs(OUT, exist_ok=True)
data = sfx_intro_sting()
write_wav('intro_sting.wav', data)
sz = os.path.getsize(os.path.join(OUT, 'intro_sting.wav'))
print(f'regenerated intro_sting.wav: {sz} bytes ({sz/44100/2:.2f}s)')
