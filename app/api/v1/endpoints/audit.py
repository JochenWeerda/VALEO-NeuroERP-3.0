"""
Audit Logging API
Extended audit trail for compliance (GDPR, GoBD, etc.)
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Any, List, Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session
import logging

from app.core.database import get_db
from app.core.tenant import bestaetigter_mandant, get_tenant_id
from app.auth.deps import get_current_user

logger = logging.getLogger(__name__)

from app.api.v1.schemas.base import BaseSchema
from app.api.v1.schemas.audit_schemas import AuditOut
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)


router = APIRouter()


class AuditLogEntry(BaseModel):
    """Audit log entry model."""
    model_config = ConfigDict(from_attributes=True)

    id: str
    timestamp: datetime
    user_id: str
    user_email: str
    tenant_id: str
    action: str
    entity_type: str
    entity_id: str
    changes: dict
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    correlation_id: Optional[str] = None
    

class AuditLogCreate(BaseModel):
    """Create audit log entry.

    Mandant, Nutzer-ID und E-Mail stammen aus der Anmeldung. Die Felder bleiben
    fuer alte Aufrufer annehmbar; ein abweichender Mandant wird abgewiesen, Nutzer-
    angaben im Koerper werden nie uebernommen (bis 01.01.2027 konnte so jeder
    Eintraege im Namen fremder Mandanten und Nutzer schreiben).
    """
    user_id: Optional[str] = None
    user_email: Optional[str] = None
    tenant_id: Optional[str] = None
    action: str
    entity_type: str
    entity_id: str
    changes: dict
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None


def _angemeldeter_nutzer(nutzer: Any) -> tuple[str, str]:
    """Kennung und E-Mail des angemeldeten Nutzers, nie aus dem Anfragekoerper."""
    roh = (nutzer.get("raw") if isinstance(nutzer, dict) else getattr(nutzer, "raw", None)) or {}
    kennung = nutzer.get("sub") if isinstance(nutzer, dict) else getattr(nutzer, "sub", None)
    mail = roh.get("email") if isinstance(roh, dict) else None
    return str(kennung or ""), str(mail or "")


@router.post("/log", response_model=AuditLogEntry, summary="Audit log anlegen", dependencies=SCHREIBEN["QUALITAET"])
async def create_audit_log(
    entry: AuditLogCreate,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
    nutzer: dict = Depends(get_current_user),
):
    """Create new audit log entry."""
    if entry.tenant_id and entry.tenant_id.strip() != tenant_id:
        raise HTTPException(status_code=403, detail="Angefragter Mandant ist nicht der angemeldete")
    nutzer_id, nutzer_mail = _angemeldeter_nutzer(nutzer)
    from app.infrastructure.models import AuditLog
    from uuid import uuid4
    from app.core.logging import get_correlation_id
    
    log_entry = AuditLog(
        id=str(uuid4()),
        timestamp=datetime.utcnow(),
        user_id=nutzer_id,
        user_email=nutzer_mail,
        tenant_id=tenant_id,
        action=entry.action,
        entity_type=entry.entity_type,
        entity_id=entry.entity_id,
        changes=entry.changes,
        ip_address=entry.ip_address,
        user_agent=entry.user_agent,
        correlation_id=get_correlation_id()
    )
    
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)
    
    logger.info(
        f"Audit: {entry.action} on {entry.entity_type}/{entry.entity_id} "
        f"by {nutzer_id}"
    )
    
    return log_entry


@router.get("/logs", response_model=List[AuditLogEntry], summary="Audit logs abrufen")
async def get_audit_logs(
    tenant_id: str = Depends(bestaetigter_mandant),
    entity_type: Optional[str] = Query(None),
    entity_id: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    from_ts: Optional[datetime] = Query(None),
    to_ts: Optional[datetime] = Query(None),
    limit: int = Query(100, le=1000),
    skip: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Query audit logs with filters. Returns [] if table missing or error."""
    from app.infrastructure.models import AuditLog
    from sqlalchemy import and_

    try:
        query = db.query(AuditLog)
        filters = [AuditLog.tenant_id == tenant_id]
        if entity_type:
            filters.append(AuditLog.entity_type == entity_type)
        if entity_id:
            filters.append(AuditLog.entity_id == entity_id)
        if user_id:
            filters.append(AuditLog.user_id == user_id)
        if action:
            filters.append(AuditLog.action == action)
        if from_ts:
            filters.append(AuditLog.timestamp >= from_ts)
        if to_ts:
            filters.append(AuditLog.timestamp <= to_ts)
        query = query.filter(and_(*filters))
        logs = query.order_by(AuditLog.timestamp.desc()).offset(skip).limit(limit).all()
        return [
            AuditLogEntry(
                id=log.id,
                timestamp=log.timestamp,
                user_id=log.user_id,
                user_email=log.user_email or "",
                tenant_id=log.tenant_id,
                action=log.action,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                changes=log.changes or {},
                ip_address=log.ip_address,
                user_agent=log.user_agent,
                correlation_id=log.correlation_id,
            )
            for log in logs
        ]
    except Exception as e:
        logger.warning("get_audit_logs: %s", e)
        return []


@router.get("/stats", summary="Audit stats abrufen",
    response_model=AuditOut
)
async def get_audit_stats(
    tenant_id: str = Depends(bestaetigter_mandant),
    db: Session = Depends(get_db)
):
    """Get audit statistics. Returns default stats if table missing or error."""
    from app.infrastructure.models import AuditLog
    from sqlalchemy import func

    default = {
        "total_entries": 0,
        "actions": [],
        "entity_types": [],
        "top_users": [],
        "timestamp": datetime.utcnow().isoformat(),
    }
    try:
        base_query = db.query(AuditLog)
        base_query = base_query.filter(AuditLog.tenant_id == tenant_id)
        total = base_query.count()

        actions_query = db.query(
            AuditLog.action,
            func.count(AuditLog.id).label("count"),
        )
        actions_query = actions_query.filter(AuditLog.tenant_id == tenant_id)
        actions = actions_query.group_by(AuditLog.action).all()

        entities_query = db.query(
            AuditLog.entity_type,
            func.count(AuditLog.id).label("count"),
        )
        entities_query = entities_query.filter(AuditLog.tenant_id == tenant_id)
        entities = entities_query.group_by(AuditLog.entity_type).all()

        top_users_query = db.query(
            AuditLog.user_email,
            func.count(AuditLog.id).label("count"),
        )
        top_users_query = top_users_query.filter(AuditLog.tenant_id == tenant_id)
        top_users = (
            top_users_query.group_by(AuditLog.user_email)
            .order_by(func.count(AuditLog.id).desc())
            .limit(10)
            .all()
        )

        return {
            "total_entries": total,
            "actions": [{"action": a, "count": c} for a, c in actions],
            "entity_types": [{"type": e, "count": c} for e, c in entities],
            "top_users": [{"user": u or "", "count": c} for u, c in top_users],
            "timestamp": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        logger.warning("get_audit_stats: %s", e)
        return default

