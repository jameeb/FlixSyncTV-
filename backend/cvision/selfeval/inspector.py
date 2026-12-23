"""CVision inspector: looks at one generated picture and says what's good and what's wrong with it.

Three kinds of evidence, all CreatorOne's own:
  1. pixel measurements (analyzers.py), scored as percentiles against real pictures (calibration.py)
  2. C1-Critic, our realism critic, with a map of the regions that look generated (critic.py)
  3. C1 itself reading the picture: does it show the prompt, which words are missing, which style it is,
     does it match a reference / locked character (understanding.py)
plus 4. optional anatomy detectors (detectors.py) for faces, hands and bodies when their model files are installed.

Each of Jamee's 14 inspection areas gets a score 0-1, or "not measured" with the reason. Nothing is reported as
measured when it wasn't. The verdict is pass / needs_fix / fail / uncertain.
"""
from __future__ import annotations

import json
import math
import os
from typing import Dict, List, Optional

import numpy as np
from PIL import Image

from . import analyzers
from .analyzers import Defect
from .calibration import DIRECTION, score_feature

INSPECTOR_VERSION = "cvision-inspector-2"

# inspection areas -> features that feed them (scored by percentile vs real pictures)
CATEGORY_FEATURES = {
    "texture_detail": ["sharpness_lapvar", "hf_energy", "flat_tile_share", "local_detail_median", "noise_sigma"],
    "lighting_shadows": ["clip_highlights", "clip_shadows", "tonal_entropy", "rms_contrast", "light_coherence",
                         "shadow_share"],
    "reflections_materials": ["specular_blobs", "flat_tile_share", "mf_energy"],
    "color_accuracy": ["cast_strength", "sat_extreme_share", "sat_mean"],
    "camera_composition": ["subject_to_thirds", "subject_at_border", "near_level_tilt_deg", "saliency_spread"],
    "depth_perspective": ["vanishing_spread", "depth_sharpness_range"],
    "environment_detail": ["background_edge_density", "edge_density"],
    "artifacts": ["grid_peak_ratio", "banding", "blotch_tiles", "blotch_max", "repetition_peak"],
    "object_geometry": ["critic_worst_patch"],
    "cinematic_realism": ["critic_realism"],
}
ALL_CATEGORIES = ["facial_anatomy_identity", "body_proportions", "hands_limbs", "object_geometry",
                  "environment_detail", "lighting_shadows", "reflections_materials", "texture_detail",
                  "camera_composition", "depth_perspective", "cinematic_realism", "color_accuracy",
                  "prompt_accuracy", "character_consistency", "artifacts", "style_match",
                  "photorealism", "cinematic_lighting", "anime_quality"]
DEFAULT_WEIGHTS = {c: 1.0 for c in ALL_CATEGORIES}
DEFAULT_WEIGHTS.update({"prompt_accuracy": 1.5, "artifacts": 1.5, "cinematic_realism": 1.3,
                        "character_consistency": 1.5, "facial_anatomy_identity": 1.3, "hands_limbs": 1.3})

DEFECT_FEATURE = {"overexposed": "clip_highlights", "crushed_shadows": "clip_shadows",
                  "oversaturated": "sat_extreme_share", "subject_cut_off": "subject_at_border",
                  "grid_pattern": "grid_peak_ratio", "artifact_blotch": "blotch_max"}

PLAIN = {
    "sharpness_lapvar": "sharpness", "hf_energy": "fine detail", "flat_tile_share": "waxy / plastic smooth areas",
    "local_detail_median": "surface texture", "noise_sigma": "grain / noise", "clip_highlights": "blown highlights",
    "clip_shadows": "crushed blacks", "tonal_entropy": "tonal range", "rms_contrast": "contrast",
    "light_coherence": "light coming from one consistent direction", "shadow_share": "shadow amount",
    "specular_blobs": "highlights on shiny surfaces", "mf_energy": "mid-size detail", "cast_strength": "colour cast",
    "sat_extreme_share": "oversaturation", "sat_mean": "colour saturation", "subject_to_thirds": "subject placement",
    "subject_at_border": "subject cut by the frame edge", "near_level_tilt_deg": "tilted horizon or verticals",
    "saliency_spread": "how focused the subject is", "vanishing_spread": "lines agreeing on a perspective",
    "depth_sharpness_range": "depth (near/far sharpness change)", "background_edge_density": "background detail",
    "edge_density": "overall detail", "grid_peak_ratio": "grid pattern", "banding": "colour banding",
    "blotch_tiles": "smeared patches", "blotch_max": "worst smeared patch", "repetition_peak": "repeated texture",
    "critic_realism": "looks real overall (C1-Critic)", "critic_worst_patch": "worst-looking region (C1-Critic)",
}


class Inspector:
    def __init__(self, calibration: Optional[Dict] = None, critic=None, eye=None, detectors=None,
                 weights: Optional[Dict[str, float]] = None, quality_cal: Optional[Dict] = None):
        self.cal = calibration or {"features": {}}
        self.qcal = quality_cal
        self.critic = critic
        self.eye = eye
        self.detectors = detectors
        self.weights = dict(DEFAULT_WEIGHTS, **(weights or {}))

    @classmethod
    def from_dir(cls, folder: str, model=None, weights=None) -> "Inspector":
        """folder holds calibration.json and critic.pt (made by the selfeval CLI)."""
        cal = json.load(open(os.path.join(folder, "calibration.json"))) if os.path.exists(
            os.path.join(folder, "calibration.json")) else None
        critic = None
        if os.path.exists(os.path.join(folder, "critic.pt")):
            from .critic import C1Critic
            critic = C1Critic.load(os.path.join(folder, "critic.pt"))
        eye = None
        if model is not None:
            from .understanding import C1Eye
            eye = C1Eye(model)
        qp = os.path.join(folder, "quality_calibration.json")
        qcal = json.load(open(qp)) if os.path.exists(qp) else None
        from .detectors import load_detectors
        return cls(cal, critic, eye, load_detectors(qcal), weights, qcal)

    # ---------------------------------------------------------------------------------------------------------
    def _score(self, name: str, value: float) -> Optional[float]:
        real = self.cal.get("features", {}).get(name)
        if not real:
            return None
        return score_feature(value, real, DIRECTION.get(name, "two"))

    def inspect(self, img: Image.Image, prompt: str = "", style: Optional[str] = None,
                reference: Optional[Image.Image] = None, words: bool = True, model=None,
                styles: bool = True) -> Dict:
        m = analyzers.measure_all(img, prompt)
        feats = dict(m.features)
        kinds = dict(m.kinds)
        defects: List[Defect] = list(m.defects)
        cats: Dict[str, Dict] = {}

        # C1-Critic (judged after the C1-AE round trip, like its training)
        if self.critic is not None:
            pic = img
            if model is not None:
                from .critic import roundtrip
                pic = roundtrip(model, [img])[0]
            j = self.critic.judge([pic])
            pmap = j["map"][0]
            feats["critic_realism"] = float(j["realism"][0])
            feats["critic_worst_patch"] = float(np.sort(pmap.ravel())[:6].mean())
            kinds["critic_realism"] = kinds["critic_worst_patch"] = "learned"
            real_worst = self.cal.get("features", {}).get("critic_worst_patch")
            thr = float(np.percentile(real_worst, 5)) if real_worst else 0.2
            gh, gw = pmap.shape
            hot = np.argwhere(pmap < thr)
            for (i, jx) in hot[np.argsort(pmap[pmap < thr])][:4]:
                defects.append(Defect("looks_generated", "object_geometry", float(min(1, (thr - pmap[i, jx]) / max(thr, 1e-3) + 0.3)),
                                      "C1-Critic: this region looks generated (shapes or objects falling apart)",
                                      (jx / gw, i / gh, (jx + 1) / gw, (i + 1) / gh)))
            self._critic_map = pmap
            self._critic_embedding = j["embedding"][0]

        # percentile scores per feature and per category
        fscores = {k: self._score(k, v) for k, v in feats.items() if k in DIRECTION}
        # fixed-threshold defects from the analyzers are kept only when the picture is also unusual against real
        # pictures on the matching measure (real photos have blown skies and dark corners too)
        if self.cal.get("features"):
            kept = []
            for d in defects:
                f = DEFECT_FEATURE.get(d.kind)
                sc = fscores.get(f) if f else None
                if f and sc is not None and not math.isnan(sc):
                    if sc >= 0.10:
                        continue
                    d.severity = float(min(1.0, d.severity * (1 - 0.5 * sc / 0.10)))
                kept.append(d)
            defects = kept
        for cat, fl in CATEGORY_FEATURES.items():
            got = {f: fscores[f] for f in fl if fscores.get(f) is not None and not math.isnan(fscores[f])}
            if not got:
                reason = ("no calibration yet" if not self.cal.get("features") else
                          "C1-Critic not loaded" if cat in ("object_geometry", "cinematic_realism") else
                          "nothing to measure in this picture")
                cats[cat] = {"score": None, "measured": False, "reason": reason}
                continue
            worst = min(got, key=got.get)
            score = 0.6 * float(np.mean(list(got.values()))) + 0.4 * got[worst]
            cats[cat] = {"score": round(score, 3), "measured": True,
                         "kind": "learned" if cat in ("object_geometry", "cinematic_realism") else (
                             "heuristic" if all(kinds.get(f) == "heuristic" for f in got) else "measured"),
                         "features": {f: round(v, 3) for f, v in got.items()},
                         "weakest": PLAIN.get(worst, worst)}
            for f, v in got.items():
                if v < 0.04:
                    defects.append(Defect(f"unusual_{f}", cat, 0.5 + 0.5 * (0.04 - v) / 0.04,
                                          f"{PLAIN.get(f, f)} is outside what real pictures show "
                                          f"(worse than {100 - v * 100:.0f}% of real images)"))
        # colour asked for in the prompt
        if "prompt_colour_share" in feats and cats.get("color_accuracy", {}).get("measured"):
            pc = min(1.0, feats["prompt_colour_share"] / 0.08)
            c = cats["color_accuracy"]
            c["score"] = round(0.5 * c["score"] + 0.5 * pc, 3)
            c["features"]["prompt_colours"] = round(pc, 3)

        # phase-2 areas (quality.py): photorealism, cinematic lighting, anime quality, plus pixel geometry and
        # fine texture folded into object_geometry / texture_detail. Scored against real pictures of that kind.
        if self.qcal:
            from . import quality as Q
            qf = Q.measure(img)
            feats.update({"q_" + k: v for k, v in qf.items()})
            wanted = applicable_areas(prompt, style)
            qa = Q.area_scores(qf, self.qcal)
            for area in ("photorealism", "cinematic_lighting", "anime_quality"):
                if area in wanted and qa[area].get("measured"):
                    sc = qa[area]
                    if area == "photorealism" and feats.get("critic_realism") is not None:
                        cr = self._score("critic_realism", feats["critic_realism"])
                        if cr is not None and not math.isnan(cr):
                            sc = dict(sc, score=round(0.5 * sc["score"] + 0.5 * cr, 3), critic=round(cr, 3))
                    cats[area] = sc
                    if sc["score"] < 0.12:
                        defects.append(Defect(f"weak_{area}", area, 0.55,
                                              f"{area.replace('_', ' ')} is far from real pictures "
                                              f"(weakest: {sc['weakest']})"))
                elif area not in wanted:
                    cats[area] = {"score": None, "measured": False, "reason": "not this kind of picture"}
            for src, dst in (("object_geometry_px", "object_geometry"), ("fine_texture", "texture_detail")):
                if qa[src].get("measured") and cats.get(dst, {}).get("measured"):
                    d = cats[dst]
                    d["score"] = round(0.5 * d["score"] + 0.5 * qa[src]["score"], 3)
                    d["features"].update({"px_" + k: v for k, v in qa[src]["features"].items()})
                elif qa[src].get("measured"):
                    cats[dst] = dict(qa[src])

        # C1 reading the picture
        if self.eye is not None and prompt:
            pr = self.eye.prompt_report(img, prompt, style, words=words)
            gain = pr["prompt_gain"]
            cal_g = self.cal.get("prompt", {}).get("gains")
            gs = score_feature(gain, sorted(cal_g), "higher") if cal_g else float(min(1, max(0, gain / 0.15)))
            cats["prompt_accuracy"] = {"score": round(0.5 * pr["prompt_rank"] + 0.5 * gs, 3), "measured": True,
                                       "kind": "learned", "prompt_rank": round(pr["prompt_rank"], 3),
                                       "prompt_gain": round(gain, 4), "words": pr["words"],
                                       "unknown_words": pr["unknown_words"]}
            for w in pr["words"]:
                if w["known"] and w["effect"] < 0.002:
                    defects.append(Defect("missing_from_image", "prompt_accuracy", 0.5,
                                          f"'{w['word']}' from the prompt doesn't show in the picture"))
            if pr["unknown_words"]:
                defects.append(Defect("words_model_does_not_know", "prompt_accuracy", 0.3,
                                      "C1 has never seen these words in training: " + ", ".join(pr["unknown_words"])))
            if styles and style and style != "any":
                st = self.eye.style_report(img, prompt, style)
                if "wanted_rank" in st:
                    cats["style_match"] = {"score": round(st["wanted_rank"], 3), "measured": True, "kind": "learned",
                                           "looks_like": st["top3"]}
        elif prompt:
            cats["prompt_accuracy"] = {"score": None, "measured": False, "reason": "C1 model not loaded"}
        if reference is not None and self.eye is not None:
            rr = self.eye.reference_report(img, reference, prompt, style)
            sim = rr["latent_similarity"]
            emb_sim = None
            if self.critic is not None:
                e2 = self.critic.judge([reference])["embedding"][0]
                emb_sim = float(np.dot(self._critic_embedding, e2))
            score = 0.5 * max(0.0, sim) + 0.5 * (max(0.0, emb_sim) if emb_sim is not None else max(0.0, sim))
            score = 0.8 * score + 0.2 * float(min(1, max(0, rr["reference_gain"] / 0.1 + 0.5)))
            cats["character_consistency"] = {"score": round(score, 3), "measured": True, "kind": "learned",
                                             "latent_similarity": round(sim, 3),
                                             "critic_embedding_similarity": None if emb_sim is None else round(emb_sim, 3),
                                             "reference_gain": round(rr["reference_gain"], 4)}
            if score < 0.45:
                defects.append(Defect("identity_drift", "character_consistency", 0.7,
                                      "the picture drifts away from the approved reference / character"))
        else:
            cats["character_consistency"] = {"score": None, "measured": False,
                                             "reason": "no reference or locked character for this picture"}

        # anatomy
        an = self.detectors.inspect(img, reference=reference, prompt=prompt) if self.detectors else None
        anatomy_raw = (an or {}).pop("_raw", None)
        for cat in ("facial_anatomy_identity", "body_proportions", "hands_limbs"):
            if an and cat in an:
                cats[cat] = an[cat]
                defects += [Defect(**{k: v for k, v in d.items() if k in ("kind", "category", "severity", "note", "box")})
                            for d in an[cat].pop("defects", [])]
            else:
                cats[cat] = {"score": None, "measured": False,
                             "reason": (an or {}).get("_reason", "no face / hand / pose detector installed "
                                                                 "(see detectors.py); not measured")}

        cats = {c: cats.get(c, {"score": None, "measured": False, "reason": "not applicable"}) for c in ALL_CATEGORIES}
        measured = {c: v["score"] for c, v in cats.items() if v.get("measured") and v.get("score") is not None}
        wsum = sum(self.weights.get(c, 1) for c in measured) or 1
        overall = sum(v * self.weights.get(c, 1) for c, v in measured.items()) / wsum if measured else None
        defects = sorted(defects, key=lambda d: -d.severity)
        severe = [d for d in defects if d.severity >= 0.75]
        # verdict against real pictures: pass = scores like a typical real picture (calibration.json "real_overall",
        # the inspector run on real pictures); fail = below almost every real picture
        real_overall = self.cal.get("real_overall")
        pct = score_feature(overall, real_overall, "higher") if (real_overall and overall is not None) else None
        if overall is None or len(measured) < 4:
            verdict = "uncertain"
        elif pct is not None:
            if pct >= 0.25 and len(severe) <= 1:
                verdict = "pass"
            elif pct < 0.03 or len(severe) >= 4:
                verdict = "fail"
            else:
                verdict = "needs_fix"
        elif overall >= 0.5 and not severe:
            verdict = "pass"
        elif overall < 0.25 or len(severe) >= 3:
            verdict = "fail"
        else:
            verdict = "needs_fix"
        return {"inspector": INSPECTOR_VERSION, "overall": None if overall is None else round(float(overall), 4),
                "real_percentile": None if pct is None else round(float(pct), 3),
                "verdict": verdict, "categories": cats, "defects": [d.to_dict() for d in defects[:24]],
                "features": {k: round(float(v), 5) for k, v in feats.items()},
                "measured_categories": len(measured), "unmeasured": [c for c in cats if not cats[c].get("measured")],
                "anatomy": anatomy_raw}

    def critic_mask(self, size, threshold: Optional[float] = None) -> Optional[Image.Image]:
        """Mask (white = repaint) of the regions C1-Critic flagged in the last inspect() call."""
        pm = getattr(self, "_critic_map", None)
        if pm is None:
            return None
        real_worst = self.cal.get("features", {}).get("critic_worst_patch")
        thr = threshold if threshold is not None else (float(np.percentile(real_worst, 5)) if real_worst else 0.2)
        m = (pm < thr).astype(np.uint8) * 255
        if not m.any():
            return None
        return Image.fromarray(m).resize(size, Image.NEAREST)


PHOTO_STYLES = {"photograph", "cinematic", "360_view", "billboard", "kaiju"}
ANIME_STYLES = {"anime", "manga"}


def applicable_areas(prompt: str, style: Optional[str]) -> set:
    """Which of the style-specific areas apply to this request."""
    p = (prompt or "").lower()
    s = (style or "").lower()
    out = set()
    if s in ANIME_STYLES or "anime" in p or "manga" in p:
        out.add("anime_quality")
    elif s in PHOTO_STYLES or any(w in p for w in ("photo", "photograph", "film still", "cinematic", "realistic")):
        out.add("photorealism")
    if s == "cinematic" or any(w in p for w in ("cinematic", "film still", "movie still")):
        out.add("cinematic_lighting")
    return out


def feature_vector(report: Dict) -> np.ndarray:
    """Fixed-order numbers from a report, for the reward model."""
    cats = report["categories"]
    v = [cats[c]["score"] if cats[c].get("score") is not None else 0.5 for c in ALL_CATEGORIES]
    v += [1.0 if cats[c].get("score") is not None else 0.0 for c in ALL_CATEGORIES]
    sev = [d["severity"] for d in report["defects"]]
    v += [len(sev) / 10, max(sev) if sev else 0.0, sum(sev) / 10]
    return np.asarray(v, np.float32)
