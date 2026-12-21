"""CLI.
  python3 -m creatorone_camera plan scene.json --out DIR [--no-render]      plan + evaluate + write the package
  python3 -m creatorone_camera storyboard board.json --out DIR             storyboard (ViMax / VideoAgent) -> package
  python3 -m creatorone_camera evaluate scene.json                         print the evaluation only
  python3 -m creatorone_camera profiles                                    list directing profiles
"""
import argparse
import json
import sys

from .adapters import storyboard_to_scene, write_package
from .evaluate import evaluate
from .planner import plan_scene
from .profiles import PROFILES


def main(argv=None):
    ap = argparse.ArgumentParser(prog="creatorone_camera")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("plan", "storyboard", "evaluate"):
        s = sub.add_parser(c)
        s.add_argument("file")
        if c != "evaluate":
            s.add_argument("--out", required=True)
            s.add_argument("--no-render", action="store_true")
            s.add_argument("--size", default="320x180")
    sub.add_parser("profiles")
    a = ap.parse_args(argv)
    if a.cmd == "profiles":
        for k, p in PROFILES.items():
            print(f"{k:20s} {p.style:12s} {p.name}")
        return 0
    data = json.load(open(a.file))
    scene = storyboard_to_scene(data) if a.cmd == "storyboard" else data
    plan = plan_scene(scene)
    if a.cmd == "evaluate":
        r = evaluate(plan)
        print(json.dumps({"passed": f"{r['passed']}/{r['total']}", "magnus_review": r["magnus_review"],
                          "failures": {k: v["failures"] for k, v in r["checks"].items() if not v["pass"]}}, indent=1))
        return 0 if r["all_pass"] else 1
    w, h = (int(x) for x in a.size.split("x"))
    info = write_package(plan, a.out, render=not a.no_render, width=w, height=h)
    print(json.dumps(info, indent=1))
    return 0 if info["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
