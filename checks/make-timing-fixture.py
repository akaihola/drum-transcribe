"""Regenerate the small AAC pulse fixture on atom (requires ffmpeg)."""
import subprocess
import sys
import tempfile
import wave
from array import array
from math import pi, sin
from pathlib import Path

TIMES = [.8, 1.6, 2.7, 3.8, 5, 6.3, 7.6]
rate = 48000
samples = array('h', [0]) * (12 * rate)
for time in TIMES:
    for i in range(int(.05 * rate)):
        samples[round(time * rate) + i] = round(12000 * sin(2 * pi * 2000 * i / rate))
if sys.byteorder != 'little':
    samples.byteswap()
with tempfile.TemporaryDirectory() as tmp:
    wav = Path(tmp) / 'pulses.wav'
    with wave.open(str(wav), 'wb') as f:
        f.setparams((1, 2, rate, len(samples), 'NONE', 'not compressed'))
        f.writeframes(samples.tobytes())
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else (
        Path(__file__).resolve().parents[1] / 'src/drum_transcribe/static/timing-pulses.m4a')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-c:a', 'aac',
                    '-b:a', '64k', '-movflags', '+faststart', str(target)], stdin=subprocess.DEVNULL, check=True)
    print(target)
