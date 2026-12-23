"""Independent judges: outside eyes that C1 is never trained against.

The phase-1 loop was scored by the same inspector it optimised, so its gains could be "inspector gains". These
judges are held out: they are used ONLY to validate a candidate (benchmark + promotion gate), never as a
training reward, so a candidate can't learn to please them.

  * object / scene recognition: an ImageNet classifier (EfficientNet-Lite2) and a COCO object detector
    (EfficientDet-Lite2). Prompt adherence = does the picture get recognised as what the prompt names?
  * recognisability: how confident the classifier is about anything at all (real photos are recognisable; mush
    isn't). Scored against real photos when calibrated.
  * reference consistency: MobileNet-V3 image-embedding similarity between the picture and its reference.

Model files (Apache-2.0, MediaPipe model zoo) live in the detector folder:
  efficientnet_lite2.tflite, efficientdet_lite2.tflite, mobilenet_v3_large.tflite
They only look at pictures; nothing of theirs goes into C1.
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Optional

import numpy as np
from PIL import Image

# prompt noun -> what the judges would call it (ImageNet class names and COCO labels)
NOUNS: Dict[str, Dict[str, List[str]]] = {
    "car": {"imagenet": ["sports car", "convertible", "cab", "minivan", "jeep", "racer", "limousine", "beach wagon",
                         "car wheel", "grille", "pickup", "police van", "moving van", "Model T", "station wagon"],
            "coco": ["car", "truck"]},
    "truck": {"imagenet": ["pickup", "trailer truck", "tow truck", "garbage truck", "fire engine", "moving van"],
              "coco": ["truck"]},
    "bus": {"imagenet": ["school bus", "trolleybus", "minibus"], "coco": ["bus"]},
    "train": {"imagenet": ["passenger car", "electric locomotive", "steam locomotive", "streetcar", "bullet train"],
              "coco": ["train"]},
    "motorcycle": {"imagenet": ["moped", "motor scooter", "crash helmet"], "coco": ["motorcycle"]},
    "bicycle": {"imagenet": ["mountain bike", "bicycle-built-for-two", "tricycle"], "coco": ["bicycle"]},
    "boat": {"imagenet": ["speedboat", "canoe", "fireboat", "gondola", "lifeboat", "yawl", "catamaran", "trimaran",
                          "schooner", "pirate", "container ship", "liner", "wreck", "paddlewheel"],
             "coco": ["boat"]},
    "ship": {"imagenet": ["container ship", "liner", "pirate", "schooner", "aircraft carrier", "fireboat", "wreck"],
             "coco": ["boat"]},
    "airplane": {"imagenet": ["airliner", "warplane", "airship", "wing"], "coco": ["airplane"]},
    "spaceship": {"imagenet": ["space shuttle", "airship", "missile", "projectile", "airliner"], "coco": ["airplane"]},
    "dog": {"imagenet": ["golden retriever", "Labrador retriever", "beagle", "German shepherd", "pug", "collie",
                         "Siberian husky", "malamute", "boxer", "chihuahua"], "coco": ["dog"]},
    "cat": {"imagenet": ["tabby", "tiger cat", "Persian cat", "Siamese cat", "Egyptian cat"], "coco": ["cat"]},
    "horse": {"imagenet": ["sorrel", "horse cart"], "coco": ["horse"]},
    "bird": {"imagenet": ["goldfinch", "robin", "jay", "magpie", "bald eagle", "kite", "vulture"], "coco": ["bird"]},
    "dragon": {"imagenet": ["Komodo dragon", "African crocodile", "triceratops", "frilled lizard"], "coco": []},
    "monster": {"imagenet": ["triceratops", "African crocodile", "Komodo dragon", "mask"], "coco": []},
    "house": {"imagenet": ["boathouse", "mobile home", "barn", "palace", "monastery", "church", "cinema",
                           "patio", "picket fence", "greenhouse", "thatch", "yurt", "lumbermill"],
              "coco": []},
    "lake": {"imagenet": ["lakeside", "boathouse", "dock", "canoe", "breakwater"], "coco": []},
    "sea": {"imagenet": ["seashore", "sandbar", "promontory", "breakwater", "beacon", "liner", "wreck"], "coco": []},
    "beach": {"imagenet": ["seashore", "sandbar"], "coco": []},
    "mountain": {"imagenet": ["alp", "volcano", "valley", "cliff", "mountain tent"], "coco": []},
    "mountains": {"imagenet": ["alp", "volcano", "valley", "cliff"], "coco": []},
    "river": {"imagenet": ["valley", "lakeside", "dam", "steel arch bridge", "suspension bridge"], "coco": []},
    "forest": {"imagenet": ["valley", "alp", "lakeside"], "coco": []},
    "cathedral": {"imagenet": ["church", "monastery", "palace", "bell cote", "dome", "mosque", "castle", "triumphal arch",
                               "altar", "vault"], "coco": []},
    "castle": {"imagenet": ["castle", "palace", "monastery", "church"], "coco": []},
    "bridge": {"imagenet": ["steel arch bridge", "suspension bridge", "viaduct", "pier"], "coco": []},
    "city": {"imagenet": ["streetcar", "traffic light", "cab", "street sign", "bell cote", "palace", "pier",
                          "steel arch bridge", "suspension bridge", "cinema", "planetarium", "dome"],
             "coco": ["car", "traffic light", "bus"]},
    "street": {"imagenet": ["streetcar", "traffic light", "cab", "street sign", "parking meter", "trolleybus"],
               "coco": ["car", "traffic light", "person"]},
    "billboard": {"imagenet": ["billboard", "street sign", "scoreboard", "web site"], "coco": []},
    "sign": {"imagenet": ["street sign", "billboard", "traffic light"], "coco": ["stop sign"]},
    "clock": {"imagenet": ["wall clock", "analog clock", "digital clock"], "coco": ["clock"]},
    "chair": {"imagenet": ["folding chair", "rocking chair", "barber chair", "throne"], "coco": ["chair"]},
    "table": {"imagenet": ["dining table", "desk"], "coco": ["dining table"]},
    "bottle": {"imagenet": ["beer bottle", "wine bottle", "water bottle", "pop bottle"], "coco": ["bottle"]},
    "cup": {"imagenet": ["coffee mug", "cup", "espresso"], "coco": ["cup"]},
    "apple": {"imagenet": ["Granny Smith"], "coco": ["apple"]},
    "sword": {"imagenet": ["letter opener", "scabbard"], "coco": ["knife"]},
    "guitar": {"imagenet": ["acoustic guitar", "electric guitar"], "coco": []},
    "piano": {"imagenet": ["grand piano", "upright"], "coco": []},
    "umbrella": {"imagenet": ["umbrella"], "coco": ["umbrella"]},
    "flower": {"imagenet": ["daisy", "pot"], "coco": ["potted plant", "vase"]},
    "flowers": {"imagenet": ["daisy", "pot"], "coco": ["potted plant", "vase"]},
    "lighthouse": {"imagenet": ["beacon"], "coco": []},
    "tent": {"imagenet": ["mountain tent"], "coco": []},
    "person": {"imagenet": [], "coco": ["person"]}, "man": {"imagenet": [], "coco": ["person"]},
    "woman": {"imagenet": [], "coco": ["person"]}, "girl": {"imagenet": [], "coco": ["person"]},
    "boy": {"imagenet": [], "coco": ["person"]}, "figure": {"imagenet": [], "coco": ["person"]},
    "warrior": {"imagenet": [], "coco": ["person"]}, "people": {"imagenet": [], "coco": ["person"]},
    "soldier": {"imagenet": ["military uniform"], "coco": ["person"]},
    "hand": {"imagenet": [], "coco": ["person"]}, "hands": {"imagenet": [], "coco": ["person"]},
}


def prompt_targets(prompt: str) -> Dict[str, Dict[str, List[str]]]:
    words = re.findall(r"[a-z]+", (prompt or "").lower())
    return {w: NOUNS[w] for w in dict.fromkeys(words) if w in NOUNS}


class Judges:
    def __init__(self, folder: Optional[str] = None, calibration: Optional[Dict] = None):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python import vision as V
        folder = folder or os.environ.get("CVISION_DETECTOR_DIR", "")
        self.mp = mp
        self.cal = calibration or {}
        self.cls = V.ImageClassifier.create_from_options(V.ImageClassifierOptions(
            base_options=BaseOptions(model_asset_path=os.path.join(folder, "efficientnet_lite2.tflite")),
            max_results=10))
        self.det = V.ObjectDetector.create_from_options(V.ObjectDetectorOptions(
            base_options=BaseOptions(model_asset_path=os.path.join(folder, "efficientdet_lite2.tflite")),
            max_results=10, score_threshold=0.25))
        self.emb = V.ImageEmbedder.create_from_options(V.ImageEmbedderOptions(
            base_options=BaseOptions(model_asset_path=os.path.join(folder, "mobilenet_v3_large.tflite")),
            l2_normalize=True))

    def _mi(self, img: Image.Image, size: int = 256):
        a = np.ascontiguousarray(np.asarray(img.convert("RGB").resize((size, size), Image.BICUBIC)))
        return self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=a)

    def classify(self, img):
        return [(c.category_name, float(c.score)) for c in self.cls.classify(self._mi(img)).classifications[0].categories]

    def detect(self, img):
        return [(d.categories[0].category_name, float(d.categories[0].score)) for d in self.det.detect(self._mi(img)).detections]

    def embed(self, img) -> np.ndarray:
        return np.asarray(self.emb.embed(self._mi(img)).embeddings[0].embedding, np.float32)

    def recognisability(self, img) -> float:
        c = self.classify(img)
        return float(c[0][1]) if c else 0.0

    def judge(self, img: Image.Image, prompt: str = "", reference: Optional[Image.Image] = None) -> Dict:
        cls = self.classify(img)
        dets = self.detect(img)
        out: Dict = {"top_labels": [n for n, _ in cls[:3]], "objects": sorted({n for n, s in dets if s >= 0.3})}
        conf = cls[0][1] if cls else 0.0
        real = self.cal.get("photo_recognisability")
        out["recognisability"] = round(float(np.searchsorted(np.asarray(real), conf) / len(real)) if real else conf, 3)
        tg = prompt_targets(prompt)
        if tg:
            names5 = {n for n, _ in cls[:5]}
            hits = {}
            for w, t in tg.items():
                hits[w] = bool(names5 & set(t["imagenet"])) or any(n in t["coco"] and s >= 0.3 for n, s in dets)
            out["prompt_nouns"] = hits
            out["prompt_hit"] = round(float(np.mean(list(hits.values()))), 3)
        else:
            out["prompt_hit"] = None
        if reference is not None:
            a, b = self.embed(img), self.embed(reference)
            out["reference_similarity"] = round(float(a @ b), 4)
        return out
