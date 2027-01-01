"""Which product this deployment is. FLIXSYNC_PRODUCT = studios | viewer | all (default all = today's behaviour).

  studios  CreatorOne Studios API: production tools, generation, post-production, publishing out. No viewer catalog,
           no viewer billing, no live TV.
  viewer   FlixSyncTV API: catalog, playback, profiles, live TV, billing, ingest + review of published packages.
           No production tools.
  all      both, as one process (development and the current single-box setup).

Each product runs with its own database (DB_NAME) and its own web app build. The only link between a studios
deployment and a viewer deployment is the signed publishing hand-off (ecosystem/signing.py).
"""
from __future__ import annotations

import os

STUDIOS_ROUTERS = {
    "routes.blender_routes", "routes.camera_system_routes", "routes.casting_routes", "routes.avatar_cast_routes",
    "routes.cinemacast_routes", "routes.cinematic_brain_routes", "routes.cinematography_routes",
    "routes.creatorone_routes", "routes.creatorone_v4_routes", "routes.crowd_routes", "routes.director_routes",
    "routes.easyedit_routes", "routes.editing_fusion_routes", "routes.enhancement_routes",
    "routes.evolution_memory_routes", "routes.export_routes", "routes.fusion_routes", "routes.gpu_rotation_routes",
    "routes.heartmula_routes", "routes.image_fusion_routes", "routes.longform_routes", "routes.magahuman_routes",
    "routes.media_routes", "routes.minimax_routes", "routes.music_routes", "routes.motion_engine_routes", "routes.movie_mode_routes",
    "routes.omnianime_routes", "routes.omnirender_routes", "routes.onboarding_routes", "routes.orchestrator_routes",
    "routes.panelverse_routes", "routes.pictureboardus_routes", "routes.pictureme_routes", "routes.pipeline_routes",
    "routes.reality_show_routes", "routes.sacarr_routes", "routes.sacarr_orchestration_routes",
    "routes.script_intel_routes", "routes.studio_project_routes", "routes.subtitle_routes", "routes.upload_routes",
    "routes.video_gen_routes", "routes.workflow_routes", "routes.creator_subscription_routes",
    "routes.monetization_routes", "routes.storage_routes", "ecosystem.routes_studios",
}
VIEWER_ROUTERS = {
    "routes.cineverse_routes", "routes.content_aggregator_routes", "routes.flixsync_content_routes",
    "routes.iptv_routes", "routes.live_routes", "routes.live_sports_routes", "routes.panelverse_library_routes",
    "routes.passcode_protection_routes", "routes.premium_channels_routes", "routes.profile_routes",
    "routes.sportsstream_routes", "routes.stream_proxy_routes", "routes.stream_session_routes",
    "routes.stremio_routes", "routes.stremio_local_routes", "routes.stripe_routes", "routes.subscription_plans_routes",
    "routes.upcoming_routes", "routes.vod_media_routes", "routes.billing_integrity_routes", "routes.awards_routes",
    "routes.moderation_routes", "ecosystem.routes_viewer",
}
SHARED_ROUTERS = {"routes.content_policy_routes", "routes.content_policy_text_routes", "routes.unified_security_routes"}

# paths inside server.py's own api_router that belong to one product
STUDIOS_ONLY_PREFIXES = ("/api/creator/",)
VIEWER_ONLY_PREFIXES = ("/api/vod/", "/api/billing/")


def product() -> str:
    p = os.environ.get("FLIXSYNC_PRODUCT", "all").strip().lower()
    return p if p in ("studios", "viewer", "all") else "all"


def allows(module: str) -> bool:
    p = product()
    if p == "all" or module in SHARED_ROUTERS:
        return True
    if p == "studios":
        return module in STUDIOS_ROUTERS
    return module in VIEWER_ROUTERS


def blocked_path(path: str) -> bool:
    p = product()
    if p == "viewer":
        return path.startswith(STUDIOS_ONLY_PREFIXES)
    if p == "studios":
        return path.startswith(VIEWER_ONLY_PREFIXES)
    return False


def describe() -> dict:
    p = product()
    return {"product": p, "name": {"studios": "CreatorOne Studios", "viewer": "FlixSyncTV",
                                   "all": "FlixSyncTV + CreatorOne Studios (combined)"}[p]}
