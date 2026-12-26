#!/usr/bin/env python3
"""Cut one Flow video (stadium descent into a locker row, then a sideways dolly)
into what the page needs:

  public/hero/001.webp ...   the descent, played on Enter
  public/wall/wall.webp      one wide still of the whole locker wall, stitched
                             from the dolly (each bay from the frame where it is centred)
  public/hero/meta.json      frame count, fps, wall size and where each shirt hangs

Usage: python3 tools/build_wall.py path/to/clip.mp4
Needs: opencv-python, numpy, scipy, ffmpeg (libwebp)."""
import sys, os, json, subprocess, shutil
import cv2, numpy as np

SRC = sys.argv[1]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "public")
HERO, WALL = os.path.join(ROOT, "hero"), os.path.join(ROOT, "wall")
S = 108            # first frame of the dolly (room has fully resolved)
BAY0, BAY_W = 1549.0, 507.8   # world x of the first post and the bay width, measured from the clip
N_BAYS = 6
EDIT = {3: "green"}            # bay index to recolour (the clip repeated a shirt)
LATE = {4: 12.0}               # bay index -> earliest second to use (the clip morphs this shirt before then)

cap = cv2.VideoCapture(SRC); frames = []
while True:
    ok, fr = cap.read()
    if not ok: break
    frames.append(fr)
H, W = frames[0].shape[:2]; assert (W, H) == (1920, 1080), "expects a 1920x1080 clip"

# camera travel between frames (phase correlation on a half-size grey image)
win = cv2.createHanningWindow((960, 540), cv2.CV_32F)
g = [cv2.cvtColor(cv2.resize(f, (960, 540), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32) for f in frames[S:]]
dx = [0.0]
for a, b in zip(g, g[1:]):
    (sx, _), _ = cv2.phaseCorrelate(a, b, win); dx.append(-sx * 2)
D = np.cumsum(dx)              # world x of screen x = 0 for frame S+n  is  D[n]

def pick(cx, not_before=0):
    c = [(abs(D[n] + 960 - cx), n + S) for n in range(len(D)) if (n + S) / 24 >= not_before]
    return min(c)[1]

edges = [BAY0 + BAY_W * k for k in range(N_BAYS + 1)]
centres = [(edges[k] + edges[k + 1]) / 2 for k in range(N_BAYS)]
src_idx = [pick(centres[k], LATE.get(k, 0)) for k in range(N_BAYS)]
x_lo = int(round(D[src_idx[0] - S]))              # left edge of the first chosen frame
x_hi = int(round(D[src_idx[-1] - S] + 1920))      # right edge of the last
pano = np.zeros((H, x_hi - x_lo, 3), np.float32)
wsum = np.zeros((1, x_hi - x_lo, 1), np.float32)
FEATHER = 18
for k in range(N_BAYS):
    fi = src_idx[k]; off = int(round(D[fi - S])) - x_lo       # pano x of this frame's left edge
    a = x_lo if k == 0 else int(edges[k]); b = x_hi if k == N_BAYS - 1 else int(edges[k + 1])
    xs = np.arange(a - x_lo, b - x_lo)
    w = np.ones(len(xs), np.float32)
    if k > 0: w[:FEATHER] = np.linspace(0, 1, FEATHER)
    if k < N_BAYS - 1: w[-FEATHER:] = np.linspace(1, 0, FEATHER)
    # overlap the feather zones by extending each bay FEATHER px past its edge
    xa, xb = max(0, xs[0] - (FEATHER if k > 0 else 0)), min(pano.shape[1], xs[-1] + 1 + (FEATHER if k < N_BAYS - 1 else 0))
    xs = np.arange(xa, xb); w = np.ones(len(xs), np.float32)
    if k > 0: w[:2 * FEATHER] = np.linspace(0, 1, 2 * FEATHER)
    if k < N_BAYS - 1: w[-2 * FEATHER:] = np.linspace(1, 0, 2 * FEATHER)
    crop = frames[fi][:, xs - off].astype(np.float32)
    pano[:, xs] += crop * w[None, :, None]; wsum[:, xs] += w[None, :, None]
pano = (pano / np.maximum(wsum, 1e-6)).clip(0, 255).astype(np.uint8)

def recolour(img, cx, kind):
    """Give one shirt a different colour (forest green with white trim), keeping the cloth shading."""
    x0, x1 = int(cx - 252), int(cx + 252); y0, y1 = 150, 800
    roi = img[y0:y1, x0:x1].copy(); hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV).astype(np.float32)
    Hh, Ss, Vv = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    body = ((Ss < 105) & (Vv < 84)).astype(np.uint8)
    body = cv2.morphologyEx(body, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(body)
    big = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); mask = (lab == big).astype(np.uint8)
    # fill the silhouette (collar tag, folds) using the outer contour
    cs, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    mask = np.zeros_like(mask); cv2.drawContours(mask, cs, -1, 1, cv2.FILLED)
    near = cv2.dilate(mask, np.ones((45, 45), np.uint8)).astype(bool)
    B_, G_, R_ = [roi[..., c].astype(np.float32) for c in range(3)]
    trim = (((R_ - G_) > 40) & (R_ > 95) & ((R_ - B_) > 75) & near).astype(np.uint8)
    trim = cv2.morphologyEx(trim, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(trim)
    keep = np.zeros_like(trim)
    for j in range(1, n2):
        if st2[j, cv2.CC_STAT_AREA] > 300: keep[lab2 == j] = 1
    mask = cv2.dilate(mask, np.ones((2, 2), np.uint8))
    bm = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 1.0)[..., None]
    tm = cv2.GaussianBlur(cv2.dilate(keep, np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 1.0)[..., None]
    g = hsv.copy(); g[..., 0] = 62; g[..., 1] = 128; g[..., 2] = np.clip(Vv * 1.75 + 12, 0, 255)
    t = hsv.copy(); t[..., 1] = np.clip(Ss * .08, 0, 34); t[..., 2] = np.clip(150 + Vv * .35, 0, 244)
    gb = cv2.cvtColor(g.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32); tb = cv2.cvtColor(t.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    w_t = np.minimum(tm, 1.0); w_b = np.minimum(bm, 1.0) * (1 - w_t)
    out = roi.astype(np.float32) * (1 - w_b - w_t) + gb * w_b + tb * w_t
    img[y0:y1, x0:x1] = out.clip(0, 255).astype(np.uint8)

for k, kind in EDIT.items():
    recolour(pano, centres[k] - x_lo, kind)

os.makedirs(WALL, exist_ok=True); os.makedirs(HERO, exist_ok=True)
for f in os.listdir(HERO):
    if f.endswith(".webp") or f == "meta.json": os.remove(os.path.join(HERO, f))
cv2.imwrite("/tmp/_wall.png", pano)
subprocess.check_call(["ffmpeg", "-loglevel", "error", "-y", "-i", "/tmp/_wall.png", "-c:v", "libwebp", "-quality", "80", os.path.join(WALL, "wall.webp")])
# phone version: only the middle band of each view is ever shown, so keep full height but halve the width
sm = cv2.resize(pano, (pano.shape[1] * 3 // 4, H * 3 // 4), interpolation=cv2.INTER_AREA); cv2.imwrite("/tmp/_wall_sm.png", sm)
subprocess.check_call(["ffmpeg", "-loglevel", "error", "-y", "-i", "/tmp/_wall_sm.png", "-c:v", "libwebp", "-quality", "76", os.path.join(WALL, "wall-sm.webp")])

# descent: frames 0 .. the frame where the first bay is centred, at 1280 wide
END = src_idx[0]
tmp = "/tmp/_hero"; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
subprocess.check_call(["ffmpeg", "-loglevel", "error", "-y", "-i", SRC, "-vf", f"select='lte(n,{END})',scale=1280:-2", "-vsync", "0", "-c:v", "libwebp", "-quality", "62", os.path.join(tmp, "%03d.webp")])
files = sorted(os.listdir(tmp))
for f in files: shutil.move(os.path.join(tmp, f), os.path.join(HERO, f))
stops = [round(c - x_lo) for c in centres]
PLATE_DX = [1, -21, -27, -32, -41, -5]   # plate centre minus bay centre, measured on the stitched wall

meta = {"count": len(files), "fps": 24,
        "wall": {"w": pano.shape[1], "h": H, "sm": 0.75, "stops": stops, "bay": round(BAY_W),
                 "plates": [[s + d, 71, 146, 42] for s, d in zip(stops, PLATE_DX)], "shirt": [490, 440, 700], "tag": 880}}
json.dump(meta, open(os.path.join(HERO, "meta.json"), "w"))
print("hero frames", len(files), "wall", pano.shape[1], "x", H, "stops", stops, "src frames", src_idx)

# one cut-out per shirt for the detail panel
try:
    from rembg import remove, new_session
    sess = new_session("isnet-general-use"); os.makedirs(os.path.join(ROOT, "kits"), exist_ok=True)
    for k, cx in enumerate(stops):
        crop = pano[150:830, cx - 260:cx + 260]
        rgba = remove(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB), session=sess, post_process_mask=True)
        ys, xs = np.where(rgba[..., 3] > 128)
        out = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA)[max(ys.min() - 8, 0):ys.max() + 8, max(xs.min() - 8, 0):min(xs.max() + 8, 519)]
        cv2.imwrite("/tmp/_cut.png", out)
        subprocess.check_call(["ffmpeg", "-loglevel", "error", "-y", "-i", "/tmp/_cut.png", "-c:v", "libwebp", "-quality", "86", os.path.join(ROOT, "kits", f"k{k + 1}.webp")])
    print("cut-outs written")
except ImportError:
    print("rembg not installed: skipped the shirt cut-outs")
