"""
CreatorOne Asset Vault — self-hosted Nextcloud (WebDAV) archiving.

Configure via PUT /api/storage/config (URL + username + app password).
When configured, every generated artifact (renders, storyboards, enhancements)
is mirrored to the user's own Nextcloud under CreatorOne/{category}/.
Uploads run in daemon threads and never block or break generation.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from pathlib import Path
from typing import Optional, Tuple

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

COLLECTION = "storage_settings"
_CACHE_TTL = 60.0
_cache: dict = {"cfg": None, "ts": 0.0}
_mongo = None


def _collection():
    global _mongo
    if _mongo is None:
        from pymongo import MongoClient
        _mongo = MongoClient(os.environ["MONGO_URL"])
    return _mongo[os.environ["DB_NAME"]][COLLECTION]


def get_config(force: bool = False) -> dict:
    now = time.time()
    if not force and _cache["cfg"] is not None and now - _cache["ts"] < _CACHE_TTL:
        return _cache["cfg"]
    try:
        doc = _collection().find_one({"_id": "nextcloud"}) or {}
    except Exception:
        logger.warning("Vault config read failed", exc_info=True)
        doc = {}
    cfg = {
        "url": (doc.get("url") or "").rstrip("/"),
        "username": doc.get("username") or "",
        "app_password": doc.get("app_password") or "",
    }
    _cache.update(cfg=cfg, ts=now)
    return cfg


def save_config(url: str, username: str, app_password: str) -> None:
    url = (url or "").strip().rstrip("/")
    if not url:
        _collection().delete_one({"_id": "nextcloud"})
        _cache.update(cfg=None, ts=0.0)
        return
    if not app_password:
        existing = _collection().find_one({"_id": "nextcloud"}) or {}
        app_password = existing.get("app_password") or ""
    _collection().update_one(
        {"_id": "nextcloud"},
        {"$set": {"url": url, "username": username.strip(), "app_password": app_password}},
        upsert=True,
    )
    _cache.update(cfg=None, ts=0.0)


def configured() -> bool:
    cfg = get_config()
    return bool(cfg["url"] and cfg["username"] and cfg["app_password"])


def _dav_root(cfg: dict) -> str:
    return f"{cfg['url']}/remote.php/dav/files/{cfg['username']}"


def test_connection() -> Tuple[bool, str]:
    cfg = get_config(force=True)
    if not (cfg["url"] and cfg["username"] and cfg["app_password"]):
        return False, "Vault not configured"
    try:
        r = httpx.request(
            "PROPFIND", f"{_dav_root(cfg)}/",
            auth=(cfg["username"], cfg["app_password"]),
            headers={"Depth": "0"},
            timeout=httpx.Timeout(10.0, connect=5.0),
        )
        if r.status_code in (200, 207):
            return True, "Connected"
        if r.status_code == 401:
            return False, "Authentication failed — check username / app password"
        return False, f"Nextcloud responded HTTP {r.status_code}"
    except httpx.HTTPError as e:
        return False, f"Unreachable: {e}"


def _mkcol(client: httpx.Client, root: str, path: str) -> None:
    r = client.request("MKCOL", f"{root}/{path}")
    if r.status_code not in (201, 405):  # 405 = already exists
        logger.warning("Vault MKCOL %s -> HTTP %s", path, r.status_code)


def _upload(category: str, file_path: str) -> None:
    cfg = get_config()
    if not (cfg["url"] and cfg["username"] and cfg["app_password"]):
        return
    p = Path(file_path)
    if not p.exists():
        logger.warning("Vault archive skipped — missing file %s", file_path)
        return
    root = _dav_root(cfg)
    try:
        with httpx.Client(
            auth=(cfg["username"], cfg["app_password"]),
            timeout=httpx.Timeout(120.0, connect=5.0),
        ) as client:
            _mkcol(client, root, "CreatorOne")
            _mkcol(client, root, f"CreatorOne/{category}")
            r = client.put(f"{root}/CreatorOne/{category}/{p.name}", content=p.read_bytes())
            if r.status_code in (201, 204):
                logger.info("Vault archived %s/%s (%d bytes)", category, p.name, p.stat().st_size)
            else:
                logger.warning("Vault upload %s failed: HTTP %s", p.name, r.status_code)
    except Exception:
        logger.warning("Vault upload failed for %s", file_path, exc_info=True)


def archive(category: str, file_path) -> None:
    """Fire-and-forget mirror of a generated artifact to the vault."""
    if not configured():
        return
    threading.Thread(target=_upload, args=(category, str(file_path)), daemon=True).start()


def _parse_propfind(xml_text: str, root_href: str) -> list[dict]:
    """Parse a PROPFIND multistatus response into a flat list of entries.

    Skips the root itself (the folder being listed). Returns entries with:
      { name, path, is_dir, size, mtime, content_type }
    """
    import xml.etree.ElementTree as ET
    from urllib.parse import unquote

    ns = {"d": "DAV:"}
    entries: list[dict] = []
    try:
        tree = ET.fromstring(xml_text)
    except ET.ParseError:
        logger.warning("Vault PROPFIND parse failed")
        return entries

    for resp in tree.findall("d:response", ns):
        href_el = resp.find("d:href", ns)
        if href_el is None or not href_el.text:
            continue
        href = unquote(href_el.text)
        # skip the root itself
        if href.rstrip("/") == root_href.rstrip("/"):
            continue
        prop = resp.find("d:propstat/d:prop", ns)
        if prop is None:
            continue
        is_dir = prop.find("d:resourcetype/d:collection", ns) is not None
        size_el = prop.find("d:getcontentlength", ns)
        mtime_el = prop.find("d:getlastmodified", ns)
        ctype_el = prop.find("d:getcontenttype", ns)
        # name = last segment
        segs = [s for s in href.rstrip("/").split("/") if s]
        name = segs[-1] if segs else href
        entries.append({
            "name": name,
            "href": href,
            "is_dir": is_dir,
            "size": int(size_el.text) if (size_el is not None and size_el.text and size_el.text.isdigit()) else None,
            "mtime": mtime_el.text if mtime_el is not None else None,
            "content_type": ctype_el.text if ctype_el is not None else ("directory" if is_dir else None),
        })
    # sort: directories first, then filename
    entries.sort(key=lambda e: (not e["is_dir"], e["name"].lower()))
    return entries


def list_folder(path: str = "") -> Tuple[bool, str, list[dict]]:
    """List a folder inside the CreatorOne/ vault root.

    `path` is relative to CreatorOne/ (e.g. '', 'renders', 'storyboards').
    """
    cfg = get_config(force=True)
    if not (cfg["url"] and cfg["username"] and cfg["app_password"]):
        return False, "Vault not configured", []

    # sanitize: no leading slash, no '..'
    rel = "/".join(seg for seg in path.split("/") if seg and seg != "..")
    root = _dav_root(cfg)
    folder = f"CreatorOne/{rel}".rstrip("/")
    url = f"{root}/{folder}/"

    body = (
        '<?xml version="1.0"?>'
        '<d:propfind xmlns:d="DAV:"><d:prop>'
        '<d:resourcetype/><d:getcontentlength/><d:getlastmodified/><d:getcontenttype/>'
        '</d:prop></d:propfind>'
    )
    try:
        r = httpx.request(
            "PROPFIND", url,
            auth=(cfg["username"], cfg["app_password"]),
            headers={"Depth": "1", "Content-Type": "application/xml"},
            content=body,
            timeout=httpx.Timeout(15.0, connect=5.0),
        )
    except httpx.HTTPError as e:
        return False, f"Unreachable: {e}", []

    if r.status_code == 404:
        return True, "empty", []  # folder doesn't exist yet = empty
    if r.status_code == 401:
        return False, "Authentication failed", []
    if r.status_code not in (200, 207):
        return False, f"Nextcloud HTTP {r.status_code}", []

    # Compute the DAV-relative root href to skip the folder itself.
    from urllib.parse import urlparse
    root_path = urlparse(url).path
    entries = _parse_propfind(r.text, root_path)

    # Trim the DAV prefix and CreatorOne/ prefix so returned paths are user-friendly.
    dav_prefix = urlparse(root).path.rstrip("/")
    for e in entries:
        rel_path = e["href"]
        if rel_path.startswith(dav_prefix):
            rel_path = rel_path[len(dav_prefix):]
        rel_path = rel_path.lstrip("/")
        if rel_path.startswith("CreatorOne/"):
            rel_path = rel_path[len("CreatorOne/"):]
        e["path"] = rel_path.rstrip("/")
        # per-file public webdav URL (still auth-required — for reference only)
        e["dav_url"] = f"{root}/CreatorOne/{e['path']}"
    return True, "ok", entries

