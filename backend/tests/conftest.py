"""Shared set-up for tests that call a running site (REACT_APP_BACKEND_URL).

Changes now need a signed-in account on every route that is not reviewed as public.
Many older tests call those routes with plain `requests` and no account, so for a run
against a test site this signs up one throwaway account on that site and sends its
token with every call to that site. Nothing here is used against production: it only
runs when REACT_APP_BACKEND_URL points at a local or CI test site.

Admin-only routes stay admin-only. When the run is given the test site's own database
(TESTS_SITE_MONGO_URL and TESTS_SITE_DB_NAME, a throwaway CI database), a second
throwaway account is made admin there, and a call that the site refuses with
"Admin access required" is sent once more as that admin. Without those settings the
refusal stands and the test fails, which is the truthful result.
"""
import os
import secrets
from urllib.parse import urlparse

import pytest

_SITE = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
_LOCAL = {"127.0.0.1", "localhost", "::1"}


def _register(requests, role="creator"):
    email = f"suite-{secrets.token_hex(6)}@ci.example.com"
    password = secrets.token_urlsafe(18)
    r = requests.post(f"{_SITE}/api/auth/register", json={"email": email, "password": password, "role": role},
                      headers={"X-Auth-Mode": "token"}, timeout=30)
    r.raise_for_status()
    return email, password, r.json().get("access_token")


def _admin_token(requests):
    url, name = os.environ.get("TESTS_SITE_MONGO_URL"), os.environ.get("TESTS_SITE_DB_NAME")
    if not (url and name):
        return None
    from pymongo import MongoClient
    email, password, _ = _register(requests)
    client = MongoClient(url, serverSelectionTimeoutMS=5000)
    try:
        if client[name].users.update_one({"email": email}, {"$set": {"role": "admin"}}).matched_count != 1:
            return None
    finally:
        client.close()
    r = requests.post(f"{_SITE}/api/auth/login", json={"email": email, "password": password},
                      headers={"X-Auth-Mode": "token"}, timeout=30)
    return r.json().get("access_token") if r.ok else None


def _test_site():
    host = urlparse(_SITE).hostname or ""
    return bool(_SITE) and (host in _LOCAL or os.environ.get("TESTS_SIGN_IN_ANY_SITE") == "1")


@pytest.fixture(scope="session", autouse=True)
def _signed_in_on_test_site():
    if not _test_site():
        yield
        return
    import requests
    try:
        token = _register(requests)[2]
    except Exception:
        token = None
    if not token:
        yield
        return
    try:
        admin = _admin_token(requests)
    except Exception:
        admin = None
    original = requests.Session.request

    def request(self, method, url, *args, **kwargs):
        if str(url).startswith(_SITE):
            headers = dict(kwargs.pop("headers", None) or {})
            if not any(k.lower() == "authorization" for k in headers):
                headers["Authorization"] = f"Bearer {token}"
            kwargs["headers"] = headers
            response = original(self, method, url, *args, **kwargs)
            if admin and response.status_code == 403 and headers.get("Authorization") == f"Bearer {token}" \
                    and "Admin access required" in response.text:
                kwargs["headers"] = dict(headers, Authorization=f"Bearer {admin}")
                response = original(self, method, url, *args, **kwargs)
            return response
        return original(self, method, url, *args, **kwargs)

    requests.Session.request = request
    try:
        yield
    finally:
        requests.Session.request = original
