"""Extract the Master Cinematography Guide data from FlixSyncTV's cinematography_service.py
(AST literal eval, no import) and merge the July 2026 MCG text supplement. Writes mcg_guide.json."""
import ast, json, sys, hashlib
src_path, out_path = sys.argv[1], sys.argv[2]
src = open(src_path).read()
tree = ast.parse(src)
want = {"LENS_MEANINGS", "CAMERA_MOVES", "GENRE_CINEMATOGRAPHY", "ANIME_CINEMATOGRAPHY", "STORYBOARD_RULES"}
data = {}
for node in tree.body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], "id", None) in want:
        data[node.targets[0].id] = ast.literal_eval(node.value)
assert set(data) == want, set(data) ^ want
# Supplement: lines from the MCG constant in the Jul 17 2026 "Make something" chat that the repo module lacks.
data["SUPPLEMENT"] = {
    "source": "MCG text constant, claude.ai chat 'Make something' (2026-07-17), turn 15",
    "hybrid_aerials": {"moves": ["slow_pull_back"], "lens": "24mm",
                        "rules": ["Aerials for geography ONLY", "Never fight from the sky", "Always return to ground POV"]},
    "hybrid_storyboard": ["Hold frames longer than normal anime", "Pose -> pause -> impact",
                           "Let buildings frame characters", "Scale from foreground objects"],
    "director_rules": {"do": ["Keep movement motivated", "Match lens to emotion not trend", "Fewer cuts = more weight"],
                        "dont": ["Overusing aerials kills scale", "Wide CGI shots without ground POV feel fake"]},
    "anime_rules": {"do": ["Hold poses longer than reality", "Silence before impact", "Foreground = scale",
                            "Camera reacts AFTER hits"],
                     "dont": ["Constant motion = no weight", "Overusing wide lenses kills emotion"]},
    "impact_shake_frames": [2, 3],
    "quick_pick": {"action_kaiju": "24-35mm + tracking", "drama_emotion": "85mm slow push-in",
                    "horror": "18mm or long telephoto", "martial_arts": "35-50mm clarity", "epic_fantasy": "crane + wides"},
}
data["_meta"] = {"source_file": "FlixSyncTV backend/services/cinematography_service.py",
                 "source_sha256": hashlib.sha256(src.encode()).hexdigest()}
json.dump(data, open(out_path, "w"), indent=1, ensure_ascii=False)
print("ok", {k: len(v) for k, v in data.items()})
