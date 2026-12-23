"""Begruendete Festlegung des Kz-42-Meldemonats bei Abweichung von der Belegkette (Abnahme 23.12.2026, Grenze 2).

Weicht der Meldemonat eines ZM-Nachweises im Dreiecksgeschaeft von den Ausfuehrungsmonaten der Belegkette
(Lieferschein, Liefertermin) ab, ist das ein steuerlich relevanter Klaerungsfall, der die Uebermittlung sperrt
(``voranmeldung._kz42_dreieck``). Er loest sich nur durch eine **begruendete Festlegung**:

* Antrag mit Begruendung und Nachweisreferenz (Benutzer-ID und Zeitstempel werden festgehalten).
* Freigabe durch eine **andere** Person (Vier-Augen; zusaetzlich als Pruefbedingung in der Datenbank).
* Gebunden an die Fassung des Nachweises und die Ausfuehrungsmonate zum Zeitpunkt des Antrags: Aendert sich der
  Nachweis (Berichtigung nach § 18b UStG) oder die Belegkette, entsteht der Klaerungsfall neu.
* Historische Nachweise werden nie ueberschrieben: Ein anderer Monat als der des Nachweises verlangt zuerst eine
  Berichtigung des Nachweises; die Festlegung bestaetigt nur den massgeblichen Monat.

Die Tabelle wird nur fortgeschrieben (Trigger ``zm_meldemonat_festlegung_fest``).
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError

_SQL_NACHWEIS = """
    SELECT n.position_id, i.header_id::text AS header_id, COALESCE(b.version, 0) AS fassung,
           COALESCE(b.meldeart, n.meldeart) AS meldeart, COALESCE(b.meldemonat, n.meldemonat) AS meldemonat
    FROM domain_erp.zm_belegnachweise n
    JOIN domain_docflow.document_items i ON i.tenant_id = n.tenant_id AND i.id = n.position_id
    LEFT JOIN LATERAL (
        SELECT version, meldeart, meldemonat FROM domain_erp.zm_belegberichtigungen
        WHERE tenant_id = n.tenant_id AND position_id = n.position_id ORDER BY version DESC LIMIT 1
    ) b ON true
    WHERE n.tenant_id = :t AND n.position_id = :p
"""

_SPALTEN = ("id::text AS id, position_id, nachweis_fassung, meldemonat, ausfuehrungsmonate, begruendung, "
            "nachweisreferenz, beantragt_von, beantragt_am, freigegeben_von, freigegeben_am")


class FestlegungIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    position_id: str = Field(min_length=1, max_length=36)
    meldemonat: str = Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")
    begruendung: str = Field(min_length=10, max_length=2000)
    nachweisreferenz: str = Field(min_length=1, max_length=500)


class Festlegung(BaseModel):
    id: str
    position_id: str
    nachweis_fassung: int
    meldemonat: str
    ausfuehrungsmonate: str
    begruendung: str
    nachweisreferenz: str
    beantragt_von: str
    beantragt_am: datetime
    freigegeben_von: str | None = None
    freigegeben_am: datetime | None = None
    #: Meldemonat und Ausfuehrungsmonate - die Zeitraeume, deren Voranmeldung die Festlegung beruehrt.
    betroffene_monate: list[str] = []


def ausfuehrungsmonate(db: Session, tenant_id: str, header_id: str) -> list[str]:
    from app.finance.steuerfindung.voranmeldung import _SQL_KZ42_AUSFUEHRUNG

    return sorted({str(r["monat"]) for r in db.execute(text(_SQL_KZ42_AUSFUEHRUNG),
                                                       {"t": tenant_id, "koepfe": [header_id]}).mappings()})


def _sperre(db: Session, tenant_id: str) -> None:
    # Dieselbe Sperre wie jede ZM-Aenderung und die Uebermittlung der Voranmeldung.
    from app.finance.steuerfindung.zusammenfassende_meldung import _sperre as zm_sperre

    zm_sperre(db, tenant_id)


def _nachweis(db: Session, tenant_id: str, position_id: str) -> dict[str, Any]:
    nachweis = db.execute(text(_SQL_NACHWEIS), {"t": tenant_id, "p": position_id}).mappings().one_or_none()
    if nachweis is None or nachweis["meldeart"] != "dreieck":
        raise EntityNotFoundError("ZM-Nachweis im Dreiecksgeschaeft", position_id)
    return dict(nachweis)


def _antwort(row: Any) -> Festlegung:
    werte = dict(row)
    monate = {werte["meldemonat"], *filter(None, str(werte["ausfuehrungsmonate"]).split(","))}
    return Festlegung(**werte, betroffene_monate=sorted(monate))


def beantragen(db: Session, tenant_id: str, daten: FestlegungIn, akteur: str) -> Festlegung:
    _sperre(db, tenant_id)
    nachweis = _nachweis(db, tenant_id, daten.position_id)
    if daten.meldemonat != nachweis["meldemonat"]:
        raise ValidationFailedError(
            f"Der Nachweis nennt {nachweis['meldemonat']}. Ein anderer Meldemonat verlangt zuerst eine Berichtigung des "
            "Nachweises (§ 18b UStG); historische Nachweise werden nicht ueberschrieben.")
    monate = ausfuehrungsmonate(db, tenant_id, nachweis["header_id"])
    if not monate or daten.meldemonat in monate:
        raise ValidationFailedError("Der Meldemonat weicht nicht von der Belegkette ab - keine Festlegung noetig.")
    try:
        with db.begin_nested():
            row = db.execute(text(f"""
                INSERT INTO domain_erp.zm_meldemonat_festlegungen
                    (id, tenant_id, position_id, nachweis_fassung, meldemonat, ausfuehrungsmonate, begruendung,
                     nachweisreferenz, beantragt_von)
                VALUES (:id, :t, :p, :f, :m, :a, :b, :n, :wer) RETURNING {_SPALTEN}
            """), {"id": str(uuid.uuid4()), "t": tenant_id, "p": daten.position_id, "f": nachweis["fassung"],  # nosec B608  # reviewed-safe: Spaltenliste ist ein Code-Literal
                   "m": daten.meldemonat, "a": ",".join(monate), "b": daten.begruendung,
                   "n": daten.nachweisreferenz, "wer": akteur}).mappings().one()
    except IntegrityError as exc:
        raise ConflictError("Fuer diese Fassung des Nachweises besteht bereits eine Festlegung.") from exc
    return _antwort(row)


def freigeben(db: Session, tenant_id: str, festlegung_id: str, akteur: str) -> Festlegung:
    _sperre(db, tenant_id)
    row = db.execute(text(f"SELECT {_SPALTEN} FROM domain_erp.zm_meldemonat_festlegungen "  # nosec B608  # reviewed-safe: Spaltenliste ist ein Code-Literal
                          "WHERE tenant_id = :t AND id::text = :id FOR UPDATE"),
                     {"t": tenant_id, "id": festlegung_id}).mappings().one_or_none()
    if row is None:
        raise EntityNotFoundError("Meldemonat-Festlegung", festlegung_id)
    if row["freigegeben_von"]:
        raise ConflictError("Die Festlegung ist bereits freigegeben.")
    if row["beantragt_von"] == akteur:
        raise ValidationFailedError("Vier-Augen-Prinzip: Antrag und Freigabe durch verschiedene Personen.")
    nachweis = _nachweis(db, tenant_id, row["position_id"])
    if (nachweis["fassung"], nachweis["meldemonat"]) != (row["nachweis_fassung"], row["meldemonat"]) or \
            ",".join(ausfuehrungsmonate(db, tenant_id, nachweis["header_id"])) != row["ausfuehrungsmonate"]:
        raise ConflictError("Nachweis oder Belegkette haben sich seit dem Antrag geaendert - neu beantragen.")
    neu = db.execute(text(f"""
        UPDATE domain_erp.zm_meldemonat_festlegungen SET freigegeben_von = :wer, freigegeben_am = now()
        WHERE tenant_id = :t AND id::text = :id RETURNING {_SPALTEN}
    """), {"t": tenant_id, "id": festlegung_id, "wer": akteur}).mappings().one()  # nosec B608  # reviewed-safe: Spaltenliste ist ein Code-Literal
    return _antwort(neu)


def liste(db: Session, tenant_id: str, limit: int = 200) -> list[Festlegung]:
    return [_antwort(r) for r in db.execute(text(
        f"SELECT {_SPALTEN} FROM domain_erp.zm_meldemonat_festlegungen WHERE tenant_id = :t "  # nosec B608  # reviewed-safe: Spaltenliste ist ein Code-Literal
        "ORDER BY beantragt_am DESC LIMIT :n"), {"t": tenant_id, "n": limit}).mappings().fetchmany(limit)]


def freigegeben(db: Session, tenant_id: str) -> dict[tuple[str, int, str], str]:
    """(Position, Nachweisfassung, Meldemonat) -> Ausfuehrungsmonate zum Antrag, nur freigegebene Festlegungen."""
    return {(str(r[0]), int(r[1]), str(r[2])): str(r[3]) for r in db.execute(text(
        "SELECT position_id, nachweis_fassung, meldemonat, ausfuehrungsmonate FROM domain_erp.zm_meldemonat_festlegungen "
        "WHERE tenant_id = :t AND freigegeben_von IS NOT NULL"), {"t": tenant_id}).all()}
