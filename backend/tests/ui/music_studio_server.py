# Browser check of the Music Studio page: build the site with REACT_APP_BACKEND_URL=http://127.0.0.1:8765 into /dev/shm/fe/build,
# run  uvicorn music_studio_server:app --port 8765  (signed-in test user, real music routes), then python3 music_studio_browser.py
import os, sys
sys.path.insert(0, "/home/claude/agnes_work/backend")
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from ecosystem.common import current_user
from routes import music_routes as M
app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:8765"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
USER = {"id": "ui-test", "email": "jamee@test", "role": "creator", "name": "Jamee"}
app.dependency_overrides[current_user] = lambda: USER
@app.get("/api/auth/csrf")
def csrf(): return {"csrf_token": "t"}
@app.get("/api/auth/me")
def me(): return USER
app.include_router(M.router)
B = "/dev/shm/fe/build"
@app.get("/{path:path}")
def spa(path: str):
    p = os.path.join(B, path)
    return FileResponse(p if path and os.path.isfile(p) else os.path.join(B, "index.html"))
