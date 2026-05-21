"""
Shared MongoDB connection.

Imported by routes/services to avoid circular dependency on `server.py`.
The actual client is initialized lazily on first access so importing this
module is safe at any point during application startup.
"""

import os
from motor.motor_asyncio import AsyncIOMotorClient

_client: AsyncIOMotorClient | None = None
_db = None


def get_db():
    """Return the shared Motor database instance."""
    global _client, _db
    if _db is None:
        mongo_url = os.environ["MONGO_URL"]
        db_name = os.environ["DB_NAME"]
        _client = AsyncIOMotorClient(mongo_url)
        _db = _client[db_name]
    return _db


# Module-level alias so existing `from db import db` style imports keep working.
class _DBProxy:
    def __getattr__(self, name):
        return getattr(get_db(), name)

    def __getitem__(self, name):
        return get_db()[name]


db = _DBProxy()
