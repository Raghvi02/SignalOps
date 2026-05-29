"""/api/v1/events endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_api_key
from app.db import get_db
from app.logging_setup import get_logger
from app.models import Event
from app.schemas import EventCreate, EventOut

router = APIRouter()
log = get_logger("signalops.events")


@router.post(
    "/events",
    response_model=EventOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
    summary="Ingest a single event",
)
def create_event(payload: EventCreate, db: Session = Depends(get_db)) -> Event:
    event = Event(
        service=payload.service,
        type=payload.type,
        severity=payload.severity,
        message=payload.message,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    log.info(
        "event_created",
        id=event.id,
        service=event.service,
        type=event.type,
        severity=event.severity,
    )
    return event


@router.get(
    "/events",
    response_model=list[EventOut],
    summary="List recent events, newest first",
)
def list_events(
    db: Session = Depends(get_db),
    service: str | None = Query(default=None, max_length=128),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[Event]:
    stmt = select(Event)
    if service:
        stmt = stmt.where(Event.service == service)
    stmt = stmt.order_by(Event.created_at.desc()).limit(limit).offset(offset)
    return list(db.scalars(stmt).all())
