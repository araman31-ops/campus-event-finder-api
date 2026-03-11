# Campus Event Finder API (API Design & Architecture demo)

This is a small **spec-first** REST API demonstrating:

- Cursor-based pagination, filtering, and sorting on `GET /events`
- A consistent RFC 9457 error contract (`application/problem+json`)
- A unique domain model (campus-specific events with venues, categories, tags, and cancellation)

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Swagger UI + spec

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI file (authored 3.1): `http://localhost:8000/openapi.yaml`

## Quick demo calls

### Success (pagination + filter + sort)

First page:

`GET http://localhost:8000/events?campus=tempe&sort=startTime&order=asc&limit=3`

Second page (copy `pageInfo.nextCursor` from the first response):

`GET http://localhost:8000/events?campus=tempe&sort=startTime&order=asc&limit=3&cursor=...`

Filter by tag (comma-separated):

`GET http://localhost:8000/events?tag=free-food&sort=startTime&order=asc&limit=5`

### RFC 9457 errors (for screenshots)

Invalid date range:

`GET http://localhost:8000/events?dateStart=2026-03-20T00:00:00Z&dateEnd=2026-03-10T00:00:00Z`

Not found:

`GET http://localhost:8000/events/evt_DOES_NOT_EXIST`

Rate limit (optional):

`GET http://localhost:8000/_demo/rate-limit`

## Postman

Import `postman/Campus-Event-Finder.postman_collection.json`.

## Screenshots

Follow `screenshots/README.md` for a ready-to-capture checklist + suggested captions.
