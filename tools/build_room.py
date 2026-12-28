#!/usr/bin/env python3
"""Cut the two Flow clips into what the page needs.

  python3 tools/build_room.py stadium.mp4 lockers.mp4

stadium.mp4  the descent (stadium, grass, warm bloom). Only the first 90 frames are used.
lockers.mp4  15 s, 1920x1080, camera dollies past six lockers while each hanger turns.

Writes into public/:
  hero/001..102.webp   stadium descent, then 12 frames that dissolve the bloom into the first locker frame
  room/001..337.webp   the locker clip at 24 fps, 1600 wide (the page shows the nearest frame while moving)
  room-s/, hero-s/     lighter copies (960 and 800 wide) that phones and narrow windows load
  kits/k1..k6.webp     a front-on photo of each shirt in its locker, for the detail panel
  hero/meta.json       frame counts, camera path and where each shirt hangs

Needs: opencv-python, numpy, ffmpeg (libwebp)."""
import sys, os, json, subprocess, shutil, glob
import cv2, numpy as np

STAD, LOCK = sys.argv[1], sys.argv[2]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "public")
HERO, ROOM, KITS = (os.path.join(ROOT, d) for d in ("hero", "room", "kits"))
HERO_S, ROOM_S = os.path.join(ROOT, "hero-s"), os.path.join(ROOT, "room-s")

# the moment each shirt faces the camera straight on (seconds; the shirts keep turning, so this was picked frame by frame), and where it hangs then (source px at 1920 wide)
T = [0.0, 3.8333, 5.8333, 7.9167, 10.8333, 13.6667]
X = [882, 1260, 1331, 1162, 894, 495]
RFPS, LAST = 24, 14.0          # room frame rate, last second kept
STAD_KEEP, BLEND = 90, 12      # stadium frames used, dissolve length

def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)

# 1. room frames
shutil.rmtree(ROOM, ignore_errors=True); os.makedirs(ROOM)
n_room = int(LAST * RFPS) + 1
ff("-i", LOCK, "-vf", f"fps={RFPS},scale=1600:-1", "-frames:v", str(n_room), "-c:v", "libwebp", "-quality", "60", os.path.join(ROOM, "%03d.webp"))

# 2. camera path from tracked features (translation only; the shirts are the minority, RANSAC ignores them)
cap = cv2.VideoCapture(LOCK); g = []
while True:
    ok, fr = cap.read()
    if not ok: break
    g.append(cv2.cvtColor(cv2.resize(fr, (960, 540), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY))
tx = [0.0]
for a, b in zip(g, g[1:]):
    p0 = cv2.goodFeaturesToTrack(a, 1500, 0.01, 8)
    p1, st, _ = cv2.calcOpticalFlowPyrLK(a, b, p0, None, winSize=(31, 31), maxLevel=4)
    m = st.ravel() == 1
    M, _ = cv2.estimateAffinePartial2D(p0[m], p1[m], method=cv2.RANSAC, ransacReprojThreshold=1.0)
    tx.append(0.0 if M is None else M[0, 2])
cum = -2 * np.cumsum(tx)                      # camera travel in 1920-wide source px (grows as the camera moves right)
cum = np.maximum.accumulate(cum)
t24 = np.arange(len(cum)) / 24.0
C = np.interp(np.arange(n_room) / RFPS, t24, cum)
C = np.maximum.accumulate(np.convolve(np.pad(C, 4, mode="edge"), np.ones(9) / 9, mode="valid"))
idx = [int(round(t * RFPS)) for t in T]

# distance between neighbouring shirts in the world: what the camera travelled plus how far the shirt sits from centre
P = [0.0]
for j in range(len(T) - 1):
    P.append(P[-1] + (C[idx[j + 1]] - C[idx[j]]) + (X[j + 1] - X[j]))

# 3. hero: stadium frames, then the bloom dissolves into the first locker frame
shutil.rmtree(HERO, ignore_errors=True); os.makedirs(HERO)
ff("-i", STAD, "-frames:v", str(STAD_KEEP), "-vf", "scale=1280:-1", "-c:v", "libwebp", "-quality", "62", os.path.join(HERO, "%03d.webp"))
a = cv2.imread(os.path.join(HERO, f"{STAD_KEEP:03d}.webp")).astype(np.float32)
b = cv2.resize(cv2.imread(os.path.join(ROOM, "001.webp")), (a.shape[1], a.shape[0]), interpolation=cv2.INTER_AREA).astype(np.float32)
cream = np.array([214, 232, 245], np.float32)   # BGR, the colour of the bloom
for k in range(1, BLEND + 1):
    t = k / BLEND; t = t * t * (3 - 2 * t)
    f = a * (1 - t) + b * t
    f = f * (1 - .22 * np.sin(np.pi * t)) + cream * (.22 * np.sin(np.pi * t))
    cv2.imwrite(os.path.join(HERO, f"{STAD_KEEP + k:03d}.webp"), np.clip(f, 0, 255).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, 62])

# 4. a front-on photo of each shirt in its own locker, from the full-size frame, for the detail panel
os.makedirs(KITS, exist_ok=True)
for f in glob.glob(os.path.join(KITS, "*.webp")): os.remove(f)
cap = cv2.VideoCapture(LOCK)
for j, (t, x) in enumerate(zip(T, X)):
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(t * 24)))
    ok, fr = cap.read()
    x0 = int(max(0, min(1920 - 760, x - 380)))
    cv2.imwrite(os.path.join(KITS, f"k{j + 1}.webp"), fr[170:1060, x0:x0 + 760], [cv2.IMWRITE_WEBP_QUALITY, 86])

# 5. lighter copies for phones
for src, dst, w, q in ((ROOM, ROOM_S, 960, 56), (HERO, HERO_S, 800, 58)):
    shutil.rmtree(dst, ignore_errors=True); os.makedirs(dst)
    for f in sorted(glob.glob(os.path.join(src, "*.webp"))):
        im = cv2.imread(f); h = round(im.shape[0] * w / im.shape[1])
        cv2.imwrite(os.path.join(dst, os.path.basename(f)), cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_WEBP_QUALITY, q])

# 6. what the page needs to know
json.dump({
    "count": STAD_KEEP + BLEND, "fps": 24,
    "room": {"n": n_room, "fps": RFPS, "w": 1920, "h": 1080,
             "C": [round(float(v), 1) for v in C], "stops": [{"i": i, "x": x} for i, x in zip(idx, X)],
             "P": [round(float(v), 1) for v in P], "shirt": [650, 520, 830], "tag": 930}
}, open(os.path.join(HERO, "meta.json"), "w"), separators=(",", ":"))
print("frames", n_room, "hero", STAD_KEEP + BLEND, "stops", idx, "P", [round(v) for v in P])
