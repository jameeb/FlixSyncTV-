"""
CreatorOne Cinematography & Virtual Camera System API.
Plans camera paths and shot instructions from a scene or storyboard, and evaluates them.
Separate module: does not call or change the video model.
"""
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from creatorone_camera.adapters import sacarr_plan, storyboard_to_scene
from creatorone_camera.evaluate import evaluate
from creatorone_camera.planner import plan_scene
from creatorone_camera.profiles import PROFILES, get_profile

router = APIRouter(prefix="/api/camera", tags=["CreatorOne Camera System"])


class SceneRequest(BaseModel):
    scene: Dict[str, Any]
    include_paths: bool = False


class StoryboardRequest(BaseModel):
    storyboard: Dict[str, Any]
    include_paths: bool = False


class SceneGraphRequest(BaseModel):
    scene_graph: Dict[str, Any]
    genre: Optional[str] = None
    max_attempts: int = Field(default=3, ge=1, le=5)


def _result(plan, include_paths):
    rep = evaluate(plan)
    return {"plan": plan.to_dict(include_paths=include_paths),
            "evaluation": {"passed": rep["passed"], "total": rep["total"], "all_pass": rep["all_pass"],
                           "magnus_review": rep["magnus_review"],
                           "failures": {k: v["failures"] for k, v in rep["checks"].items() if not v["pass"]}}}


@router.get("/profiles")
async def profiles():
    return {k: {"name": p.name, "style": p.style, "guide_rules": p.guide_rules()} for k, p in PROFILES.items()}


@router.post("/plan")
async def plan(req: SceneRequest):
    try:
        get_profile(req.scene.get("genre", "drama"))
        return _result(plan_scene(req.scene), req.include_paths)
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/storyboard")
async def storyboard(req: StoryboardRequest):
    try:
        return _result(plan_scene(storyboard_to_scene(req.storyboard)), req.include_paths)
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/sacarr")
async def sacarr(req: SceneGraphRequest):
    try:
        out = sacarr_plan(req.scene_graph, req.genre, req.max_attempts)
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    out.pop("plan")
    return out
