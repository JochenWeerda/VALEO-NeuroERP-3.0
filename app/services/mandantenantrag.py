"""Mandanten-Selbstanlage mit Freigabe durch eine Person (M8, 26.11.2026).

``beantrage``: eine gepruefte Person (kein Agent, kein technisches Konto) beantragt einen Mandanten mit Firmenname,
Domain und Kontaktadresse. ``entscheide``: eine Person mit Plattformrecht gibt frei oder lehnt ab - nie der
Antragsteller. Bei Freigabe legt der bestehende Plattformweg (``TenantLifecycleService.create``, verlangt
``platform:tenants:manage``) den Mandanten an; der Antrag merkt sich dessen ID.

Lizenz und Module des neuen Mandanten regelt die Lizenz (``app/core/lizenz.py``), nicht der Antrag.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, EntityNotFoundError, PermissionDeniedError, ValidationFailedError
from app.core.uuid7 import uuid7
from app.services.freigabe_engine import technisches_konto

DOMAIN_MUSTER = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*$")
EMAIL_MUSTER = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def person(principal: Any) -> str:
    """Kennung der angemeldeten Person; technische Konten und Agenten sind keine Person."""
    claims = dict(getattr(principal, "claims", None) or {})
    subjekt = str(getattr(principal, "subject", "") or "").strip()
    if (not subjekt or claims.get("identity_type") != "human"
            or technisches_konto({"sub": subjekt, "name": claims.get("preferred_username"), "raw": claims})):
        raise PermissionDeniedError("Nur eine angemeldete Person kann einen Mandanten beantragen oder freigeben")
    return subjekt


def _domain_belegt(db: Session, domain: str) -> bool:
    return db.execute(text("SELECT 1 FROM domain_shared.tenants WHERE lower(domain) = :d LIMIT 1"),
                      {"d": domain}).first() is not None


def beantrage(db: Session, antragsteller: Any, *, firmenname: str, domain: str, kontakt_email: str) -> dict[str, Any]:
    von = person(antragsteller)
    name, dom, mail = firmenname.strip(), domain.strip().lower(), kontakt_email.strip()
    if len(name) < 2:
        raise ValidationFailedError("Firmenname fehlt")
    if not DOMAIN_MUSTER.match(dom):
        raise ValidationFailedError("Domain ist ungueltig (nur Kleinbuchstaben, Ziffern, Bindestrich, Punkt)")
    if not EMAIL_MUSTER.match(mail):
        raise ValidationFailedError("Kontaktadresse ist ungueltig")
    if _domain_belegt(db, dom):
        raise ConflictError(f"Domain {dom} ist bereits vergeben")
    offen = db.execute(text("SELECT 1 FROM domain_shared.mandantenantraege WHERE domain = :d AND status = 'beantragt'"),
                       {"d": dom}).first()
    if offen is not None:
        raise ConflictError(f"Fuer {dom} liegt bereits ein offener Antrag vor")
    antrag_id = str(uuid7())
    db.execute(text(
        "INSERT INTO domain_shared.mandantenantraege (id, firmenname, domain, kontakt_email, beantragt_von) "
        "VALUES (:id, :n, :d, :m, :v)"), {"id": antrag_id, "n": name, "d": dom, "m": mail, "v": von})
    db.commit()
    return {"id": antrag_id, "domain": dom, "status": "beantragt"}


def offene(db: Session) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(
        "SELECT id, firmenname, domain, kontakt_email, beantragt_von, beantragt_am "
        "FROM domain_shared.mandantenantraege WHERE status = 'beantragt' ORDER BY beantragt_am")).mappings()]


def entscheide(db: Session, antrag_id: str, entscheider: Any, *, erteilt: bool, grund: Optional[str] = None,
               anlegen: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
    """Freigabe legt den Mandanten ueber ``anlegen`` an (Plattformweg); Ablehnung braucht einen Grund."""
    von = person(entscheider)
    antrag = db.execute(text("SELECT * FROM domain_shared.mandantenantraege WHERE id = :id FOR UPDATE"),
                        {"id": antrag_id}).mappings().first()
    if antrag is None:
        raise EntityNotFoundError("Mandantenantrag", antrag_id)
    if antrag["status"] != "beantragt":
        raise ConflictError(f"Mandantenantrag ist {antrag['status']}, nicht beantragt")
    if von == antrag["beantragt_von"]:
        raise ConflictError("Vier-Augen-Prinzip: Wer den Mandanten beantragt hat, gibt ihn nicht frei")
    if not erteilt:
        if not (grund or "").strip():
            raise ValidationFailedError("Eine Ablehnung braucht einen Grund")
        db.execute(text("UPDATE domain_shared.mandantenantraege SET status = 'abgelehnt', entschieden_von = :v, "
                        "entschieden_am = now(), grund = :g WHERE id = :id"), {"v": von, "g": grund, "id": antrag_id})
        db.commit()
        return {"id": antrag_id, "status": "abgelehnt"}
    if _domain_belegt(db, antrag["domain"]):
        raise ConflictError(f"Domain {antrag['domain']} ist inzwischen vergeben")
    db.execute(text("UPDATE domain_shared.mandantenantraege SET status = 'angelegt', entschieden_von = :v, "
                    "entschieden_am = now(), grund = :g WHERE id = :id"), {"v": von, "g": grund, "id": antrag_id})
    mandant = anlegen({"name": antrag["firmenname"], "domain": antrag["domain"], "settings": "{}"})  # committet
    tenant_id = str(getattr(mandant, "id", None) or mandant["id"])
    db.execute(text("UPDATE domain_shared.mandantenantraege SET angelegter_mandant = :t WHERE id = :id"),
               {"t": tenant_id, "id": antrag_id})
    db.commit()
    return {"id": antrag_id, "status": "angelegt", "tenant_id": tenant_id}
