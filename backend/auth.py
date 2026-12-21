"""Auth helpers for routers that are added at the end of server.py (e.g. VOD media).

Re-exports the JWT user dependencies that server.py defines, so those routers do not
duplicate the auth logic. Import this only from routers included after those definitions.
"""
from server import User, get_current_user, get_current_creator  # noqa: F401
