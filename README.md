# Matchday Locker

Concept proposal for a jersey store: a stadium flies down into a bright locker room, and shoppers slide along a wall of lockers. Sample kits and prices only.

Static site in `public/`, served by Cloudflare Workers static assets.

## Run locally

    npm install
    npm run dev

## Deploy

Connect this repo in Cloudflare (Workers Builds) with deploy command `npx wrangler deploy`, or run `npm run deploy` after `wrangler login`.

## How the footage works

One Flow clip does everything: a stadium descent, a bloom into a bright locker room, then a sideways dolly past six lockers.
`tools/build_wall.py` cuts it into what the page uses:

- `public/hero/001.webp ...` the descent, played when someone taps Enter (tap again to skip).
- `public/wall/wall.webp` (and `wall-sm.webp` for phones) one wide still of the whole locker wall. Each locker is taken from the frame where it sits in the middle, so the page slides along a still image: smooth at any speed, nothing to scrub, no frame limit.
- `public/kits/k1.webp ...` one cut-out per shirt for the detail panel.
- `public/hero/meta.json` frame count, wall size, where each shirt and name plate hangs.

```
pip install opencv-python numpy scipy rembg onnxruntime
python3 tools/build_wall.py path/to/clip.mp4
```

The numbers at the top of the script (first dolly frame, post positions, which shirt to recolour) are measured from the current clip. A new clip needs them checked.

Kit names and prices are in the `KITS` list in `public/index.html`.
