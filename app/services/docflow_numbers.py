"""Short row locks only. A null entry is a returned, never saved number."""
import json
from uuid import uuid4

from sqlalchemy import text

from app.core.exceptions import ConflictError, ValidationFailedError


def _series(svc, kind, year):
    from app.services.docflow_service import DOC_PREFIX

    scope = dict(t=svc.tenant_id, kind=kind, year=year)
    svc.db.execute(text("""
        INSERT INTO domain_docflow.number_series (id, tenant_id, doc_type, year, prefix, counter, width)
        VALUES (:id, :t, :kind, :year, :prefix, 1, 6)
        ON CONFLICT (tenant_id, doc_type, year) DO NOTHING
    """), {**scope, "prefix": DOC_PREFIX.get(kind, "DOC"), "id": str(uuid4())})
    return svc.db.execute(text("""
        SELECT id, prefix, counter, width, reservations FROM domain_docflow.number_series
        WHERE tenant_id=:t AND doc_type=:kind AND year=:year FOR UPDATE
    """), scope).mappings().one()


def _write(svc, row, pending, counter):
    svc.db.execute(text("""
        UPDATE domain_docflow.number_series SET reservations=CAST(:pending AS jsonb),
            counter=:counter, updated_at=NOW() WHERE tenant_id=:t AND id=:id
    """), dict(pending=json.dumps(pending), counter=counter, t=svc.tenant_id, id=row["id"]))


def allocate(svc, kind, year, *, reserve=False):
    if reserve and not svc.akteur:
        raise ValidationFailedError("Anmeldung erforderlich.")
    row = _series(svc, kind, year)
    pending = dict(row["reservations"])
    counter = row["counter"]
    returned = sorted((n for n, owner in pending.items() if owner is None), reverse=True)
    # Bound work for malformed series and bulk imports with overlapping identifiers.
    for _ in range(len(pending) + 1000):
        if returned:
            number = returned.pop()
            del pending[number]
        else:
            number = f"{row['prefix']}-{year}-{str(counter).zfill(row['width'])}"
            counter += 1
        if number in pending:
            continue
        # Include soft deletes and historical imports, even after a counter reset.
        if not svc.db.execute(text("""
            SELECT 1 FROM domain_docflow.document_headers
            WHERE tenant_id=:t AND doc_type=:kind AND doc_number=:n
        """), dict(t=svc.tenant_id, kind=kind, n=number)).scalar():
            break
    else:
        raise ConflictError("Nummernkreis überschneidet sich mit vorhandenen Belegen.")
    token = str(uuid4()) if reserve else None
    if reserve:
        pending[number] = {"actor": svc.akteur, "token": token}
    _write(svc, row, pending, counter)
    return {"doc_number": number, "number_reservation": token}


def finish(svc, kind, number, token, *, cancel=False):
    try:
        year = int(number.rsplit("-", 2)[-2])
    except (ValueError, IndexError):
        raise ConflictError("Ungültige Belegnummer.") from None
    row = _series(svc, kind, year)
    pending = dict(row["reservations"])
    if not svc.akteur or pending.get(number) != {"actor": svc.akteur, "token": token}:
        raise ConflictError("Die Belegnummer ist für diese Erfassung nicht mehr reserviert.")
    if cancel:
        pending[number] = None
    else:
        del pending[number]
    _write(svc, row, pending, row["counter"])


def guard_manual_number(svc, kind, number):
    # Older clients may still submit free-form draft identifiers.
    parts = number.rsplit("-", 2)
    if len(parts) != 3 or len(parts[1]) != 4 or not parts[1].isascii() or not parts[1].isdigit():
        return
    row = _series(svc, kind, int(parts[1]))
    if number in row["reservations"] or (parts[0] == row["prefix"] and parts[2].isdigit()):
        raise ConflictError("Nummern aus dem Belegnummernkreis müssen reserviert werden.")
