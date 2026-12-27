"""Geschäftsjahre, FiBu-Perioden und Periodische Buchungen.

Fachlicher Hintergrund (Referenz-ERP Wissensbasis, Domain 03 FIBU):
  Geschäftsjahre [JAHR]: Definieren das Wirtschaftsjahr mit Beginn/Ende,
  Datumsgrenzen für Buchungen, Warndatumsbereich und Perioden (12 Ware + 12 FiBu
  plus Eröffnung/Abschluss). Journal-Nummernkreis je Geschäftsjahr.

  Perioden: 1–12 = Normalperioden, 0 = Eröffnungsperiode, 13 = Abschlussperiode.
  Gesperrte Perioden akzeptieren keine weiteren Buchungen.

  Periodische Buchungen [FIWIEBU]: Wiederkehrende FIBU-Buchungen (Miete, Versicherung,
  Abschreibung etc.) mit Intervall (monatlich/quartalsweise/halbjaehrlich/jaehrlich).
  Parameter "alle Belege erzeugen" ermöglicht, alle ausstehenden Buchungen bis zum
  Abgrenzungsdatum in einem Lauf zu erstellen.
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text

from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.core.uuid7 import uuid7

from app.api.v1.schemas.base import BaseSchema
from app.api.v1.schemas.fibu_geschaeftsjahre_schemas import FibuGeschaeftsjahreOut


from app.auth.finance_roles import finance_admin, finance_read, finance_write
from app.core.exceptions import ConflictError
from app.finance.geschaeftsjahr import pruefe_grenzen

router = APIRouter(prefix="/fibu/geschaeftsjahre",
                   tags=["FIBU - Geschäftsjahre & Periodische Buchungen"])

INTERVALLE = ("monatlich", "quartalsweise", "halbjaehrlich", "jaehrlich")


# ── Schemas ───────────────────────────────────────────────────────────────────

class GeschaeftsjahreCreate(BaseModel):
    jahr_nr: int = Field(..., ge=1990, le=2100)
    bezeichnung: str
    datum_beginn: date
    datum_ende: date
    kleinstes_datum: Optional[date] = None
    groesstes_datum: Optional[date] = None
    warndatum_von: Optional[date] = None
    warndatum_bis: Optional[date] = None
    anzahl_perioden_ware: Optional[int] = Field(
        default=None, ge=1, le=12, description="Folgt aus Beginn und Ende; abweichende Angabe wird abgewiesen.")
    anzahl_perioden_fibu: Optional[int] = Field(
        default=None, ge=1, le=12, description="Folgt aus Beginn und Ende; abweichende Angabe wird abgewiesen.")
    journal_nummernkreis: Optional[str] = None

    @model_validator(mode="after")
    def validate_datum(self) -> "GeschaeftsjahreCreate":
        """Dieselben Regeln, nach denen Bilanz, BWA und Saldenvortrag das Jahr spaeter lesen (app/finance/geschaeftsjahr).

        Bis 27.12.2026 nahm die Maske jedes Datumspaar an; erst der Bericht wies ein Jahr vom 15. bis 14. ab.
        """
        if self.datum_ende <= self.datum_beginn:
            raise ValueError("datum_ende muss nach datum_beginn liegen.")
        try:
            gj = pruefe_grenzen(self.jahr_nr, self.datum_beginn, self.datum_ende)
        except ConflictError as exc:
            raise ValueError(str(exc)) from exc
        if self.jahr_nr not in (self.datum_beginn.year, self.datum_ende.year):
            raise ValueError(f"Jahr {self.jahr_nr} passt nicht zu {self.datum_beginn:%d.%m.%Y} - "
                             f"{self.datum_ende:%d.%m.%Y}: es ist das Jahr des Beginns oder des Endes.")
        monate = len(gj.perioden)
        for feld in ("anzahl_perioden_ware", "anzahl_perioden_fibu"):
            wert = getattr(self, feld)
            if wert is not None and wert != monate:
                raise ValueError(f"{feld} = {wert}, das Jahr umfasst aber {monate} Monate.")
            setattr(self, feld, monate)
        for von, bis in (("kleinstes_datum", "groesstes_datum"), ("warndatum_von", "warndatum_bis")):
            if getattr(self, von) and getattr(self, bis) and getattr(self, von) > getattr(self, bis):
                raise ValueError(f"{von} liegt nach {bis}.")
        return self


class GeschaeftsjahreOut(BaseModel):
    id: str
    jahr_nr: int
    bezeichnung: str
    datum_beginn: date
    datum_ende: date
    kleinstes_datum: Optional[date]
    groesstes_datum: Optional[date]
    warndatum_von: Optional[date]
    warndatum_bis: Optional[date]
    anzahl_perioden_ware: int
    anzahl_perioden_fibu: int
    journal_nummernkreis: Optional[str]
    status: str
    created_at: datetime


class FibuPeriodeOut(BaseModel):
    id: str
    jahr_nr: int
    periode_nr: int
    bezeichnung: Optional[str]
    datum_von: date
    datum_bis: date
    typ: str
    gesperrt: bool
    created_at: datetime


class PeriodeGesperrtOut(BaseModel):
    jahr_nr: int
    periode_nr: int
    gesperrt: bool


class PeriodischeBuchungCreate(BaseModel):
    bezeichnung: str
    soll_konto: str = Field(..., max_length=20)
    haben_konto: str = Field(..., max_length=20)
    betrag_eur: Decimal = Field(..., gt=0)
    buchungstext: Optional[str] = None
    intervall: str = Field(..., description="monatlich, quartalsweise, halbjaehrlich, jaehrlich")
    naechste_buchung: Optional[date] = None
    buchung_bis: Optional[date] = None
    alle_belege_erzeugen: bool = False

    def model_post_init(self, __context):
        if self.intervall not in INTERVALLE:
            raise ValueError(f"intervall muss eines von {INTERVALLE} sein.")


class PeriodischeBuchungOut(BaseModel):
    id: str
    bezeichnung: str
    soll_konto: str
    haben_konto: str
    betrag_eur: Decimal
    buchungstext: Optional[str]
    intervall: str
    naechste_buchung: Optional[date]
    buchung_bis: Optional[date]
    alle_belege_erzeugen: bool
    anzahl_erzeugte_belege: int
    letzter_beleg_datum: Optional[date]
    aktiv: bool
    created_at: datetime


_SQL_GJ_VORHANDEN = text(
    "SELECT id FROM domain_shared.fibu_geschaeftsjahre WHERE tenant_id = :tid AND jahr_nr = :jr")
_SQL_GJ_UEBERSCHNEIDUNG = text(
    "SELECT jahr_nr, datum_beginn, datum_ende FROM domain_shared.fibu_geschaeftsjahre "
    "WHERE tenant_id = :tid AND datum_beginn <= :ende AND datum_ende >= :beginn ORDER BY datum_beginn LIMIT 1")


def _monatsletzter(jahr: int, monat: int) -> date:
    from calendar import monthrange

    return date(jahr, monat, monthrange(jahr, monat)[1])


# ── Geschäftsjahre ────────────────────────────────────────────────────────────

@router.get("", response_model=list[GeschaeftsjahreOut], summary="Geschaeftsjahre auflisten", dependencies=[Depends(finance_read)])
def list_geschaeftsjahre(
    status: Optional[str] = Query(None),
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    sql = "SELECT * FROM domain_shared.fibu_geschaeftsjahre WHERE tenant_id = :tid"
    params: dict = {"tid": tenant_id}
    if status:
        sql += " AND status = :status"
        params["status"] = status
    sql += " ORDER BY jahr_nr DESC"
    rows = db.execute(text(sql), params).fetchall()
    return [GeschaeftsjahreOut(**dict(r._mapping)) for r in rows]


@router.get("/detail/{jahr_id}", response_model=GeschaeftsjahreOut, summary="Geschaeftsjahr abrufen", dependencies=[Depends(finance_read)])
def get_geschaeftsjahr(jahr_id: str, db=Depends(get_db), tenant_id: str = Depends(get_tenant_id)):
    row = db.execute(text("""
        SELECT * FROM domain_shared.fibu_geschaeftsjahre
        WHERE tenant_id = :tid AND (id::text = :ref OR jahr_nr::text = :ref)
    """), {"tid": tenant_id, "ref": jahr_id}).fetchone()
    if row is None:
        raise HTTPException(404, "Geschaeftsjahr nicht gefunden.")
    return GeschaeftsjahreOut(**dict(row._mapping))


@router.post("", response_model=GeschaeftsjahreOut, status_code=201, summary="Geschaeftsjahr anlegen", dependencies=[Depends(finance_admin)])
def create_geschaeftsjahr(
    payload: GeschaeftsjahreCreate,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    existing = db.execute(_SQL_GJ_VORHANDEN, {"tid": tenant_id, "jr": payload.jahr_nr}).fetchone()
    if existing:
        raise HTTPException(409, f"Geschäftsjahr {payload.jahr_nr} bereits vorhanden.")
    ueberschneidung = db.execute(_SQL_GJ_UEBERSCHNEIDUNG, {
        "tid": tenant_id, "beginn": payload.datum_beginn, "ende": payload.datum_ende}).fetchone()
    if ueberschneidung:
        nr, beginn, ende = ueberschneidung
        raise HTTPException(409, f"Überschneidet sich mit Geschäftsjahr {nr} ({beginn:%d.%m.%Y} - {ende:%d.%m.%Y}); "
                                 "ein Tag gehört zu genau einem Geschäftsjahr.")
    gj = pruefe_grenzen(payload.jahr_nr, payload.datum_beginn, payload.datum_ende)

    new_id = uuid7()
    db.execute(text("""
        INSERT INTO domain_shared.fibu_geschaeftsjahre
            (id, tenant_id, jahr_nr, bezeichnung, datum_beginn, datum_ende,
             kleinstes_datum, groesstes_datum, warndatum_von, warndatum_bis,
             anzahl_perioden_ware, anzahl_perioden_fibu,
             journal_nummernkreis, status)
        VALUES (:id, :tid, :jr, :bez, :dbeg, :dend, :kdatum, :gdatum,
                :wvon, :wbis, :pware, :pfibu, :jnk, 'offen')
    """), {
        "id": new_id, "tid": tenant_id, "jr": payload.jahr_nr,
        "bez": payload.bezeichnung, "dbeg": payload.datum_beginn,
        "dend": payload.datum_ende, "kdatum": payload.kleinstes_datum,
        "gdatum": payload.groesstes_datum, "wvon": payload.warndatum_von,
        "wbis": payload.warndatum_bis, "pware": payload.anzahl_perioden_ware,
        "pfibu": payload.anzahl_perioden_fibu,
        "jnk": payload.journal_nummernkreis,
    })
    # Je Monat des Geschaeftsjahres eine Periode, nummeriert ab 1 (01.07.-30.06.: Periode 1 = Juli).
    # Bis 27.12.2026 entstanden stets Januar bis Dezember von jahr_nr - beim abweichenden Jahr die falschen Monate.
    for nr, periode in enumerate(gj.perioden, start=1):
        jahr, monat = (int(x) for x in periode.split("-"))
        p_id = uuid7()
        db.execute(text("""
            INSERT INTO domain_shared.fibu_perioden
                (id, tenant_id, jahr_nr, periode_nr, bezeichnung,
                 datum_von, datum_bis, typ, gesperrt)
            VALUES (:id, :tid, :jr, :pnr, :bez, :von, :bis, 'normal', false)
        """), {
            "id": p_id, "tid": tenant_id, "jr": payload.jahr_nr,
            "pnr": nr,
            "bez": f"{jahr}/{monat:02d}",
            "von": date(jahr, monat, 1),
            "bis": _monatsletzter(jahr, monat),
        })
    db.commit()
    row = db.execute(text(
        "SELECT * FROM domain_shared.fibu_geschaeftsjahre WHERE id = :id"
    ), {"id": new_id}).fetchone()
    return GeschaeftsjahreOut(**dict(row._mapping))


@router.get("/{jahr_nr}/perioden", response_model=list[FibuPeriodeOut], summary="Perioden auflisten", dependencies=[Depends(finance_read)])
def list_perioden(
    jahr_nr: int,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    rows = db.execute(text("""
        SELECT * FROM domain_shared.fibu_perioden
        WHERE tenant_id = :tid AND jahr_nr = :jr
        ORDER BY periode_nr
    """), {"tid": tenant_id, "jr": jahr_nr}).fetchall()
    return [FibuPeriodeOut(**dict(r._mapping)) for r in rows]


@router.patch("/{jahr_nr}/perioden/{periode_nr}/sperren", summary="Sperren periode",
    response_model=PeriodeGesperrtOut, dependencies=[Depends(finance_admin)])
def periode_sperren(
    jahr_nr: int,
    periode_nr: int,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    """Fibu-Periode sperren — keine weiteren Buchungen möglich."""
    getroffen = db.execute(text("""
        UPDATE domain_shared.fibu_perioden
        SET gesperrt = true
        WHERE tenant_id = :tid AND jahr_nr = :jr AND periode_nr = :pnr
    """), {"tid": tenant_id, "jr": jahr_nr, "pnr": periode_nr}).rowcount
    if not getroffen:
        db.rollback()
        raise HTTPException(404, f"Periode {periode_nr} des Geschaeftsjahres {jahr_nr} nicht gefunden.")
    db.commit()
    return {"jahr_nr": jahr_nr, "periode_nr": periode_nr, "gesperrt": True}


# ── Periodische Buchungen ─────────────────────────────────────────────────────

@router.get("/periodisch", response_model=list[PeriodischeBuchungOut], summary="Periodische buchungen auflisten", dependencies=[Depends(finance_read)])
def list_periodische_buchungen(
    nur_aktive: bool = Query(True),
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    sql = "SELECT * FROM domain_shared.fibu_periodische_buchungen WHERE tenant_id = :tid"
    params: dict = {"tid": tenant_id}
    if nur_aktive:
        sql += " AND aktiv = true"
    sql += " ORDER BY bezeichnung"
    rows = db.execute(text(sql), params).fetchall()
    return [PeriodischeBuchungOut(**dict(r._mapping)) for r in rows]


@router.post("/periodisch", response_model=PeriodischeBuchungOut, status_code=201, summary="Periodische buchung anlegen", dependencies=[Depends(finance_write)])
def create_periodische_buchung(
    payload: PeriodischeBuchungCreate,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    new_id = uuid7()
    db.execute(text("""
        INSERT INTO domain_shared.fibu_periodische_buchungen
            (id, tenant_id, bezeichnung, soll_konto, haben_konto, betrag_eur,
             buchungstext, intervall, naechste_buchung, buchung_bis,
             alle_belege_erzeugen, anzahl_erzeugte_belege, aktiv)
        VALUES (:id, :tid, :bez, :sk, :hk, :betrag, :btext, :iv,
                :nbuch, :bbis, :alle, 0, true)
    """), {
        "id": new_id, "tid": tenant_id, "bez": payload.bezeichnung,
        "sk": payload.soll_konto, "hk": payload.haben_konto,
        "betrag": payload.betrag_eur, "btext": payload.buchungstext,
        "iv": payload.intervall, "nbuch": payload.naechste_buchung,
        "bbis": payload.buchung_bis, "alle": payload.alle_belege_erzeugen,
    })
    db.commit()
    row = db.execute(text(
        "SELECT * FROM domain_shared.fibu_periodische_buchungen WHERE id = :id"
    ), {"id": new_id}).fetchone()
    return PeriodischeBuchungOut(**dict(row._mapping))


@router.post("/periodisch/{buchung_id}/ausfuehren", summary="Buchung ausfuehren periodische",
    response_model=FibuGeschaeftsjahreOut, dependencies=[Depends(finance_write)])
def periodische_buchung_ausfuehren(
    buchung_id: str,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    """Periodische Buchung ausführen — erzeugt Buchungsbeleg(e) bis heute/Abgrenzungsdatum.

    Bei alle_belege_erzeugen=True werden alle ausstehenden Perioden auf einmal erzeugt.
    """
    row = db.execute(text("""
        SELECT * FROM domain_shared.fibu_periodische_buchungen
        WHERE id = :id AND tenant_id = :tid AND aktiv = true
    """), {"id": buchung_id, "tid": tenant_id}).fetchone()
    if not row:
        raise HTTPException(404, "Periodische Buchung nicht gefunden oder inaktiv.")

    b = dict(row._mapping)
    heute = date.today()
    abgrenzung = b.get("buchung_bis") or heute
    naechste = b.get("naechste_buchung") or heute

    if naechste > min(heute, abgrenzung):
        return {"erzeugte_belege": 0, "hinweis": "Keine ausstehenden Buchungen."}

    # Berechne wie viele Buchungen ausgeführt werden
    erzeugte = 0
    current_datum = naechste
    belege_daten = []

    while current_datum <= min(heute, abgrenzung):
        belege_daten.append(current_datum)
        erzeugte += 1
        # Nächstes Buchungsdatum berechnen
        if b["intervall"] == "monatlich":
            monat = current_datum.month + 1
            jahr = current_datum.year + (monat - 1) // 12
            monat = ((monat - 1) % 12) + 1
            current_datum = current_datum.replace(year=jahr, month=monat)
        elif b["intervall"] == "quartalsweise":
            monat = current_datum.month + 3
            jahr = current_datum.year + (monat - 1) // 12
            monat = ((monat - 1) % 12) + 1
            current_datum = current_datum.replace(year=jahr, month=monat)
        elif b["intervall"] == "halbjaehrlich":
            monat = current_datum.month + 6
            jahr = current_datum.year + (monat - 1) // 12
            monat = ((monat - 1) % 12) + 1
            current_datum = current_datum.replace(year=jahr, month=monat)
        else:  # jaehrlich
            current_datum = current_datum.replace(year=current_datum.year + 1)

        if not b.get("alle_belege_erzeugen"):
            break  # Nur einen Beleg auf einmal

    db.execute(text("""
        UPDATE domain_shared.fibu_periodische_buchungen
        SET anzahl_erzeugte_belege = anzahl_erzeugte_belege + :anz,
            letzter_beleg_datum = :letzter,
            naechste_buchung = :naechste
        WHERE id = :id
    """), {
        "id": buchung_id,
        "anz": erzeugte,
        "letzter": belege_daten[-1] if belege_daten else None,
        "naechste": current_datum,
    })
    db.commit()
    return {
        "erzeugte_belege": erzeugte,
        "buchungsdaten": [str(d) for d in belege_daten],
        "naechste_buchung": str(current_datum),
        "betrag_eur": float(b["betrag_eur"]),
        "soll_konto": b["soll_konto"],
        "haben_konto": b["haben_konto"],
    }


@router.delete("/periodisch/{buchung_id}", summary="Periodische buchung löschen",
    response_model=None, dependencies=[Depends(finance_admin)])
def delete_periodische_buchung(
    buchung_id: str,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    db.execute(text("""
        UPDATE domain_shared.fibu_periodische_buchungen SET aktiv = false
        WHERE id = :id AND tenant_id = :tid
    """), {"id": buchung_id, "tid": tenant_id})
    db.commit()
    return Response(status_code=204)
