"""Build C1 training shards from Wikimedia Commons, keeping only files whose licence allows training without
share-alike or non-commercial terms: CC0, public domain, CC BY 2.0 to 4.0. Every image keeps its author, licence
and file page; CC BY credits are written to ATTRIBUTION.md.

Sets (category -> C1 style):
  cinematic   Commons Featured pictures, Quality images and Picture of the Year finalists: images the Commons
              community voted best for light, composition and technique ("award-winning visuals"). A second,
              local quality filter (sharpness, contrast, colourfulness, size) keeps only the strongest.
  anime/...   openly licensed anime-, manga-, cyberpunk- and fantasy-style artwork, including Pepper&Carrot
              (David Revoy, CC BY 4.0).

  python -m cvision.c1model.build_dataset_commons OUT_DIR --set cinematic --max 6000
  python -m cvision.c1model.build_dataset_commons OUT_DIR --set anime --max 4000

No copyrighted film, TV or anime frames are used: only files their authors released under the licences above.
"""
import argparse
import concurrent.futures as cf
import hashlib
import html
import io
import json
import os
import re
import time

import numpy as np
import requests
from PIL import Image

from .data import STORE, manifest

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "CreatorOne-dataset-builder/0.1 (open-licence image collection for model training)"}

SETS = {
    "cinematic": [("Featured pictures on Wikimedia Commons", "cinematic"),
                  ("Quality images", "cinematic"),
                  ("Pictures of the Year (finalists)", "cinematic"),
                  ("Featured night shots", "cinematic"),
                  ("Featured pictures of landscapes", "cinematic"),
                  ("Featured pictures of people", "cinematic")],
    "anime": [("Pepper&Carrot", "anime"), ("Anime-style artworks", "anime"), ("Manga-style drawings", "manga"),
              ("Anime and manga fan art", "anime"), ("Cyberpunk art", "scifi"), ("Digital fantasy art", "fantasy"),
              ("Fantasy art", "fantasy"), ("Concept art", "illustration"), ("Digital paintings", "illustration")],
    # broad everyday subjects so the base model knows more things (animals, buildings, vehicles, food, objects...)
    "general": [("Featured pictures of animals", "photograph"), ("Featured pictures of birds", "photograph"),
                ("Featured pictures of architecture", "photograph"), ("Featured pictures of vehicles", "photograph"),
                ("Featured pictures of food and drink", "photograph"), ("Featured pictures of plants", "photograph"),
                ("Featured pictures of objects", "photograph"), ("Featured pictures of astronomy", "scifi"),
                ("Featured pictures of sports", "photograph"), ("Featured pictures of cities", "cinematic"),
                ("Valued images of animals", "photograph"), ("Valued images of architecture", "photograph")],
    # faces and hands, close up first (Jamee Dec 24: "Focus on that then work up to full image"): portraits, faces,
    # hands and gestures, then people in whole scenes
    "people": [("Portrait photographs", "photograph"), ("Close-up photographs of human faces", "photograph"),
               ("Quality images of people", "photograph"), ("Featured pictures of people", "photograph"),
               ("Valued images of people", "photograph"), ("Smiling women", "photograph"), ("Smiling men", "photograph"),
               ("Human hands", "photograph"), ("Hand gestures", "photograph"), ("Hands in art", "drawing"),
               ("Portrait paintings", "painting"), ("Self-portraits", "photograph"), ("Headshots", "photograph"),
               ("Children's portraits", "photograph"), ("Elderly people", "photograph")],
    # the body one part at a time (Jamee Dec 24: "Face hands arms legs body then full body"); each set is one stage
    "faces": [("Close-up photographs of human faces", "photograph"), ("Portrait photographs", "photograph"),
              ("Headshots", "photograph"), ("Human faces", "photograph"), ("Smiling women", "photograph"),
              ("Smiling men", "photograph"), ("Portrait paintings", "painting"), ("Eyes (human)", "photograph")],
    "hands": [("Human hands", "photograph"), ("Hand gestures", "photograph"), ("Hands in art", "drawing"),
              ("Hands holding objects", "photograph"), ("Handshakes", "photograph"), ("Fingers", "photograph")],
    "arms": [("Human arms", "photograph"), ("Raised arms", "photograph"), ("Arm wrestling", "photograph"),
             ("Crossed arms", "photograph"), ("Waving", "photograph"), ("Hugging", "photograph")],
    "legs": [("Human legs", "photograph"), ("People running", "photograph"), ("Ballet dancers", "photograph"),
             ("Human feet", "photograph"), ("Jumping people", "photograph"), ("Kicking", "photograph")],
    "body": [("Half-length portraits", "photograph"), ("Half-length portrait paintings", "painting"),
             ("Seated people", "photograph"), ("People at work", "photograph"), ("Musicians performing", "photograph")],
    "fullbody": [("Full-length portraits", "photograph"), ("Full-length portrait paintings", "painting"),
                 ("Standing people", "photograph"), ("People walking", "photograph"), ("Dancers", "photograph"),
                 ("Athletes in action", "photograph"), ("Street fashion", "photograph")],
    # kaiju / giant-monster look: public-domain monster films and openly licensed creature art and destruction photos
    "kaiju": [("The Lost World (1925 film)", "kaiju"), ("Gertie the Dinosaur", "kaiju"), ("Kaiju", "kaiju"),
              ("Giant monsters", "kaiju"), ("Dinosaurs in art", "kaiju"), ("Paleoart", "kaiju"),
              ("Dragons in art", "kaiju"), ("Sea monsters in art", "kaiju"), ("Monster statues", "kaiju"),
              ("Volcanic eruptions", "cinematic"), ("Destroyed buildings", "cinematic"), ("Lightning", "cinematic")],
}

LIC_MAP = [(re.compile(r"^cc0"), "CC0-1.0"), (re.compile(r"public domain|^pd"), "public-domain"),
           (re.compile(r"^cc[- ]by[- ]4\.0$"), "CC-BY-4.0"), (re.compile(r"^cc[- ]by[- ]3\.0"), "CC-BY-3.0"),
           (re.compile(r"^cc[- ]by[- ]2\.5"), "CC-BY-2.5"), (re.compile(r"^cc[- ]by[- ]2\.0"), "CC-BY-2.0")]


def licence_of(short: str):
    s = (short or "").strip().lower()
    if re.search(r"by[- ]sa[- ]4\.0", s):
        return "CC-BY-SA-4.0"
    if re.search(r"by[- ]sa[- ]3\.0", s):
        return "CC-BY-SA-3.0"
    if "-sa" in s or " sa" in s or "nc" in s or "-nd" in s or " nd" in s:
        return None
    for rx, name in LIC_MAP:
        if rx.search(s):
            return name
    return None


def strip_html(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()


def members(category, limit, depth=1):
    """Files in a category (and, with depth, its direct subcategories)."""
    files, cats, seen = [], [category], set()
    for _ in range(depth + 1):
        nxt = []
        for cat in cats:
            if cat in seen:
                continue
            seen.add(cat)
            cont = {}
            while len(files) < limit:
                params = {"action": "query", "format": "json", "generator": "categorymembers",
                          "gcmtitle": f"Category:{cat}", "gcmlimit": 50, "gcmtype": "file|subcat",
                          "prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 256 if STORE <= 200 else 500, **cont}
                r = requests.get(API, params=params, headers=UA, timeout=60)
                if r.status_code == 429:
                    time.sleep(20)
                    continue
                r.raise_for_status()
                d = r.json()
                for p in (d.get("query", {}).get("pages") or {}).values():
                    if p.get("ns") == 14:
                        nxt.append(p["title"].split(":", 1)[1])
                    elif p.get("imageinfo"):
                        files.append(p)
                if "continue" not in d:
                    break
                cont = d["continue"]
                time.sleep(0.5)
        cats = nxt
    return files[:limit]


def quality(arr):
    """Our own quality numbers (no pretrained scorer): sharpness, contrast, colourfulness."""
    g = arr.astype(np.float32).mean(2)
    lap = g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    r, gg, b = (arr[..., i].astype(np.float32) for i in range(3))
    rg, yb = r - gg, 0.5 * (r + gg) - b
    colour = np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2)
    return {"sharpness": float(lap.var()), "contrast": float(g.std()), "colourfulness": float(colour)}


def fetch(page):
    ii = page["imageinfo"][0]
    if ii.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
        return None
    if min(ii.get("width", 0), ii.get("height", 0)) < 512:
        return None
    meta = ii.get("extmetadata") or {}
    lic = licence_of((meta.get("LicenseShortName") or {}).get("value", ""))
    if lic is None:
        return None
    url = ii.get("thumburl") or ii.get("url")
    for _ in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            if r.status_code == 200:
                img = Image.open(io.BytesIO(r.content)).convert("RGB")
                w, h = img.size
                s = min(w, h)
                img = img.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
                arr = np.asarray(img.resize((STORE, STORE), Image.BICUBIC), dtype=np.uint8)
                return arr, lic, meta, ii
            if r.status_code == 429:
                time.sleep(10)
        except Exception:
            time.sleep(2)
    return None


# subject words put in front of each caption of a body-part set, so the prompt "close-up of a hand" means something
SUBJECT = {"faces": "close-up of a face", "hands": "close-up of hands", "arms": "arms", "legs": "legs",
           "body": "upper body of a person", "fullbody": "full body of a person"}
# never train on nudity or sexual material from open sets: skip a file whose title, description or categories say so
BLOCK = re.compile(r"\b(nude|nudes|nudity|naked|topless|bottomless|erotic|erotica|porn|pornograph\w*|sexual|sex|genital\w*|"
                   r"penis|vagina|vulva|breasts?|nipples?|buttocks|lingerie|underwear|bikini|stripper|fetish)\b", re.I)


def blocked(page, meta):
    txt = " ".join([page.get("title", ""), strip_html((meta.get("ObjectName") or {}).get("value")),
                    strip_html((meta.get("ImageDescription") or {}).get("value")),
                    strip_html((meta.get("Categories") or {}).get("value"))])
    return bool(BLOCK.search(txt))


def caption(page, meta, style, subject=""):
    name = strip_html((meta.get("ObjectName") or {}).get("value")) or page["title"].split(":", 1)[1].rsplit(".", 1)[0]
    desc = strip_html((meta.get("ImageDescription") or {}).get("value"))[:160]
    parts = [style.replace("_", " ")] + ([subject] if subject else []) + [name.replace("_", " ")]
    if desc and desc.lower() not in name.lower():
        parts.append(desc)
    return ", ".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--set", choices=list(SETS), required=True)
    ap.add_argument("--max", type=int, default=5000)
    ap.add_argument("--keep-top", type=float, default=0.7, help="cinematic: keep this share by quality score")
    ap.add_argument("--minutes", type=float, default=0, help="stop collecting after this long and keep what we have")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    t_start = time.time()
    os.makedirs(a.out, exist_ok=True)
    pages, seen = [], set()
    per_cat = max(200, int(a.max * 2.5 / len(SETS[a.set])))
    for cat, style in SETS[a.set]:
        try:
            got = members(cat, per_cat)
        except Exception as e:
            print(f"{cat}: failed ({e})", flush=True)
            continue
        for p in got:
            if p["title"] not in seen:
                seen.add(p["title"])
                pages.append((p, style))
        print(f"{cat}: {len(got)} files listed", flush=True)
    rows, skipped_nsfw = [], 0
    deadline = t_start + a.minutes * 60 if a.minutes else None   # counted from start, listing included
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for (page, style), res in zip(pages, ex.map(lambda ps: fetch(ps[0]), pages)):
            if deadline and time.time() > deadline:
                print(f"time budget reached with {len(rows)} images; keeping them", flush=True)
                ex.shutdown(wait=False, cancel_futures=True)
                break
            if res is None:
                continue
            arr, lic, meta, ii = res
            if blocked(page, meta):
                skipped_nsfw += 1
                continue
            q = quality(arr)
            artist = strip_html((meta.get("Artist") or {}).get("value"))[:120] or "unknown"
            rows.append((arr, {"id": "commons-" + hashlib.sha1(page["title"].encode()).hexdigest()[:12],
                               "caption": caption(page, meta, style, SUBJECT.get(a.set, "")), "style": style, "licence": lic,
                               "source": "wikimedia-commons", "source_url": ii.get("descriptionurl"),
                               "credit": f"{artist}, {lic}, via Wikimedia Commons", "quality": q,
                               "sha256": hashlib.sha256(arr.tobytes()).hexdigest()[:16]}))
            if len(rows) % 500 == 0:
                print(f"{len(rows)} usable images", flush=True)
            if len(rows) >= a.max * 1.5:
                break
    if a.set == "cinematic" and rows:
        # rank by our own quality numbers and keep the top share
        qs = np.array([[r[1]["quality"][k] for k in ("sharpness", "contrast", "colourfulness")] for r in rows])
        ranks = qs.argsort(0).argsort(0).mean(1) / len(rows)
        order = np.argsort(-ranks)
        keep = order[: int(len(rows) * a.keep_top)]
        rows = [rows[i] for i in sorted(keep)]
    rows = rows[: a.max]
    np.save(os.path.join(a.out, "images.npy"), np.stack([r[0] for r in rows]))
    with open(os.path.join(a.out, "meta.jsonl"), "w") as f:
        for _, m in rows:
            f.write(json.dumps(m) + "\n")
    metas = [m for _, m in rows]
    man = manifest(metas)
    man["skipped_nudity_or_sexual"] = skipped_nsfw
    man["licence_note"] = "Wikimedia Commons files under CC0, public domain, CC BY 2.0-4.0 or CC BY-SA 3.0/4.0 (no NC/ND)."
    json.dump(man, open(os.path.join(a.out, "manifest.json"), "w"), indent=2)
    with open(os.path.join(a.out, "ATTRIBUTION.md"), "w") as f:
        f.write("# Credits for CC BY images in this C1 training shard\n\n")
        for m in metas:
            if m["licence"].startswith("CC-BY"):  # BY and BY-SA both need credit
                f.write(f"- {m['credit']} - {m['source_url']}\n")
    print(json.dumps(man, indent=2))


if __name__ == "__main__":
    main()
