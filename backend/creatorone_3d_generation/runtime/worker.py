"""Child process that runs one job: python -m creatorone_3d_generation.runtime.worker <job folder>"""
import json
import os
import sys
import traceback


def main(work: str) -> int:
    spec = json.load(open(os.path.join(work, "spec.json")))
    prog = os.path.join(work, "progress.json")

    def progress(value, message=""):
        tmp = prog + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"progress": round(float(value), 3), "message": message}, f)
        os.replace(tmp, prog)

    from creatorone_3d_generation.runtime.adapters import local_adapters
    adapters = {a.id: a for a in local_adapters()}
    try:
        a = adapters[spec["provider"]]
        res = a.run(spec, work, progress, lambda: False)
        out = {"artifacts": res.get("artifacts", []), "metadata": res.get("metadata", {})}
        rc = 0
    except Exception as e:  # the message goes back to the person; the trace stays in worker.log
        traceback.print_exc()
        out, rc = {"error": str(e) or e.__class__.__name__}, 1
    with open(os.path.join(work, "result.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
