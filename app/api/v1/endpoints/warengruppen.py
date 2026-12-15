"""Warengruppen 3-stufig — Hauptwarengruppe / Oberwarengruppe / Warengruppe.

Fachlicher Hintergrund (Referenz-ERP Wissensbasis, Domain 15 Compliance/Qualität):
  Warengruppen dienen der inhaltlichen Gliederung des Artikelstamms in
  Auswertungen und Selektionen. Dreistufiges hierarchisches Konzept:
  - Hauptwarengruppe: oberste Ebene (z.B. "Getreide", "Düngemittel")
  - Oberwarengruppe: mittlere Ebene (z.B. "Brotgetreide", "Futtergetreide")
  - Warengruppe: unterste Ebene (z.B. "Weizen A", "Gerste")

  Beziehungen sind eindeutig: Artikel → Warengruppe → Oberwarengruppe →
  Hauptwarengruppe. Erfassung in dieser Reihenfolge.

  Verwendung: Artikelstamm, Auswertungen/Selektion, Preisfindung, Statistik.
"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.core.uuid7 import uuid7

from app.api.v1.schemas.base import BaseSchema
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)


router = APIRouter(prefix="/stammdaten/warengruppen",
                   tags=["Stammdaten - Warengruppen"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class HauptwarengruppeCreate(BaseModel):
    gruppe_nr: str = Field(..., max_length=20)
    bezeichnung: str


class HauptwarengruppeOut(BaseModel):
    id: str
    gruppe_nr: str
    bezeichnung: str
    aktiv: bool
    created_at: datetime


class OberwarengruppeCreate(BaseModel):
    gruppe_nr: str = Field(..., max_length=20)
    bezeichnung: str
    haupt_id: str


class OberwarengruppeOut(BaseModel):
    id: str
    gruppe_nr: str
    bezeichnung: str
    haupt_id: str
    aktiv: bool
    created_at: datetime


class WarengruppeCreate(BaseModel):
    gruppe_nr: str = Field(..., max_length=20)
    bezeichnung: str
    ober_id: str
    mengeneinheitengruppe_nr: Optional[str] = Field(
        None, max_length=20, description="Vorschlag der Mengeneinheitengruppe fuer neue Artikel (leer = keiner)")


class WarengruppeOut(BaseModel):
    id: str
    gruppe_nr: str
    bezeichnung: str
    ober_id: str
    mengeneinheitengruppe_id: Optional[str] = None
    mengeneinheitengruppe_nr: Optional[str] = None
    aktiv: bool
    created_at: datetime


# Warengruppe samt Nummer des Mengeneinheitengruppen-Vorschlags (Spalten ohne Praefix bleiben eindeutig).
_WG_LESEN = ("SELECT w.*, (SELECT g.gruppe_nr FROM domain_shared.artikel_mengeneinheitengruppen g "
             "WHERE g.id = w.mengeneinheitengruppe_id) AS mengeneinheitengruppe_nr FROM domain_shared.warengruppen w")


def _me_gruppe_id(db, tenant_id: str, nr: Optional[str]) -> Optional[str]:
    from app.services.articles_service import mengeneinheitengruppe_id_zur_nummer

    return mengeneinheitengruppe_id_zur_nummer(db, tenant_id, nr)


class WarengruppeHierarchieOut(BaseModel):
    warengruppe: WarengruppeOut
    oberwarengruppe: OberwarengruppeOut
    hauptwarengruppe: HauptwarengruppeOut


# ── Hauptwarengruppen ─────────────────────────────────────────────────────────

@router.get("/haupt", response_model=list[HauptwarengruppeOut], summary="Hauptwarengruppen auflisten")
def list_hauptwarengruppen(
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    rows = db.execute(text("""
        SELECT * FROM domain_shared.hauptwarengruppen
        WHERE tenant_id = :tid AND aktiv = true ORDER BY gruppe_nr
    """), {"tid": tenant_id}).fetchall()
    return [HauptwarengruppeOut(**dict(r._mapping)) for r in rows]


@router.post("/haupt", response_model=HauptwarengruppeOut, status_code=201, summary="Hauptwarengruppe anlegen", dependencies=SCHREIBEN["STAMMDATEN"])
def create_hauptwarengruppe(
    payload: HauptwarengruppeCreate,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    if db.execute(text("""
        SELECT id FROM domain_shared.hauptwarengruppen
        WHERE tenant_id = :tid AND gruppe_nr = :nr
    """), {"tid": tenant_id, "nr": payload.gruppe_nr}).fetchone():
        raise HTTPException(409, f"Hauptwarengruppe {payload.gruppe_nr} bereits vorhanden.")
    new_id = uuid7()
    db.execute(text("""
        INSERT INTO domain_shared.hauptwarengruppen (id, tenant_id, gruppe_nr, bezeichnung)
        VALUES (:id, :tid, :nr, :bez)
    """), {"id": new_id, "tid": tenant_id, "nr": payload.gruppe_nr, "bez": payload.bezeichnung})
    db.commit()
    row = db.execute(text(
        "SELECT * FROM domain_shared.hauptwarengruppen WHERE id = :id"
    ), {"id": new_id}).fetchone()
    return HauptwarengruppeOut(**dict(row._mapping))


@router.put("/haupt/{gruppe_nr}", response_model=HauptwarengruppeOut, summary="Hauptwarengruppe aktualisieren", dependencies=SCHREIBEN["STAMMDATEN"])
def update_hauptwarengruppe(
    gruppe_nr: str,
    payload: HauptwarengruppeCreate,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    result = db.execute(text("""
        UPDATE domain_shared.hauptwarengruppen SET bezeichnung = :bez
        WHERE tenant_id = :tid AND gruppe_nr = :nr AND aktiv = true
    """), {"bez": payload.bezeichnung, "tid": tenant_id, "nr": gruppe_nr})
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(404, f"Hauptwarengruppe {gruppe_nr} nicht gefunden.")
    row = db.execute(text("""
        SELECT * FROM domain_shared.hauptwarengruppen WHERE tenant_id = :tid AND gruppe_nr = :nr
    """), {"tid": tenant_id, "nr": gruppe_nr}).fetchone()
    return HauptwarengruppeOut(**dict(row._mapping))


@router.delete("/haupt/{gruppe_nr}", summary="Hauptwarengruppe löschen",
    response_model=None, dependencies=SCHREIBEN["STAMMDATEN"])
def delete_hauptwarengruppe(
    gruppe_nr: str,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    db.execute(text("""
        UPDATE domain_shared.hauptwarengruppen SET aktiv = false
        WHERE tenant_id = :tid AND gruppe_nr = :nr
    """), {"tid": tenant_id, "nr": gruppe_nr})
    db.commit()
    return Response(status_code=204)


# ── Oberwarengruppen ──────────────────────────────────────────────────────────

@router.get("/ober", response_model=list[OberwarengruppeOut], summary="Oberwarengruppen auflisten")
def list_oberwarengruppen(
    haupt_id: Optional[str] = None,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    sql = "SELECT * FROM domain_shared.oberwarengruppen WHERE tenant_id = :tid AND aktiv = true"
    params: dict = {"tid": tenant_id}
    if haupt_id:
        sql += " AND haupt_id = :hid"
        params["hid"] = haupt_id
    sql += " ORDER BY gruppe_nr"
    rows = db.execute(text(sql), params).fetchall()
    return [OberwarengruppeOut(**dict(r._mapping)) for r in rows]


@router.post("/ober", response_model=OberwarengruppeOut, status_code=201, summary="Oberwarengruppe anlegen", dependencies=SCHREIBEN["STAMMDATEN"])
def create_oberwarengruppe(
    payload: OberwarengruppeCreate,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    if not db.execute(text("""
        SELECT id FROM domain_shared.hauptwarengruppen
        WHERE id = :hid AND tenant_id = :tid
    """), {"hid": payload.haupt_id, "tid": tenant_id}).fetchone():
        raise HTTPException(404, "Hauptwarengruppe nicht gefunden.")
    if db.execute(text("""
        SELECT id FROM domain_shared.oberwarengruppen
        WHERE tenant_id = :tid AND gruppe_nr = :nr
    """), {"tid": tenant_id, "nr": payload.gruppe_nr}).fetchone():
        raise HTTPException(409, f"Oberwarengruppe {payload.gruppe_nr} bereits vorhanden.")
    new_id = uuid7()
    db.execute(text("""
        INSERT INTO domain_shared.oberwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, haupt_id)
        VALUES (:id, :tid, :nr, :bez, :hid)
    """), {"id": new_id, "tid": tenant_id, "nr": payload.gruppe_nr,
           "bez": payload.bezeichnung, "hid": payload.haupt_id})
    db.commit()
    row = db.execute(text(
        "SELECT * FROM domain_shared.oberwarengruppen WHERE id = :id"
    ), {"id": new_id}).fetchone()
    return OberwarengruppeOut(**dict(row._mapping))


@router.put("/ober/{gruppe_nr}", response_model=OberwarengruppeOut, summary="Oberwarengruppe aktualisieren", dependencies=SCHREIBEN["STAMMDATEN"])
def update_oberwarengruppe(
    gruppe_nr: str,
    payload: OberwarengruppeCreate,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    result = db.execute(text("""
        UPDATE domain_shared.oberwarengruppen SET bezeichnung = :bez, haupt_id = :hid
        WHERE tenant_id = :tid AND gruppe_nr = :nr AND aktiv = true
    """), {"bez": payload.bezeichnung, "hid": payload.haupt_id, "tid": tenant_id, "nr": gruppe_nr})
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(404, f"Oberwarengruppe {gruppe_nr} nicht gefunden.")
    row = db.execute(text("""
        SELECT * FROM domain_shared.oberwarengruppen WHERE tenant_id = :tid AND gruppe_nr = :nr
    """), {"tid": tenant_id, "nr": gruppe_nr}).fetchone()
    return OberwarengruppeOut(**dict(row._mapping))


@router.delete("/ober/{gruppe_nr}", summary="Oberwarengruppe löschen",
    response_model=None, dependencies=SCHREIBEN["STAMMDATEN"])
def delete_oberwarengruppe(
    gruppe_nr: str,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    db.execute(text("""
        UPDATE domain_shared.oberwarengruppen SET aktiv = false
        WHERE tenant_id = :tid AND gruppe_nr = :nr
    """), {"tid": tenant_id, "nr": gruppe_nr})
    db.commit()
    return Response(status_code=204)


# ── Warengruppen ──────────────────────────────────────────────────────────────

@router.get("", response_model=list[WarengruppeOut], summary="Warengruppen auflisten")
def list_warengruppen(
    ober_id: Optional[str] = None,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    sql = _WG_LESEN + " WHERE tenant_id = :tid AND aktiv = true"
    params: dict = {"tid": tenant_id}
    if ober_id:
        sql += " AND ober_id = :oid"
        params["oid"] = ober_id
    sql += " ORDER BY gruppe_nr"
    rows = db.execute(text(sql), params).fetchall()
    return [WarengruppeOut(**dict(r._mapping)) for r in rows]


class ArtikelOhneWarengruppe(BaseModel):
    id: str
    article_number: str
    name: str
    kontierungsgruppe: Optional[str] = None


@router.get("/klaerfaelle/artikel", response_model=list[ArtikelOhneWarengruppe],
            summary="Klaerliste: Artikel ohne Warengruppe")
def artikel_ohne_warengruppe(limit: int = Query(500, ge=1, le=5000), db=Depends(get_db),
                             tenant_id: str = Depends(get_tenant_id)):
    """Lebende Artikel ohne Warengruppe - darunter die, deren Altwert die Migration nicht eindeutig zuordnen konnte."""
    zeilen = db.execute(text(
        "SELECT id, article_number, name, warengruppe FROM domain_inventory.articles "
        "WHERE tenant_id = :t AND deleted_at IS NULL AND warengruppe_id IS NULL ORDER BY article_number LIMIT :n"),
        {"t": tenant_id, "n": limit}).fetchmany(limit)
    return [ArtikelOhneWarengruppe(id=str(i), article_number=str(nr), name=str(n or ""), kontierungsgruppe=wg)
            for i, nr, n, wg in zeilen]


@router.get("/{gruppe_nr}", response_model=WarengruppeOut, summary="Warengruppe abrufen")
def get_warengruppe(gruppe_nr: str, db=Depends(get_db), tenant_id: str = Depends(get_tenant_id)):
    row = db.execute(text("""
        SELECT w.*, (SELECT g.gruppe_nr FROM domain_shared.artikel_mengeneinheitengruppen g
                       WHERE g.id = w.mengeneinheitengruppe_id) AS mengeneinheitengruppe_nr
          FROM domain_shared.warengruppen w
        WHERE tenant_id = :tid AND (id::text = :nr OR gruppe_nr = :nr) AND aktiv = true
    """), {"tid": tenant_id, "nr": gruppe_nr}).fetchone()
    if row is None:
        raise HTTPException(404, "Warengruppe nicht gefunden.")
    return WarengruppeOut(**dict(row._mapping))


@router.post("", response_model=WarengruppeOut, status_code=201, summary="Warengruppe anlegen", dependencies=SCHREIBEN["STAMMDATEN"])
def create_warengruppe(
    payload: WarengruppeCreate,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    if not db.execute(text("""
        SELECT id FROM domain_shared.oberwarengruppen
        WHERE id = :oid AND tenant_id = :tid
    """), {"oid": payload.ober_id, "tid": tenant_id}).fetchone():
        raise HTTPException(404, "Oberwarengruppe nicht gefunden.")
    if db.execute(text("""
        SELECT id FROM domain_shared.warengruppen
        WHERE tenant_id = :tid AND gruppe_nr = :nr
    """), {"tid": tenant_id, "nr": payload.gruppe_nr}).fetchone():
        raise HTTPException(409, f"Warengruppe {payload.gruppe_nr} bereits vorhanden.")
    new_id = uuid7()
    db.execute(text("""
        INSERT INTO domain_shared.warengruppen (id, tenant_id, gruppe_nr, bezeichnung, ober_id, mengeneinheitengruppe_id)
        VALUES (:id, :tid, :nr, :bez, :oid, :meg)
    """), {"id": new_id, "tid": tenant_id, "nr": payload.gruppe_nr,
           "bez": payload.bezeichnung, "oid": payload.ober_id,
           "meg": _me_gruppe_id(db, tenant_id, payload.mengeneinheitengruppe_nr)})
    db.commit()
    row = db.execute(text("""
        SELECT w.*, (SELECT g.gruppe_nr FROM domain_shared.artikel_mengeneinheitengruppen g
                       WHERE g.id = w.mengeneinheitengruppe_id) AS mengeneinheitengruppe_nr
          FROM domain_shared.warengruppen w WHERE id = :id
    """), {"id": new_id}).fetchone()
    return WarengruppeOut(**dict(row._mapping))


@router.put("/{gruppe_nr}", response_model=WarengruppeOut, summary="Warengruppe aktualisieren", dependencies=SCHREIBEN["STAMMDATEN"])
def update_warengruppe(
    gruppe_nr: str,
    payload: WarengruppeCreate,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    # Die Oberwarengruppe muss zum Mandanten gehoeren (bis 20.10.2026 nur bei der Anlage geprueft).
    if not db.execute(text("""
        SELECT id FROM domain_shared.oberwarengruppen WHERE id = :oid AND tenant_id = :tid
    """), {"oid": payload.ober_id, "tid": tenant_id}).fetchone():
        raise HTTPException(404, "Oberwarengruppe nicht gefunden.")
    result = db.execute(text("""
        UPDATE domain_shared.warengruppen SET bezeichnung = :bez, ober_id = :oid
        WHERE tenant_id = :tid AND gruppe_nr = :nr AND aktiv = true
    """), {"bez": payload.bezeichnung, "oid": payload.ober_id, "tid": tenant_id, "nr": gruppe_nr})
    if "mengeneinheitengruppe_nr" in payload.model_fields_set:  # nicht gesendet = Vorschlag bleibt
        db.execute(text("UPDATE domain_shared.warengruppen SET mengeneinheitengruppe_id = :meg "
                        "WHERE tenant_id = :tid AND gruppe_nr = :nr"),
                   {"meg": _me_gruppe_id(db, tenant_id, payload.mengeneinheitengruppe_nr), "tid": tenant_id,
                    "nr": gruppe_nr})
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(404, f"Warengruppe {gruppe_nr} nicht gefunden.")
    row = db.execute(text("""
        SELECT w.*, (SELECT g.gruppe_nr FROM domain_shared.artikel_mengeneinheitengruppen g
                       WHERE g.id = w.mengeneinheitengruppe_id) AS mengeneinheitengruppe_nr
          FROM domain_shared.warengruppen w
         WHERE tenant_id = :tid AND gruppe_nr = :nr
    """), {"tid": tenant_id, "nr": gruppe_nr}).fetchone()
    return WarengruppeOut(**dict(row._mapping))


@router.delete("/{gruppe_nr}", summary="Warengruppe löschen",
    response_model=None, dependencies=SCHREIBEN["STAMMDATEN"])
def delete_warengruppe(
    gruppe_nr: str,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    result = db.execute(text("""
        UPDATE domain_shared.warengruppen SET aktiv = false
        WHERE tenant_id = :tid AND gruppe_nr = :nr AND aktiv = true
    """), {"tid": tenant_id, "nr": gruppe_nr})
    db.commit()
    if result.rowcount == 0:  # vorher 204 auch fuer unbekannte Gruppen
        raise HTTPException(404, f"Warengruppe {gruppe_nr} nicht gefunden.")
    return Response(status_code=204)


@router.get("/{gruppe_nr}/hierarchie", response_model=WarengruppeHierarchieOut, summary="Warengruppe hierarchie abrufen")
def get_warengruppe_hierarchie(
    gruppe_nr: str,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    """Gibt Warengruppe mit vollständiger Hierarchie zurück."""
    wg = db.execute(text("""
        SELECT w.*, (SELECT g.gruppe_nr FROM domain_shared.artikel_mengeneinheitengruppen g
                       WHERE g.id = w.mengeneinheitengruppe_id) AS mengeneinheitengruppe_nr
          FROM domain_shared.warengruppen w
        WHERE tenant_id = :tid AND gruppe_nr = :nr
    """), {"tid": tenant_id, "nr": gruppe_nr}).fetchone()
    if not wg:
        raise HTTPException(404, "Warengruppe nicht gefunden.")
    ow = db.execute(text(
        "SELECT * FROM domain_shared.oberwarengruppen WHERE id = :id"
    ), {"id": wg.ober_id}).fetchone()
    hw = db.execute(text(
        "SELECT * FROM domain_shared.hauptwarengruppen WHERE id = :id"
    ), {"id": ow.haupt_id}).fetchone()
    return WarengruppeHierarchieOut(
        warengruppe=WarengruppeOut(**dict(wg._mapping)),
        oberwarengruppe=OberwarengruppeOut(**dict(ow._mapping)),
        hauptwarengruppe=HauptwarengruppeOut(**dict(hw._mapping)),
    )
