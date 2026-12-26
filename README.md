# Matchday Locker

Concept proposal for a jersey store, shown as a locker-room rail. Sample kits and prices only.

Static site in `public/`, served by Cloudflare Workers static assets.

## Run locally

    npm install
    npm run dev

## Deploy

Connect this repo in Cloudflare (Workers Builds) with deploy command `npx wrangler deploy`, or run `npm run deploy` after `wrangler login`.

## Adding frames

- Per-shirt turn frames: `public/turns/<id>/001.webp` ... `048.webp` (transparent WebP)
- Optional room background frames: `public/frames/f_001.jpg` ...

## Stadium to locker transition

`public/index.html` plays a frame sequence when `public/hero/meta.json` exists, and falls back to the drawn stadium when it does not.

    tools/cut-hero.sh path/to/stadium-to-locker.mp4

This writes `public/hero/001.webp ...` and `meta.json`. Commit and push to deploy.
