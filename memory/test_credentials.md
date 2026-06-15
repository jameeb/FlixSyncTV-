# Test Credentials — CreativeSync Platform

These credentials are used by the testing agent and fork agents to validate authenticated flows.

## Viewer Account (FlixSyncTV consumer)
- **Email:** quicktest@test.com
- **Password:** test123
- **Role:** viewer

## Creator Account (CreatorHub producer)
- **Email:** creator@test.com
- **Password:** password123
- **Role:** creator

## Notes
- Login endpoint: `POST /api/auth/login` with JSON `{ "email": "...", "password": "..." }`
- Both accounts are pre-seeded in MongoDB; no signup needed.
- If login fails, check backend logs and confirm the seed script ran (see `/app/backend/seed_users.py` if present, or the auth route's startup seed).
