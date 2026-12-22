# CVision — CreatorOne's image generator and editor

CVision is one app inside CreatorOne Studios (`/creator/cvision`) for making and editing **images** (no video).
It has one interface, one job manager and one image library. Image engines plug in through adapters, and each
adapter says what it can do, so the page only offers what the chosen engine really supports.

Local-first: no ComfyUI, no paid image APIs. Everything runs on your own CPU machines.

## What it does

| Area | Features |
|---|---|
| Generate | text to image, image to image, variations (subtle or strong), reference-image edits, inpaint and outpaint (CreatorOne Image Engine), batches of up to 8, seed, steps, guidance, aspect ratio or exact size, model choice |
| Prompt tools | Midjourney-style flags in the prompt (`--ar 16:9 --seed 42 --no text --style anime --n 4 --chaos 30`), prompt enhancement, labelled reference images (character, style, location, composition, pose) |
| Characters | saved character profiles with a locked description, seed and reference sheet, so each image of them starts from the same look |
| Edit | crop, resize (fit, fill, stretch), rotate, flip, brightness, contrast, saturation, sharpness, colour temperature, filters, background removal, 2× to 4× upscale (optionally with an AI detail pass), before-and-after slider |
| Layers | build a composition from library images (position, scale, rotation, opacity, blend mode, cut-out), then optionally blend it into one scene with a light AI pass |
| Library | every image with its full recipe; edits never overwrite, every version stays reachable; favourites, search, download |
| Styles | anime, manga, mature anime (18+), photorealistic, cinematic, fantasy, science fiction, illustration, painterly, western comic, pixel art, watercolour, 3D render, key art / poster |

## Engines

| Engine | What it is | Needs |
|---|---|---|
| `fastsd_cpu` | [FastSD CPU](https://github.com/rupeshs/fastsdcpu) (MIT) REST API. Models: `lcm:<id>` (LCM / turbo), `lora:<id>` (SD 1.5 + LCM-LoRA), `openvino:<id>` | `FASTSD_CPU_URL` |
| `creatorone_image_engine` | the CreatorOne Image Engine already in this repo: any A1111-compatible Stable Diffusion server (`--api`) running your own checkpoint. Adds inpaint, outpaint, samplers | `CREATORONE_IMAGE_ENGINE_URL`, or the Studio "Image Engine" node |
| more | any other local sdapi or FastSD server | `CVISION_EXTRA_ENGINES='[{"name":"anime-xl","kind":"a1111","url":"http://host:7861","label":"Anime XL"}]'` |

FastSD CPU has no inpainting, so CVision reports it as unsupported there instead of faking it.

## Install (one site, CPU)

```
docker compose -f deploy/flixsynctv/docker-compose.ecosystem.yml -f deploy/cvision/docker-compose.cvision.yml up -d --build
```

This adds a `fastsdcpu` service (pinned FastSD CPU, CPU-only PyTorch) and points CVision at it. The first image
with each model downloads that model into the `fastsd-models` volume.

Settings (environment of the API service):

| Variable | Default | Meaning |
|---|---|---|
| `FASTSD_CPU_URL` | empty | FastSD CPU API, e.g. `http://fastsdcpu:8000` |
| `CREATORONE_IMAGE_ENGINE_URL` | empty | your A1111-compatible server with your CreatorOne checkpoint |
| `CVISION_DEFAULT_ENGINE` | `fastsd_cpu` | engine picked when the request names none |
| `CVISION_STORAGE_DIR` | `$STUDIO_MEDIA_ROOT/cvision` | where images are stored |
| `CVISION_WORKERS` | 1 | parallel generation jobs (1 is right for one CPU engine) |
| `CVISION_ENGINE_TIMEOUT` | 900 | seconds one engine call may take |
| `CREATORONE_GUARD_DIR` | empty | the CreatorOne generation guard (character protection); without it results say UNVERIFIED |

Without Docker: run FastSD CPU's API with `python src/fastsd_api.py --port 8000` (copy `deploy/cvision/fastsd_api.py`
into FastSD CPU's `src/` folder), then set `FASTSD_CPU_URL=http://127.0.0.1:8000` for the FlixSyncTV API.

## Safety (uses the site's existing systems)

- Mature styles need the account to pass FlixSyncTV's After Dark age check (verified 18+).
- Prompts go through the site's content-moderation keywords.
- Character protection runs when the CreatorOne generation guard is installed.
- Sexual or mature images of anyone under 18 are always refused.
- Images start private to their creator. Ratings and review happen when a title is published, through the normal
  FlixSyncTV review queue.

## API

All under `/api/cvision`, creator accounts only: `GET /info`, `GET /engines?health=true`, `GET /engines/{name}/models`,
`POST /prompt/enhance`, `POST /generate`, `POST /variations`, `GET /jobs`, `GET /jobs/{id}?wait=30`,
`POST /jobs/{id}/cancel`, `GET /library`, `POST /upload`, `GET|PATCH|DELETE /images/{id}`, `GET /images/{id}/history`,
`POST /edit`, `POST /upscale`, `POST /compose`, `GET /compare`, `GET|POST /characters`. Image files are served from
`/files/{id}` with a signed, time-limited link.

## Tests

- `backend/tests/cvision_suite/test_cvision.py` — 22 API tests against stand-in engines that speak the real FastSD
  CPU and sdapi HTTP APIs.
- `backend/tests/cvision_suite/real_generation_test.py` — real images on CPU through a real FastSD CPU server, with
  timings (runs in `.github/workflows/cvision-ci.yml`, job `real-images`).
