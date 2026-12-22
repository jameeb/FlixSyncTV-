"""
The story, show, storyboard and enhancement tools run on CreatorOne's own nodes, without the hosted Emergent package.
Uses a stand-in language model server (it answers fixed text), so this proves the connection, not the writing.
Run:  python tests/test_self_hosted_ai.py
"""
import asyncio, json, os, sys, threading, types
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MONGO_URL", "mongodb://127.0.0.1:1"); os.environ.setdefault("DB_NAME", "t")
class Block:                                                         # the package must not be needed, even where it is installed
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] == "emergentintegrations": raise ModuleNotFoundError("blocked", name="emergentintegrations")
sys.meta_path.insert(0, Block())
class Coll:
    def __getattr__(self, n):
        async def f(*a, **k): return None
        return f
class DB(dict):
    def __getitem__(self, k): return Coll()
    __getattr__ = __getitem__
sys.modules["db"] = types.SimpleNamespace(db=DB())
SEEN = []
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _s(self, d): b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self._s({"data": [{"id": "local-model"}]})
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); SEEN.append(d); self._s({"choices": [{"message": {"content": "INT. HARBOR - NIGHT"}}]})
srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
results = []
def check(name, ok, detail=""):
    results.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {detail}"), flush=True)
from fastapi import FastAPI
from fastapi.testclient import TestClient
from routes import sacarr_routes, reality_show_routes, pictureboardus_routes, enhancement_routes
from services import motion_engine
app = FastAPI(); [app.include_router(m.router) for m in (sacarr_routes, reality_show_routes, pictureboardus_routes, enhancement_routes)]
c = TestClient(app)
CALLS = {"generate-script": {"concept": "a storm"}, "scene-breakdown": {"script_text": "x"}, "dialogue-suggestions": {"scene_context": "x", "characters": ["A", "B"]},
         "character-development": {"character_name": "A"}, "plot-analysis": {"plot_summary": "x"}, "optimize": {"content": "x"}}
for k in ("SCRIPT_INTEL_ENDPOINT", "SD_WEBUI_ENDPOINT"): os.environ.pop(k, None)
r = c.post("/api/sacarr/generate-script", json=CALLS["generate-script"]).json(); check("story tools: with no model attached the answer says what is needed", r["success"] is False and "Script Intelligence node" in r["error"], r)
os.environ["SCRIPT_INTEL_ENDPOINT"] = "http://127.0.0.1:%d" % srv.server_port
for k, body in CALLS.items():
    n = len(SEEN); r = c.post("/api/sacarr/" + k, json=body).json(); check(f"story tools: {k} uses the site's own model", r.get("success") is True and len(SEEN) == n + 1 and "HARBOR" in json.dumps(r), r)
check("show tools: same model", asyncio.run(reality_show_routes.call_llm("x")).startswith("INT."))
check("storyboard page loads", c.get("/api/storyboard/info").status_code == 200)
r = c.post("/api/storyboard/breakdown", json={"scene_title": "T", "scene_text": "A woman runs to the harbor.", "art_style": "x", "resolution": "1920x1080"}); check("storyboard breakdown answers without the hosted service", r.status_code == 200 and r.json()["frame_count"] == 4, r.text[:200])
check("enhancement page loads", c.get("/api/enhance/info").status_code == 200 and c.get("/api/enhance/resolutions").status_code == 200)
r = c.post("/api/enhance/process", json={"source_url": "data:image/png;base64,AAAA"}).json(); check("enhancement says it could not enhance instead of pretending", r["status"] == "fallback" and any("Image Engine node" in n for n in r["notes"]), r)
print(f"\n{sum(results)}/{len(results)} passed"); sys.exit(0 if all(results) else 1)
