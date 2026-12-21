"""Cut short foley from the reference clips (door hardware, sheets, steps, room tone). python foley.py CLIP_DIR OUT
Prints a voicing score per snippet: anything speech-like (sustained pitch, 80-400 Hz) is rejected."""
import sys, glob, subprocess, numpy as np, os
from scipy.signal import butter, sosfilt
SR = 44100; src, out = sys.argv[1:3]
CUT = dict(closet_open=('0392', 3.95, 6.05), closet_close=('0392', 9.30, 10.25), door_open=('0393', 6.30, 8.70), door_close=('0393', 15.10, 16.05), step1=('0393', 2.08, 2.60), step2=('0391', 2.13, 2.62), step3=('0391', 12.20, 12.70), step4=('0393', 21.52, 21.95), sheet_up=('0392', .30, 3.20), sheet_down=('0392', 11.60, 14.95), blind1=('0391', 3.15, 4.35), blind2=('0391', 9.00, 10.20), tone=('0390', .10, 5.60))
def load(n): f = glob.glob(f'{src}/*IMG_{n}.mov')[0]; return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout, np.float32)
def voicing(x):
    x = sosfilt(butter(4, [80, 1200], 'band', fs=SR, output='sos'), x)[::4]; r = SR // 4; n = int(.05 * r); best = []; ref = np.sqrt((x ** 2).mean()) + 1e-9
    for i in range(0, len(x) - n, n // 2):
        f = x[i:i + n] * np.hanning(n)
        if np.sqrt((f ** 2).mean()) < .4 * ref: best.append(0); continue
        a = np.correlate(f, f, 'full')[n - 1:]; a /= a[0] + 1e-12; w = np.correlate(np.hanning(n), np.hanning(n), 'full')[n - 1:]; a = a / (w / w[0] + .02); lo, hi = r // 400, r // 80; best.append(a[lo:hi].max())
    v = np.array(best) > .75; run = m = 0
    for q in v: run = run + 1 if q else 0; m = max(m, run)
    return m * .025
C = {}
for k, (n, a, b) in CUT.items():
    if n not in C: C[n] = load(n)
    x = C[n][int(a * SR):int(b * SR)].copy(); v = voicing(x); x = sosfilt(butter(2, 45 if k != 'tone' else 60, 'high', fs=SR, output='sos'), x)
    if k == 'tone': f = int(.8 * SR); t = np.linspace(0, 1, f); y = x[f:].copy(); y[-f:] = y[-f:] * np.sqrt(1 - t) + x[:f] * np.sqrt(t); x = y
    else: f = int(.012 * SR); x[:f] *= np.linspace(0, 1, f); g = int(.09 * SR); x[-g:] *= np.linspace(1, 0, g) ** 2
    pk = np.abs(x).max(); x = x / pk * .85; ok = v < .20; print(f'{k:13s} {len(x) / SR:4.2f}s peak {pk:.3f} longest voiced run {v * 1000:3.0f} ms', 'ok' if ok else 'REJECTED')
    if ok: subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', '80k', f'{out}/{k}.mp3'], input=x.astype(np.float32).tobytes())
    elif os.path.exists(f'{out}/{k}.mp3'): os.remove(f'{out}/{k}.mp3')
