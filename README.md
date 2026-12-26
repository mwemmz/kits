# Matchday Locker

Concept proposal for a jersey store: a stadium flies down into a bright locker room, and shoppers slide along a wall of lockers. Sample kits and prices only.

Static site in `public/`, served by Cloudflare Workers static assets.

## Run locally

    npm install
    npm run dev

## Deploy

Connect this repo in Cloudflare (Workers Builds) with deploy command `npx wrangler deploy`, or run `npm run deploy` after `wrangler login`.

## How the footage works

Two Flow clips: a stadium descent, and a 15 second dolly past six lockers while each shirt turns on its hanger.
`tools/build_room.py` cuts them into what the page uses:

- `public/hero/001.webp ...` the stadium descent, then 12 frames that dissolve the grass bloom into the first locker frame. Played when someone taps Enter (tap again to skip).
- `public/room/001.webp ...` the locker clip at 12 fps. The page blends neighbouring frames, so dragging scrubs the clip smoothly.
- `public/kits/k1.webp ...` a front-on photo of each shirt for the detail panel.
- `public/hero/meta.json` frame counts, the camera path measured from the clip (`C`), where each shirt sits along the drag (`P`) and which source frame and column each shirt is centred in (`stops`).

Dragging moves the room at the speed of your finger: the page looks up which frame has the camera at that position, so the shirts turn in their own time as you pass.

```
pip install opencv-python numpy
python3 tools/build_room.py stadium.mp4 lockers.mp4
```

`T` and `X` at the top of the script are, for each shirt, the second it faces the camera and where it hangs (pixels at 1920 wide). They are read off the current clip. A new clip needs them checked.

Kit names and prices are in the `KITS` list in `public/index.html`.
