# Sign-in sessions: settings and rollout

Code: `backend/security/session_auth.py` (one place for tokens, sessions, cookies, CSRF),
used by `server.py`, `ecosystem/common.py`, `routes/profile_routes.py`, `routes/upcoming_routes.py`,
`security/key_management.py`. Browser side: `frontend/src/lib/session.js`.

## How it works

* Browsers keep the sign-in in HttpOnly cookies that page scripts cannot read: `fs_access`
  (short-lived, default 30 minutes) and `fs_refresh` (30 days, sent only to `/api/auth`).
* `fs_csrf` is readable; every change (POST/PUT/PATCH/DELETE) made with the cookie must echo it in
  `X-CSRF-Token`. `lib/session.js` does this for every page's request helper.
* Refresh tokens are stored only as SHA-256 hashes in `auth_sessions`. Each refresh replaces the
  token; presenting an old one ends that whole session everywhere (stolen-token detection).
* Signing out ends the session server-side; `POST /api/auth/logout-all` ends all of a person's sessions.
* Apps that cannot keep cookies send `X-Auth-Mode: token` when signing in and refresh with the token in the body.
* Existing passwords (bcrypt) and roles are unchanged. Tokens issued before this change keep
  working until they expire (at most 7 days) unless `AUTH_ACCEPT_LEGACY_TOKENS=false`.

## Settings

| Variable | Required in production | Notes |
|---|---|---|
| `APP_ENV=production` | yes | turns weak settings into start-up errors |
| `JWT_SECRET_KEY` | yes | at least 32 random characters, e.g. `python -c "import secrets;print(secrets.token_urlsafe(48))"`; keep it in the host's secret store, not in the repository. `JWT_SECRET` is read only as an old alias; if both are set they must match. |
| `CORS_ORIGINS` | yes | exact site addresses, comma separated; `*` is refused |
| `AUTH_COOKIE_SAMESITE` | if the site and API are on different domains: `none` | `none` also forces Secure cookies |
| `AUTH_COOKIE_DOMAIN` | optional | share cookies across subdomains |
| `AUTH_ACCESS_TTL_MINUTES` / `AUTH_REFRESH_TTL_DAYS` | optional | defaults 30 / 30 |
| `AUTH_BLOCKED_EMAILS` | recommended | accounts that may not sign in (put test accounts here in production) |
| `ENCRYPTION_MASTER_KEY` | if `KeyManagementService` stores keys | base64 of 32 random bytes; without it, keys are refused in production |
| `REACT_APP_SHOW_TEST_ACCOUNT`, `REACT_APP_TEST_ACCOUNT_HINT` | no | shows a test-account hint on the sign-in page in test builds only |

## Rollout

1. Set the variables above on the server (new random `JWT_SECRET_KEY` signs everyone out once; keeping the current one does not).
2. Deploy backend and frontend together (the frontend now relies on cookies).
3. Watch for 401/403 rates; `auth_sessions` gets its indexes on start-up.

## Rollback

Revert the commit. The `auth_sessions` collection can stay; nothing else in the database changed.
