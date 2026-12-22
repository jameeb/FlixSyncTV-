"""Start FastSD CPU's own REST API (backend/api/web.py) without importing its desktop or Gradio UIs.

`python src/app.py --api` also works, but app.py imports the Gradio image-variation UI at the top, so it needs
gradio installed. This launcher imports only the API server. Run from FastSD CPU's src/ folder:
    python src/fastsd_api.py --port 8000
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(os.path.dirname(HERE))

from backend.api.web import start_web_server  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("FASTSD_PORT", "8000")))
    start_web_server(ap.parse_args().port)
