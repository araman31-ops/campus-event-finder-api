from __future__ import annotations

import base64
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from dateutil.parser import isoparse
from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field


Campus = Literal["tempe", "downtown", "poly", "west", "online"]
EventStatus = Literal["scheduled", "cancelled"]
SortField = Literal["startTime", "createdAt"]
SortOrder = Literal["asc", "desc"]


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_dt(value: str) -> datetime:
    dt = isoparse(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class ProblemError(BaseModel):
    field: str
    message: str


class ProblemDetails(BaseModel):
    type: str
    title: str
    status: int
    detail: str
    instance: str
    traceId: str
    errors: list[ProblemError] | None = None


def problem(
    *,
    request: Request,
    status: int,
    type_: str,
    title: str,
    detail: str,
    errors: list[ProblemError] | None = None,
) -> JSONResponse:
    payload = ProblemDetails(
        type=type_,
        title=title,
        status=status,
        detail=detail,
        instance=str(request.url.path),
        traceId=str(uuid.uuid4()),
        errors=errors or None,
    ).model_dump(exclude_none=True)
    return JSONResponse(status_code=status, content=payload, media_type="application/problem+json")


class PageInfo(BaseModel):
    nextCursor: str | None = None
    hasNextPage: bool


class Event(BaseModel):
    id: str
    title: str
    description: str | None = None
    campus: Campus
    startTime: str
    endTime: str
    venueId: str
    categoryId: str
    tags: list[str] = Field(default_factory=list)
    status: EventStatus = "scheduled"
    createdAt: str
    updatedAt: str


class EventCreate(BaseModel):
    title: str = Field(min_length=3, max_length=140)
    description: str | None = Field(default=None, max_length=2000)
    campus: Campus
    startTime: str
    endTime: str
    venueId: str
    categoryId: str
    tags: list[str] = Field(default_factory=list, max_length=20)


class EventPatch(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=140)
    description: str | None = Field(default=None, max_length=2000)
    campus: Campus | None = None
    startTime: str | None = None
    endTime: str | None = None
    venueId: str | None = None
    categoryId: str | None = None
    tags: list[str] | None = Field(default=None, max_length=20)
    status: EventStatus | None = None


class Venue(BaseModel):
    id: str
    name: str
    campus: Campus
    address: str | None = None
    lat: float | None = None
    lng: float | None = None


class Category(BaseModel):
    id: str
    name: str


class EventListResponse(BaseModel):
    data: list[Event]
    pageInfo: PageInfo


@dataclass(frozen=True)
class Cursor:
    sortValue: str
    id: str


def encode_cursor(cur: Cursor) -> str:
    raw = json.dumps({"sortValue": cur.sortValue, "id": cur.id}, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("utf-8").rstrip("=")


def decode_cursor(value: str) -> Cursor | None:
    if not value:
        return None
    padded = value + "=" * (-len(value) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8")
        obj = json.loads(raw)
        if not isinstance(obj, dict) or "sortValue" not in obj or "id" not in obj:
            return None
        return Cursor(sortValue=str(obj["sortValue"]), id=str(obj["id"]))
    except Exception:
        return None


def normalize_tags(tag: str | None, tags: list[str] | None) -> set[str] | None:
    items: list[str] = []
    if tag:
        items.extend([t.strip() for t in tag.split(",") if t.strip()])
    if tags:
        items.extend([t.strip() for t in tags if t and t.strip()])
    if not items:
        return None
    return {t.lower() for t in items}


def seed() -> tuple[dict[str, Venue], dict[str, Category], dict[str, Event]]:
    venues = {
        "ven_01": Venue(id="ven_01", name="Memorial Union - Sun Devil Ballroom", campus="tempe", address="301 E Orange St, Tempe, AZ"),
        "ven_02": Venue(id="ven_02", name="Downtown Innovation Hub", campus="downtown", address="411 N Central Ave, Phoenix, AZ"),
        "ven_03": Venue(id="ven_03", name="Poly Student Union", campus="poly", address="5999 S Backus Mall, Mesa, AZ"),
        "ven_04": Venue(id="ven_04", name="West Campus - Fletcher Library Lawn", campus="west"),
        "ven_05": Venue(id="ven_05", name="Online (Zoom)", campus="online"),
    }
    categories = {
        "cat_01": Category(id="cat_01", name="Career"),
        "cat_02": Category(id="cat_02", name="Food"),
        "cat_03": Category(id="cat_03", name="Wellness"),
        "cat_04": Category(id="cat_04", name="Tech"),
        "cat_05": Category(id="cat_05", name="Arts"),
    }

    def mk_event(
        *,
        id: str,
        title: str,
        campus: Campus,
        start: datetime,
        end: datetime,
        venueId: str,
        categoryId: str,
        tags: list[str],
        created: datetime,
    ) -> Event:
        return Event(
            id=id,
            title=title,
            description=None,
            campus=campus,
            startTime=iso(start),
            endTime=iso(end),
            venueId=venueId,
            categoryId=categoryId,
            tags=tags,
            status="scheduled",
            createdAt=iso(created),
            updatedAt=iso(created),
        )

    base = datetime(2026, 3, 12, 16, 0, tzinfo=timezone.utc)
    events_list: list[Event] = [
        mk_event(id="evt_001", title="Resume Roast Night", campus="tempe", start=base, end=base.replace(hour=18), venueId="ven_01", categoryId="cat_01", tags=["career", "workshop"], created=base),
        mk_event(id="evt_002", title="Free Food Map Pop-Up", campus="tempe", start=base.replace(day=13, hour=19), end=base.replace(day=13, hour=20), venueId="ven_01", categoryId="cat_02", tags=["free-food", "community"], created=base.replace(day=1)),
        mk_event(id="evt_003", title="Mindful Minutes: Campus Reset", campus="downtown", start=base.replace(day=12, hour=21), end=base.replace(day=12, hour=22), venueId="ven_02", categoryId="cat_03", tags=["wellness", "stress"], created=base.replace(day=2)),
        mk_event(id="evt_004", title="Hack Night: API Design Clinic", campus="downtown", start=base.replace(day=14, hour=1), end=base.replace(day=14, hour=4), venueId="ven_02", categoryId="cat_04", tags=["tech", "api", "study"], created=base.replace(day=3)),
        mk_event(id="evt_005", title="Poly Makers Meetup", campus="poly", start=base.replace(day=15, hour=18), end=base.replace(day=15, hour=20), venueId="ven_03", categoryId="cat_04", tags=["makers", "hardware"], created=base.replace(day=4)),
        mk_event(id="evt_006", title="West Lawn Yoga", campus="west", start=base.replace(day=16, hour=15), end=base.replace(day=16, hour=16), venueId="ven_04", categoryId="cat_03", tags=["wellness", "outdoors"], created=base.replace(day=5)),
        mk_event(id="evt_007", title="Open Mic: Sun Devil Voices", campus="tempe", start=base.replace(day=17, hour=2), end=base.replace(day=17, hour=4), venueId="ven_01", categoryId="cat_05", tags=["arts", "music"], created=base.replace(day=6)),
        mk_event(id="evt_008", title="Online Portfolio Review Sprint", campus="online", start=base.replace(day=17, hour=19), end=base.replace(day=17, hour=20), venueId="ven_05", categoryId="cat_01", tags=["career", "online"], created=base.replace(day=7)),
        mk_event(id="evt_009", title="Downtown Coffee + Code", campus="downtown", start=base.replace(day=18, hour=16), end=base.replace(day=18, hour=18), venueId="ven_02", categoryId="cat_04", tags=["tech", "networking"], created=base.replace(day=8)),
        mk_event(id="evt_010", title="Poly Food Truck Friday", campus="poly", start=base.replace(day=19, hour=18), end=base.replace(day=19, hour=20), venueId="ven_03", categoryId="cat_02", tags=["free-food", "food"], created=base.replace(day=9)),
        mk_event(id="evt_011", title="West Study Jam: Finals Warmup", campus="west", start=base.replace(day=20, hour=1), end=base.replace(day=20, hour=3), venueId="ven_04", categoryId="cat_04", tags=["study", "tech"], created=base.replace(day=10)),
        mk_event(id="evt_012", title="Tempe Wellness Fair", campus="tempe", start=base.replace(day=21, hour=17), end=base.replace(day=21, hour=20), venueId="ven_01", categoryId="cat_03", tags=["wellness", "community"], created=base.replace(day=11)),
        mk_event(id="evt_013", title="Downtown Gallery Walk", campus="downtown", start=base.replace(day=22, hour=2), end=base.replace(day=22, hour=5), venueId="ven_02", categoryId="cat_05", tags=["arts", "community"], created=base.replace(day=12)),
        mk_event(id="evt_014", title="Online Internship Q&A", campus="online", start=base.replace(day=23, hour=18), end=base.replace(day=23, hour=19), venueId="ven_05", categoryId="cat_01", tags=["career", "qa"], created=base.replace(day=13)),
        mk_event(id="evt_015", title="Poly Nature Sketching", campus="poly", start=base.replace(day=24, hour=17), end=base.replace(day=24, hour=19), venueId="ven_03", categoryId="cat_05", tags=["arts", "outdoors"], created=base.replace(day=14)),
        mk_event(id="evt_016", title="Tempe Night Market", campus="tempe", start=base.replace(day=25, hour=2), end=base.replace(day=25, hour=5), venueId="ven_01", categoryId="cat_02", tags=["food", "community"], created=base.replace(day=15)),
        mk_event(id="evt_021", title="Tempe Study Snacks Swap", campus="tempe", start=base.replace(day=25, hour=18), end=base.replace(day=25, hour=19), venueId="ven_01", categoryId="cat_02", tags=["free-food", "study"], created=base.replace(day=15, hour=18)),
        mk_event(id="evt_022", title="Tempe Mini Tech Talk: OpenAPI Patterns", campus="tempe", start=base.replace(day=26, hour=18), end=base.replace(day=26, hour=19), venueId="ven_01", categoryId="cat_04", tags=["tech", "api", "talks"], created=base.replace(day=16, hour=18)),
        mk_event(id="evt_023", title="Tempe Outdoor Wellness Walk", campus="tempe", start=base.replace(day=27, hour=17), end=base.replace(day=27, hour=18), venueId="ven_01", categoryId="cat_03", tags=["wellness", "outdoors"], created=base.replace(day=17, hour=17)),
        mk_event(id="evt_017", title="Downtown Lightning Talks", campus="downtown", start=base.replace(day=26, hour=20), end=base.replace(day=26, hour=22), venueId="ven_02", categoryId="cat_04", tags=["tech", "talks"], created=base.replace(day=16)),
        mk_event(id="evt_018", title="West Campus Movie Night", campus="west", start=base.replace(day=27, hour=3), end=base.replace(day=27, hour=5), venueId="ven_04", categoryId="cat_05", tags=["arts", "free-food"], created=base.replace(day=17)),
        mk_event(id="evt_019", title="Online Meditation Room", campus="online", start=base.replace(day=28, hour=15), end=base.replace(day=28, hour=16), venueId="ven_05", categoryId="cat_03", tags=["wellness", "online"], created=base.replace(day=18)),
        mk_event(id="evt_020", title="Poly Robotics Office Hours", campus="poly", start=base.replace(day=29, hour=20), end=base.replace(day=29, hour=22), venueId="ven_03", categoryId="cat_04", tags=["makers", "tech"], created=base.replace(day=19)),
    ]

    events = {e.id: e for e in events_list}
    return venues, categories, events


venues_db, categories_db, events_db = seed()

app = FastAPI(
    title="Campus Event Finder API",
    version="1.0.0",
    summary="Find campus events with cursor pagination, filtering, and RFC 9457 errors.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/openapi.yaml", response_class=PlainTextResponse)
def openapi_yaml() -> Response:
    try:
        with open("openapi.yaml", "r", encoding="utf-8") as f:
            return PlainTextResponse(content=f.read(), media_type="text/yaml; charset=utf-8")
    except FileNotFoundError:
        return PlainTextResponse(status_code=404, content="openapi.yaml not found")


@app.get("/venues", response_model=list[Venue])
def list_venues() -> list[Venue]:
    return list(venues_db.values())


@app.get("/venues/{venueId}", response_model=Venue)
def get_venue(venueId: str, request: Request) -> Venue | JSONResponse:
    venue = venues_db.get(venueId)
    if not venue:
        return problem(
            request=request,
            status=404,
            type_="https://campus-event-finder.example/problems/not-found",
            title="Not Found",
            detail=f"Venue '{venueId}' was not found.",
        )
    return venue


@app.get("/categories", response_model=list[Category])
def list_categories() -> list[Category]:
    return list(categories_db.values())


@app.get("/events", response_model=EventListResponse)
def list_events(
    request: Request,
    limit: int = 10,
    cursor: str | None = None,
    campus: Campus | None = None,
    dateStart: str | None = None,
    dateEnd: str | None = None,
    tag: str | None = None,
    tags: list[str] | None = Query(default=None),
    categoryId: str | None = None,
    venueId: str | None = None,
    sort: SortField = "startTime",
    order: SortOrder = "asc",
) -> EventListResponse | JSONResponse:
    val_errors: list[ProblemError] = []

    if limit < 1 or limit > 50:
        val_errors.append(ProblemError(field="limit", message="limit must be between 1 and 50"))

    start_dt: datetime | None = None
    end_dt: datetime | None = None
    if dateStart:
        try:
            start_dt = parse_dt(dateStart)
        except Exception:
            val_errors.append(ProblemError(field="dateStart", message="dateStart must be ISO 8601 datetime"))
    if dateEnd:
        try:
            end_dt = parse_dt(dateEnd)
        except Exception:
            val_errors.append(ProblemError(field="dateEnd", message="dateEnd must be ISO 8601 datetime"))

    if start_dt and end_dt and end_dt < start_dt:
        val_errors.append(ProblemError(field="dateEnd", message="dateEnd must be greater than or equal to dateStart"))

    decoded = decode_cursor(cursor or "")
    if cursor and not decoded:
        val_errors.append(ProblemError(field="cursor", message="cursor is invalid or malformed"))

    if val_errors:
        return problem(
            request=request,
            status=400,
            type_="https://campus-event-finder.example/problems/invalid-parameter",
            title="Invalid parameter",
            detail="One or more query parameters are invalid.",
            errors=val_errors,
        )

    wanted_tags = normalize_tags(tag, tags)

    items = list(events_db.values())
    if campus:
        items = [e for e in items if e.campus == campus]
    if categoryId:
        items = [e for e in items if e.categoryId == categoryId]
    if venueId:
        items = [e for e in items if e.venueId == venueId]
    if start_dt:
        items = [e for e in items if parse_dt(e.startTime) >= start_dt]
    if end_dt:
        items = [e for e in items if parse_dt(e.startTime) <= end_dt]
    if wanted_tags:
        items = [e for e in items if wanted_tags.issubset({t.lower() for t in e.tags})]

    def sort_key(e: Event) -> tuple[str, str]:
        val = getattr(e, sort)
        return (str(val), e.id)

    reverse = order == "desc"
    items.sort(key=sort_key, reverse=reverse)

    if decoded:
        def after_cursor(e: Event) -> bool:
            val = str(getattr(e, sort))
            cur_val = decoded.sortValue
            if reverse:
                return (val, e.id) < (cur_val, decoded.id)
            return (val, e.id) > (cur_val, decoded.id)

        items = [e for e in items if after_cursor(e)]

    page = items[:limit]
    has_next = len(items) > limit
    next_cursor = None
    if has_next and page:
        last = page[-1]
        next_cursor = encode_cursor(Cursor(sortValue=str(getattr(last, sort)), id=last.id))

    return EventListResponse(data=page, pageInfo=PageInfo(nextCursor=next_cursor, hasNextPage=has_next))


@app.post("/events", response_model=Event, status_code=201)
def create_event(payload: EventCreate, request: Request) -> Event | JSONResponse:
    errors: list[ProblemError] = []
    try:
        start_dt = parse_dt(payload.startTime)
    except Exception:
        errors.append(ProblemError(field="startTime", message="startTime must be ISO 8601 datetime"))
        start_dt = None
    try:
        end_dt = parse_dt(payload.endTime)
    except Exception:
        errors.append(ProblemError(field="endTime", message="endTime must be ISO 8601 datetime"))
        end_dt = None

    if start_dt and end_dt and end_dt <= start_dt:
        errors.append(ProblemError(field="endTime", message="endTime must be after startTime"))

    if payload.venueId not in venues_db:
        errors.append(ProblemError(field="venueId", message="venueId does not exist"))
    if payload.categoryId not in categories_db:
        errors.append(ProblemError(field="categoryId", message="categoryId does not exist"))

    if errors:
        return problem(
            request=request,
            status=400,
            type_="https://campus-event-finder.example/problems/invalid-body",
            title="Invalid request body",
            detail="The request body failed validation.",
            errors=errors,
        )

    event_id = f"evt_{uuid.uuid4().hex[:8]}"
    created = now_utc()
    event = Event(
        id=event_id,
        title=payload.title,
        description=payload.description,
        campus=payload.campus,
        startTime=iso(parse_dt(payload.startTime)),
        endTime=iso(parse_dt(payload.endTime)),
        venueId=payload.venueId,
        categoryId=payload.categoryId,
        tags=[t.strip() for t in payload.tags if t and t.strip()],
        status="scheduled",
        createdAt=iso(created),
        updatedAt=iso(created),
    )
    events_db[event.id] = event
    return event


@app.get("/events/{eventId}", response_model=Event)
def get_event(eventId: str, request: Request) -> Event | JSONResponse:
    ev = events_db.get(eventId)
    if not ev:
        return problem(
            request=request,
            status=404,
            type_="https://campus-event-finder.example/problems/not-found",
            title="Not Found",
            detail=f"Event '{eventId}' was not found.",
        )
    return ev


@app.patch("/events/{eventId}", response_model=Event)
def patch_event(eventId: str, payload: EventPatch, request: Request) -> Event | JSONResponse:
    existing = events_db.get(eventId)
    if not existing:
        return problem(
            request=request,
            status=404,
            type_="https://campus-event-finder.example/problems/not-found",
            title="Not Found",
            detail=f"Event '{eventId}' was not found.",
        )

    errors: list[ProblemError] = []
    patch: dict[str, Any] = payload.model_dump(exclude_unset=True)

    if "venueId" in patch and patch["venueId"] not in venues_db:
        errors.append(ProblemError(field="venueId", message="venueId does not exist"))
    if "categoryId" in patch and patch["categoryId"] not in categories_db:
        errors.append(ProblemError(field="categoryId", message="categoryId does not exist"))

    start_value = patch.get("startTime", existing.startTime)
    end_value = patch.get("endTime", existing.endTime)
    try:
        start_dt = parse_dt(start_value)
        end_dt = parse_dt(end_value)
        if end_dt <= start_dt:
            errors.append(ProblemError(field="endTime", message="endTime must be after startTime"))
    except Exception:
        errors.append(ProblemError(field="startTime", message="startTime/endTime must be ISO 8601 datetime"))

    if errors:
        return problem(
            request=request,
            status=400,
            type_="https://campus-event-finder.example/problems/invalid-body",
            title="Invalid request body",
            detail="The request body failed validation.",
            errors=errors,
        )

    updated = now_utc()
    merged = existing.model_copy(
        update={
            **patch,
            "startTime": iso(parse_dt(start_value)),
            "endTime": iso(parse_dt(end_value)),
            "updatedAt": iso(updated),
        }
    )
    if isinstance(merged.tags, list):
        merged.tags = [t.strip() for t in merged.tags if t and t.strip()]
    events_db[eventId] = merged
    return merged


@app.delete("/events/{eventId}", response_model=Event)
def cancel_event(eventId: str, request: Request) -> Event | JSONResponse:
    existing = events_db.get(eventId)
    if not existing:
        return problem(
            request=request,
            status=404,
            type_="https://campus-event-finder.example/problems/not-found",
            title="Not Found",
            detail=f"Event '{eventId}' was not found.",
        )

    updated = now_utc()
    cancelled = existing.model_copy(update={"status": "cancelled", "updatedAt": iso(updated)})
    events_db[eventId] = cancelled
    return cancelled


@app.get("/_demo/rate-limit")
def demo_rate_limit(request: Request) -> JSONResponse:
    return problem(
        request=request,
        status=429,
        type_="https://campus-event-finder.example/problems/rate-limited",
        title="Too Many Requests",
        detail="Rate limit exceeded for demonstration purposes.",
    )
