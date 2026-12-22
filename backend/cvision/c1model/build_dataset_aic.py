"""Build a C1 training shard from the Art Institute of Chicago's open-access collection.

Only artworks the museum marks as public domain are used; AIC releases those images under CC0
(https://www.artic.edu/open-access/open-access-images). Every image keeps its AIC id, title, artist, date and
source link in meta.jsonl, so the licence of each training image can be traced.

  python -m cvision.c1model.build_dataset_aic OUT_DIR --per-class painting=4000 photograph=4000 print=4000 drawing=3000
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

from .data import STORE

API = "https://api.artic.edu/api/v1/artworks/search"
IIIF = "https://www.artic.edu/iiif/2/{}/full/!256,256/0/default.jpg"
HEADERS = {"AIC-User-Agent": "CreatorOne-CVision-dataset-builder", "User-Agent": "CreatorOne-CVision-dataset-builder"}
FIELDS = ["id", "title", "artist_title", "date_display", "medium_display", "classification_title", "style_title",
          "place_of_origin", "image_id", "is_public_domain", "subject_titles"]


def style_for(rec):
    cls = (rec.get("classification_title") or "").lower()
    med = (rec.get("medium_display") or "").lower()
    place = (rec.get("place_of_origin") or "").lower()
    st = (rec.get("style_title") or "").lower()
    if "photograph" in cls:
        return "photograph"
    if "print" in cls and ("japan" in place or "japanese" in st or "edo" in st or "ukiyo" in st):
        return "japanese_print"
    if "print" in cls:
        return "print"
    if "watercolor" in med or "watercolour" in med:
        return "watercolor"
    if "painting" in cls:
        return "painting"
    if "drawing" in cls:
        return "drawing"
    return "any"


def caption(rec, style):
    parts = [style.replace("_", " ")]
    if rec.get("title"):
        parts.append(rec["title"])
    subj = rec.get("subject_titles") or []
    if subj:
        parts.append(", ".join(subj[:4]))
    if rec.get("medium_display"):
        parts.append(rec["medium_display"][:80])
    if rec.get("artist_title"):
        parts.append("by " + rec["artist_title"])
    if rec.get("date_display"):
        parts.append(str(rec["date_display"]))
    return ", ".join(parts)


def search(classification, limit):
    out, page = [], 1
    while len(out) < limit and page <= 100:
        body = {"query": {"bool": {"filter": [{"term": {"is_public_domain": True}},
                                              {"exists": {"field": "image_id"}},
                                              {"match": {"classification_title": classification}}]}},
                "fields": FIELDS, "limit": 100, "page": page}
        for attempt in range(5):
            r = requests.post(API, json=body, headers=HEADERS, timeout=60)
            if r.status_code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            r.raise_for_status()
            break
        data = r.json().get("data") or []
        if not data:
            break
        out += [d for d in data if d.get("image_id") and d.get("is_public_domain")]
        page += 1
        time.sleep(1.1)   # AIC asks for at most 60 API requests a minute
    return out[:limit]


def fetch(rec):
    url = IIIF.format(rec["image_id"])
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=60)
            if r.status_code == 200:
                img = Image.open(io.BytesIO(r.content)).convert("RGB")
                w, h = img.size
                if min(w, h) < 96:
                    return None
                s = min(w, h)
                img = img.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
                img = img.resize((STORE, STORE), Image.BICUBIC)
                return np.asarray(img, dtype=np.uint8), url
        except Exception:
            time.sleep(2)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--per-class", nargs="+", default=["painting=4000", "photograph=4000", "print=4000",
                                                      "drawing=3000"])
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    recs, seen = [], set()
    for item in args.per_class:
        cls, n = item.split("=")
        found = search(cls, int(n))
        for r in found:
            if r["id"] not in seen:
                seen.add(r["id"])
                recs.append(r)
        print(f"{cls}: {len(found)} records", flush=True)
    imgs, metas = [], []
    t0 = time.time()
    with cf.ThreadPoolExecutor(args.workers) as ex:
        for rec, res in zip(recs, ex.map(fetch, recs)):
            if res is None:
                continue
            arr, url = res
            st = style_for(rec)
            imgs.append(arr)
            metas.append({"id": f"aic-{rec['id']}", "caption": caption(rec, st), "style": st,
                          "licence": "CC0-1.0", "source": "art-institute-of-chicago",
                          "source_url": f"https://www.artic.edu/artworks/{rec['id']}", "image_url": url,
                          "credit": f"Art Institute of Chicago, {rec.get('artist_title') or 'unknown artist'}",
                          "sha256": hashlib.sha256(arr.tobytes()).hexdigest()[:16]})
            if len(imgs) % 1000 == 0:
                print(f"{len(imgs)} images, {time.time() - t0:.0f}s", flush=True)
    np.save(os.path.join(args.out, "images.npy"), np.stack(imgs))
    with open(os.path.join(args.out, "meta.jsonl"), "w") as f:
        for m in metas:
            f.write(json.dumps(m) + "\n")
    from .data import manifest
    man = manifest(metas)
    man["licence_note"] = ("Art Institute of Chicago public-domain artworks, images released under CC0 "
                           "(https://www.artic.edu/open-access/open-access-images)")
    json.dump(man, open(os.path.join(args.out, "manifest.json"), "w"), indent=2)
    print(json.dumps(man, indent=2))


if __name__ == "__main__":
    main()
