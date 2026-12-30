"""Default-deny for changes: every POST/PUT/PATCH/DELETE route needs a signed-in session.

Applied once to the finished app (`apply(app)` at the end of server.py). For each route that
changes data and has no permission check of its own, this inserts one:

* PUBLIC  - meant to be called without a session; each one proves itself another way
            (signature, worker token, owner key) or is a sign-in step. Reviewed by hand.
* ADMIN   - only accounts with role "admin".
* anything else - any signed-in account (viewer, creator or admin).

Routes that already check permissions (a dependency whose name says so) are left alone, so
owner and creator rules written in the routes keep working exactly as before. Reading routes
(GET) are not touched. A new route added later without a check is caught automatically, and
tests/test_route_policy.py fails if a change route is ever left unguarded.
"""
from __future__ import annotations

import logging

from fastapi import HTTPException, Request
from fastapi.params import Depends as DependsParam

log = logging.getLogger("route_policy")

UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}

# Names of dependencies that already decide who may call a route.
GUARD_WORDS = ("current", "admin", "auth", "require", "machine", "owner")

PUBLIC = {
    # signing in (CSRF and throttling are handled inside)
    "/api/auth/login", "/api/auth/register", "/api/auth/refresh", "/api/auth/logout",
    # proven by a signature or token checked inside the route
    "/api/payments/webhook/stripe",            # Stripe signature
    "/api/distribution/ingest",                # CreatorOne HMAC signature
    "/api/export/jobs/{job_id}/complete",      # export worker token
    "/api/export/jobs/{job_id}/fail",          # export worker token
    "/api/export/worker/finished",             # export worker token
    "/api/monetization/owner/verify",          # owner email + access key
    "/api/monetization/owner/configure-revenue-share",  # owner key header
    "/api/avatar-cast/{path}",                 # X-Cast-Token roles checked in services/avatar_cast
    # catalogue search (reads only; POST because of the request body)
    "/api/flixsync/search",
}

ADMIN = {
    "/api/director/nodes/{stage_id}",          # points a pipeline stage at a server address (site-wide setting)
    "/api/awards/admin/update-boosts", "/api/awards/content/{content_id}/assign",
    "/api/content-aggregator/refresh-cache", "/api/iptv/refresh", "/api/premium-channels/revalidate",
    "/api/stremio/sync", "/api/stremio-local/sync",
    "/api/minimax/update-model", "/api/minimax/check-updates",
    "/api/upcoming/admin/create", "/api/videogen/queue/cleanup", "/api/orchestrator/runs",
    "/api/workflow/{workflow_id}/admin-review", "/api/security/alerts",
    "/api/evolution/reset",
}


def _db():
    from db import get_db
    return get_db()


async def _user(request: Request) -> dict:
    from security import session_auth as sa
    uid, _ = await sa.resolve_user_id(_db(), request)
    user = await _db().users.find_one({"id": uid}, {"_id": 0, "password_hash": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    request.state.user = user
    return user


async def signed_in_for_changes(request: Request) -> None:
    if request.method.upper() in UNSAFE:
        await _user(request)


async def admin_for_changes(request: Request) -> None:
    if request.method.upper() in UNSAFE:
        user = await _user(request)
        if user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Admin access required")


def _guard_names(dependant, out=None) -> set:
    out = set() if out is None else out
    for d in dependant.dependencies:
        out.add(getattr(d.call, "__name__", "").lower())
        _guard_names(d, out)
    return out


def already_guarded(route) -> bool:
    return any(w in n for n in _guard_names(route.dependant) for w in GUARD_WORDS)


def apply(app) -> dict:
    from fastapi.dependencies.utils import get_parameterless_sub_dependant
    from fastapi.routing import APIRoute
    report = {"own_check": 0, "public": [], "admin": [], "signed_in": []}
    for r in app.routes:
        if not isinstance(r, APIRoute) or not (set(r.methods) & UNSAFE):
            continue
        if getattr(r, "_policy_applied", False):
            continue
        if r.path_format in PUBLIC:
            report["public"].append(r.path_format)
        elif already_guarded(r):
            report["own_check"] += 1
        else:
            fn = admin_for_changes if r.path_format in ADMIN else signed_in_for_changes
            r.dependant.dependencies.insert(0, get_parameterless_sub_dependant(depends=DependsParam(fn), path=r.path_format))
            report["admin" if fn is admin_for_changes else "signed_in"].append(r.path_format)
        r._policy_applied = True
    missing_admin = ADMIN - set(report["admin"]) - {p for p in ADMIN if any(p == x for x in report["public"])}
    if missing_admin:
        log.info("admin policy entries with their own check or no route: %s", sorted(missing_admin))
    log.info("route policy: %d own checks, %d public, %d admin, %d signed-in added",
             report["own_check"], len(report["public"]), len(report["admin"]), len(report["signed_in"]))
    return report
