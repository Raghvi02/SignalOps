"""/api/v1/incidents endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_api_key
from app.db import get_db
from app.logging_setup import get_logger
from app.models import Incident
from app.schemas import IncidentCreate, IncidentOut

router = APIRouter()
log = get_logger("signalops.incidents")


@router.post(
    "/incidents",
    response_model=IncidentOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
    summary="Open a new incident",
)
def create_incident(payload: IncidentCreate, db: Session = Depends(get_db)) -> Incident:
    incident = Incident(
        service=payload.service,
        title=payload.title,
        severity=payload.severity,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)
    log.info(
        "incident_created",
        id=incident.id,
        service=incident.service,
        severity=incident.severity,
    )
    return incident


@router.get(
    "/incidents",
    response_model=list[IncidentOut],
    summary="List incidents, newest first",
)
def list_incidents(
    db: Session = Depends(get_db),
    service: str | None = Query(default=None, max_length=128),
    status_filter: str | None = Query(default=None, alias="status", max_length=16),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[Incident]:
    stmt = select(Incident)
    if service:
        stmt = stmt.where(Incident.service == service)
    if status_filter:
        stmt = stmt.where(Incident.status == status_filter)
    stmt = stmt.order_by(Incident.opened_at.desc()).limit(limit).offset(offset)
    return list(db.scalars(stmt).all())
