"""Build a C1 training shard from The Metropolitan Museum of Art's Open Access collection.

Only objects the Met marks isPublicDomain=true are used; the Met releases those images under CC0
(https://www.metmuseum.org/policies/image-resources). Each image keeps its Met object id, title, artist, date and
page in meta.jsonl.

  python -m cvision.c1model.build_dataset_met OUT_DIR --query painting=3000 photograph=2500 "woodblock print=2000"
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

API = "https://collectionapi.metmuseum.org/public/collection/v1"
UA = {"User-Agent": "CreatorOne-dataset-builder/0.1"}


def get(url, **kw):
    for attempt in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=60, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (403, 429, 503):
                time.sleep(3 * (attempt + 1))
                continue
            return None
        except requests.RequestException:
            time.sleep(2)
    return None


def obj(oid):
    r = get(f"{API}/objects/{oid}")
    if r is None:
        return None
    o = r.json()
    if not o.get("isPublicDomain") or not o.get("primaryImageSmall"):
        return None
    img = get(o["primaryImageSmall"])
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
    im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s)).resize((STORE, STORE),
                                                                                          Image.BICUBIC)
    return np.asarray(im, dtype=np.uint8), o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--query", nargs="+", default=["painting=3500", "photograph=2500", "woodblock print=2500",
                                                   "drawing=2000", "watercolor=1000"])
    ap.add_argument("--minutes", type=float, default=0, help="stop collecting after this long and keep what we have")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ids, seen = [], set()
    for item in a.query:
        q, n = item.rsplit("=", 1)
        r = get(f"{API}/search", params={"q": q, "hasImages": "true", "isPublicDomain": "true"})
        found = (r.json().get("objectIDs") or []) if r is not None else []
        print(f"{q}: {len(found)} candidates", flush=True)
        got = 0
        for oid in found:
            if oid not in seen:
                seen.add(oid)
                ids.append(oid)
                got += 1
                if got >= int(n) * 1.4:
                    break
    imgs, metas = [], []
    deadline = time.time() + a.minutes * 60 if a.minutes else None
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for res in ex.map(obj, ids):
            if deadline and time.time() > deadline:
                print(f"time budget reached with {len(imgs)} images; keeping them", flush=True)
                ex.shutdown(wait=False, cancel_futures=True)
                break
            if res is None:
                continue
            arr, o = res
            rec = {"classification_title": o.get("classification") or o.get("objectName"),
                   "medium_display": o.get("medium"), "place_of_origin": o.get("culture") or o.get("country"),
                   "style_title": o.get("period")}
            st = style_for(rec)
            parts = [st.replace("_", " "), o.get("title") or o.get("objectName") or ""]
            if o.get("medium"):
                parts.append(o["medium"][:80])
            if o.get("artistDisplayName"):
                parts.append("by " + o["artistDisplayName"])
            if o.get("objectDate"):
                parts.append(o["objectDate"])
            imgs.append(arr)
            metas.append({"id": f"met-{o['objectID']}", "caption": ", ".join(p for p in parts if p), "style": st,
                          "licence": "CC0-1.0", "source": "metropolitan-museum",
                          "source_url": o.get("objectURL"), "credit": f"The Metropolitan Museum of Art, "
                                                                     f"{o.get('artistDisplayName') or 'unknown'}",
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
    man["licence_note"] = "The Met Open Access, public-domain objects, CC0"
    json.dump(man, open(os.path.join(a.out, "manifest.json"), "w"), indent=2)
    print(json.dumps(man, indent=2))


if __name__ == "__main__":
    main()
