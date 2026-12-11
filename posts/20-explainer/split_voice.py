#!/usr/bin/env python3
"""Find the spoken phrases in a voiceover take (silence gaps >= 0.35 s).
Usage: python3 split_voice.py assets/voice.mp3"""
import subprocess
import sys

import numpy as np

path = sys.argv[1]
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'],
                     capture_output=True).stdout
a = np.frombuffer(raw, dtype=np.int16).astype(float) / 32768
hop = 160                                            # 10 ms
rms = np.array([np.sqrt((a[i:i + hop] ** 2).mean()) for i in range(0, len(a) - hop, hop)])
db = 20 * np.log10(rms + 1e-9)
voiced = db > (db.max() - 38)
phrases, start, quiet = [], None, 0
for i, v in enumerate(voiced):
    if v:
        if start is None:
            start = i
        quiet = 0
    elif start is not None:
        quiet += 1
        if quiet >= 35:
            phrases.append((start / 100, (i - quiet + 1) / 100))
            start, quiet = None, 0
if start is not None:
    phrases.append((start / 100, len(voiced) / 100))
print(f'duration {len(a) / 16000:.2f}s')
for k, (s, e) in enumerate(phrases):
    print(f'{k}: {s:6.2f} -> {e:6.2f}  ({e - s:.2f}s)')
