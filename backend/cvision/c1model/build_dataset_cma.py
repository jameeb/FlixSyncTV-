"""Cleveland Museum of Art Open Access (CC0) -> C1 training shard.

  python -m cvision.c1model.build_dataset_cma OUT [--per-type Painting=3000 Photograph=2500 ...] [--minutes 30]

Only records the museum marks CC0 and that have a web image are used. Each record keeps its museum URL and credit.
"""
import argparse
import concurrent.futures as cf
import hashlib
import io
import json
import os
import time

import numpy as np
import requests
from PIL import Image

from .build_dataset_aic import style_for
from .data import STORE, manifest

API = "https://openaccess-api.clevelandart.org/api/artworks/"
UA = {"User-Agent": "CreatorOne-dataset-builder/0.1"}


def get(url, **kw):
    for attempt in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=60, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (429, 503):
                time.sleep(3 * (attempt + 1))
                continue
            print(f"HTTP {r.status_code} for {url[:90]}", flush=True)
            return None
        except requests.RequestException:
            time.sleep(2)
    return None


def records(kind, n):
    out, skip = [], 0
    while len(out) < n:
        r = get(API, params={"cc0": 1, "has_image": 1, "type": kind, "limit": 500, "skip": skip})
        if r is None:
            break
        data = r.json().get("data") or []
        if not data:
            break
        out += [d for d in data if d.get("share_license_status") == "CC0" and ((d.get("images") or {}).get("web") or {}).get("url")]
        skip += 500
    return out[:n]


def fetch(d):
    img = get(d["images"]["web"]["url"])
    if img is None:
        return None
    try:
        im = Image.open(io.BytesIO(img.content)).convert("RGB")
    except Exception:
        return None
    w, h = im.size
    if min(w, h) < 120:
        return None
    s = min(w, h)
    im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s)).resize((STORE, STORE), Image.BICUBIC)
    return np.asarray(im, dtype=np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--per-type", nargs="+", default=["Painting=3000", "Photograph=2500", "Print=2500",
                                                       "Drawing=2000"])
    ap.add_argument("--minutes", type=float, default=0)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    recs = []
    for item in a.per_type:
        kind, n = item.rsplit("=", 1)
        got = records(kind, int(n))
        print(f"{kind}: {len(got)} CC0 records", flush=True)
        recs += got
    deadline = time.time() + a.minutes * 60 if a.minutes else None
    imgs, metas = [], []
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for d, arr in zip(recs, ex.map(fetch, recs)):
            if deadline and time.time() > deadline:
                print(f"time budget reached with {len(imgs)} images; keeping them", flush=True)
                ex.shutdown(wait=False, cancel_futures=True)
                break
            if arr is None:
                continue
            creators = ", ".join(c.get("description", "") for c in (d.get("creators") or []) if c.get("description"))
            rec = {"classification_title": d.get("type"), "medium_display": d.get("technique"),
                   "place_of_origin": (d.get("culture") or [""])[0], "style_title": None}
            st = style_for(rec)
            parts = [st.replace("_", " "), d.get("title") or ""]
            if d.get("technique"):
                parts.append(d["technique"][:80])
            if creators:
                parts.append("by " + creators[:80])
            if d.get("creation_date"):
                parts.append(str(d["creation_date"]))
            imgs.append(arr)
            metas.append({"id": f"cma-{d.get('id')}", "caption": ", ".join(p for p in parts if p), "style": st,
                          "licence": "CC0-1.0", "source": "cleveland-museum-of-art", "source_url": d.get("url"),
                          "credit": f"The Cleveland Museum of Art, {creators or 'unknown'}",
                          "sha256": hashlib.sha256(arr.tobytes()).hexdigest()[:16]})
            if len(imgs) % 1000 == 0:
                print(f"{len(imgs)} images", flush=True)
    if not imgs:
        raise SystemExit("no images")
    np.save(os.path.join(a.out, "images.npy"), np.stack(imgs))
    with open(os.path.join(a.out, "meta.jsonl"), "w") as f:
        for m in metas:
            f.write(json.dumps(m) + "\n")
    man = manifest(metas)
    man["licence_note"] = "Cleveland Museum of Art Open Access, CC0"
    json.dump(man, open(os.path.join(a.out, "manifest.json"), "w"), indent=2)
    print(json.dumps(man, indent=2))


if __name__ == "__main__":
    main()
