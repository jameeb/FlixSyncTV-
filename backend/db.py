"""
Shared MongoDB connection.

Imported by routes/services to avoid circular dependency on `server.py`.
The actual client is initialized lazily on first access so importing this
module is safe at any point during application startup.

Motor's AsyncIOMotorClient binds to the running event loop at creation
time. In test setups that spin up multiple TestClient instances (each
with its own short-lived loop), the cached client becomes attached to a
closed loop. We detect that case and lazily rebuild the client.
"""

import asyncio
import os

from motor.motor_asyncio import AsyncIOMotorClient

_client: AsyncIOMotorClient | None = None
_db = None


def _current_loop():
    try:
        return asyncio.get_event_loop()
    except RuntimeError:
        return None


def _client_loop_alive() -> bool:
    if _client is None:
        return False
    loop = getattr(_client, "io_loop", None) or getattr(_client, "_io_loop", None)
    return bool(loop) and not loop.is_closed()


def get_db():
    """Return the shared Motor database instance, rebuilding if loop closed."""
    global _client, _db
    if _db is None or not _client_loop_alive():
        mongo_url = os.environ["MONGO_URL"]
        db_name = os.environ["DB_NAME"]
        _client = AsyncIOMotorClient(mongo_url, io_loop=_current_loop())
        _db = _client[db_name]
    return _db


# Module-level alias so existing `from db import db` style imports keep working.
class _DBProxy:
    def __getattr__(self, name):
        return getattr(get_db(), name)

    def __getitem__(self, name):
        return get_db()[name]


db = _DBProxy()
