"""VISTA's side: send a Request, get the checked reply back. The model runs in its own process."""
import json
import os
import subprocess
import sys
import tempfile

from .contract import ContractError, Request, check_reply


def generate(request, timeout=None):
    req = request if isinstance(request, Request) else Request.from_dict(dict(request))
    req.check()
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, "request.json"), os.path.join(d, "reply.json"); json.dump(req.to_dict(), open(a, "w"))
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        p = subprocess.run([sys.executable, "-m", "creatorone_model.worker", a, b], cwd=here, capture_output=True, text=True, timeout=timeout)
        if not os.path.isfile(b): return {"status": "error", "error": "the model process stopped without a reply (exit %s): %s" % (p.returncode, (p.stderr or "")[-800:]), "version": req.version}
        r = json.load(open(b))
    if r.get("status") == "ok": check_reply(r)
    return r
