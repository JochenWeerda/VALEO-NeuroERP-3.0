"""Belegbezogene Vorbereitung der Zusammenfassenden Meldung nach § 18a UStG."""
from __future__ import annotations

import json
import re
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.core.uuid7 import uuid7
from app.finance.steuerfindung.ust_id_pruefung import auslaendisch_eu, normalisieren
from app.finance.ustva import perioden

Meldeart = Literal["lieferung", "leistung", "dreieck"]


class ZmBestaetigung(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    position_id: str = Field(min_length=1, max_length=36)
    ausgefuehrt_am: date
    meldeart: Meldeart
    ust_id: str = Field(min_length=3, max_length=24)
    begruendung: str = Field(min_length=5, max_length=500)


class ZmZeile(BaseModel):
    ust_id: str
    meldeart: Meldeart
    bemessungsgrundlage: Decimal
    positionen: int


def meldemonat(meldeart: Meldeart, ausgefuehrt: date, rechnung: date) -> str:
    """§ 18a Abs. 8 UStG, Monatszuordnung zu einem bereits ausgeführten Umsatz.

    Fachliche Entscheidung 06.12.2026 (docs/specs/steuer/zusammenfassende-meldung-d3c.md):

    * ``dreieck`` - erster Abnehmer im innergemeinschaftlichen Dreiecksgeschäft: **Ausführungsmonat**, das
      Rechnungsdatum ist unbeachtlich (§ 18a Abs. 8 Satz 2 i. V. m. Abs. 7 Satz 1 Nr. 4, § 25b Abs. 2 UStG;
      UStAE 18a.3). Nie auf den Rechnungsmonat umstellen.
    * ``leistung`` - sonstige Leistung (§ 18a Abs. 7 Satz 1 Nr. 3): Ausführungsmonat.
    * ``lieferung`` - innergemeinschaftliche Warenlieferung: Rechnungsmonat, spätestens der auf die Ausführung
      folgende Monat. Eine Rechnung vor dem Ausführungsmonat ist eine Klärung, kein stiller Rückfall.

    Ein fehlendes Ausführungsdatum gibt es hier nicht: ``ausgefuehrt_am`` ist Pflicht, das Rechnungsdatum ersetzt
    es nie.
    """
    if meldeart != "lieferung":
        return ausgefuehrt.isoformat()[:7]
    if (rechnung.year, rechnung.month) < (ausgefuehrt.year, ausgefuehrt.month):
        raise ValidationFailedError("Rechnung vor dem Ausführungsmonat der EU-Lieferung: Meldezeitraum fachlich "
                                    "klären (Voraus- oder Anzahlungsrechnung), keine automatische Zuordnung.")
    monat_rechnung = (rechnung.year, rechnung.month)
    folgemonat = (ausgefuehrt.year + (ausgefuehrt.month == 12), ausgefuehrt.month % 12 + 1)
    jahr, monat = min(monat_rechnung, folgemonat)
    return f"{jahr:04d}-{monat:02d}"


def _ust_id(roh: str) -> str:
    ust_id = normalisieren(roh)
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{2,18}", ust_id) or not auslaendisch_eu(ust_id):
        raise ValidationFailedError("Eine ausländische EU-USt-IdNr. ist erforderlich.")
    return ust_id


def bestaetigen(db: Session, tenant_id: str, daten: ZmBestaetigung, bearbeiter: str) -> str:
    position = db.execute(text("""
        SELECT h.document_date::date AS rechnungsdatum, h.currency, i.line_total_net, i.line_total_tax,
               i.metadata->'steuerentscheidung' AS steuerentscheidung
        FROM domain_docflow.document_items i
        JOIN domain_docflow.document_headers h ON (h.tenant_id, h.id) = (i.tenant_id, i.header_id)
        WHERE i.tenant_id = :t AND i.id = :position AND h.doc_type = 'sales_invoice'
          AND h.status = 'posted' AND h.deleted_at IS NULL
          AND EXISTS (
              SELECT 1 FROM domain_docflow.document_postings p
              JOIN domain_erp.journal_entries j ON j.tenant_id = p.tenant_id AND j.id = p.journal_entry_id
              WHERE p.tenant_id = h.tenant_id AND p.header_id = h.id
                AND p.posting_type = 'post' AND j.status = 'posted'
          ) FOR UPDATE OF h
    """), {"t": tenant_id, "position": daten.position_id}).mappings().one_or_none()
    if not position:
        raise EntityNotFoundError("Gebuchte Verkaufsrechnungsposition", daten.position_id)
    if position["currency"] != "EUR" or (position["line_total_net"] or 0) <= 0 or not position["rechnungsdatum"]:
        raise ValidationFailedError("ZM-Bestätigung erfordert ein Rechnungsdatum und einen positiven EUR-Nettobetrag.")
    if position["line_total_tax"] != 0:
        raise ValidationFailedError("Die Position enthält deutsche Umsatzsteuer und benötigt Klärung.")
    ust_id = _ust_id(daten.ust_id)
    _sperre(db, tenant_id)
    entscheidung = position["steuerentscheidung"] or {}
    nachweis = entscheidung.get("zm_nachweis") or {}
    # Die Meldeart Dreiecksgeschaeft folgt aus der Steuerentscheidung (§ 25b geprueft), nie aus der Auswahl allein.
    if (daten.meldeart == "dreieck" or entscheidung.get("kategorie") == "EU_TRIANGULAR_INTERMEDIARY_SALE") and (
            nachweis.get("meldeart") != "dreieck" or daten.meldeart != "dreieck"):
        raise ValidationFailedError("Dreiecksgeschaeft nur mit Steuerentscheidung nach § 25b UStG und Meldeart "
                                    "'dreieck' - Belegangaben zum Dreiecksgeschaeft pruefen.")
    if daten.meldeart in ("lieferung", "dreieck") and nachweis:
        if (nachweis.get("ust_id") != ust_id or nachweis.get("meldeart", "lieferung") != daten.meldeart
                or entscheidung.get("abweichung")):
            raise ValidationFailedError("Die EU-Lieferung weicht vom gespeicherten Steuerbelegnachweis ab.")
    monat = meldemonat(daten.meldeart, daten.ausgefuehrt_am, position["rechnungsdatum"])
    neu = db.execute(text("""
        INSERT INTO domain_erp.zm_belegnachweise
            (tenant_id, position_id, ust_id, meldeart, ausgefuehrt_am, meldemonat,
             bemessungsgrundlage, bearbeiter, begruendung)
        VALUES (:t, :position, :ust_id, :art, :datum, :monat, :betrag, :wer, :grund)
        ON CONFLICT (tenant_id, position_id) DO NOTHING RETURNING meldemonat
    """), {"t": tenant_id, "position": daten.position_id, "ust_id": ust_id, "art": daten.meldeart,
           "datum": daten.ausgefuehrt_am, "monat": monat, "betrag": position["line_total_net"],
           "wer": bearbeiter, "grund": daten.begruendung}).scalar_one_or_none()
    if neu is None:
        raise ConflictError("Diese Position ist bereits bestätigt. Änderungen gehören in die Berichtigung.")
    return neu


class ZmBelegberichtigung(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    ust_id: str = Field(min_length=3, max_length=24)
    meldeart: Meldeart
    meldemonat: str = Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")
    bemessungsgrundlage: Decimal = Field(max_digits=18, decimal_places=2)
    nachweisreferenz: str = Field(min_length=1, max_length=120)
    begruendung: str = Field(min_length=5, max_length=500)


class ZmMeldestandIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    zeitraum: str
    vorversion_id: str | None = None
    begruendung: str = Field(min_length=5, max_length=500)


class ZmAenderung(BaseModel):
    ust_id: str
    meldeart: Meldeart
    bisher: Decimal
    neu: Decimal


class ZmMeldestand(BaseModel):
    id: str
    zeitraum: str
    version: int
    vorversion_id: str | None
    bearbeiter: str
    begruendung: str
    bestaetigte_positionen: list[dict[str, str | int]]
    zeilen: list[ZmZeile]
    aenderungen: list[ZmAenderung]


def _monate(zeitraum: str) -> list[str]:
    try:
        return perioden(zeitraum)
    except ValueError as exc:
        raise ValidationFailedError(str(exc)) from exc


def _sperre(db: Session, tenant_id: str) -> None:
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('zm_meldestand'), hashtext(:t))"), {"t": tenant_id})


def beleg_berichtigen(db: Session, tenant_id: str, position_id: str,
                       daten: ZmBelegberichtigung, bearbeiter: str) -> int:
    ust_id = _ust_id(daten.ust_id)
    _sperre(db, tenant_id)
    if db.execute(text("""
        SELECT 1 FROM domain_erp.zm_belegnachweise WHERE tenant_id=:t AND position_id=:id
    """), {"t": tenant_id, "id": position_id}).scalar_one_or_none() is None:
        raise EntityNotFoundError("ZM-Belegnachweis", position_id)
    return db.execute(text("""
        INSERT INTO domain_erp.zm_belegberichtigungen
            (tenant_id, position_id, version, ust_id, meldeart, meldemonat,
             bemessungsgrundlage, nachweisreferenz, begruendung, bearbeiter)
        SELECT :t, :id, COALESCE(MAX(version), 0) + 1, :ust_id, :meldeart, :meldemonat,
               :bemessungsgrundlage, :nachweisreferenz, :begruendung, :wer
        FROM domain_erp.zm_belegberichtigungen WHERE tenant_id=:t AND position_id=:id
        RETURNING version
    """), {**daten.model_dump(), "t": tenant_id, "id": position_id, "ust_id": ust_id,
           "wer": bearbeiter}).scalar_one()


def _meldedaten(db: Session, tenant_id: str, monate: list[str]) -> tuple[list[dict[str, str | int]], list[ZmZeile]]:
    positionen = db.execute(text("""
        SELECT n.position_id, COALESCE(b.version, 0) AS version,
               COALESCE(b.ust_id, n.ust_id) AS ust_id, COALESCE(b.meldeart, n.meldeart) AS meldeart,
               COALESCE(b.bemessungsgrundlage, n.bemessungsgrundlage) AS bemessungsgrundlage
        FROM domain_erp.zm_belegnachweise n
        LEFT JOIN LATERAL (
            SELECT version, ust_id, meldeart, meldemonat, bemessungsgrundlage
            FROM domain_erp.zm_belegberichtigungen
            WHERE tenant_id = n.tenant_id AND position_id = n.position_id ORDER BY version DESC LIMIT 1
        ) b ON true
        WHERE n.tenant_id = :t AND COALESCE(b.meldemonat, n.meldemonat) = ANY(:monate)
        ORDER BY n.position_id
    """), {"t": tenant_id, "monate": monate}).mappings()
    nachweise: list[dict[str, str | int]] = []
    summen: dict[tuple[str, Meldeart], tuple[Decimal, int]] = {}
    for position in positionen:
        nachweise.append({"position_id": position["position_id"], "version": position["version"]})
        key = (position["ust_id"], position["meldeart"])
        summe, anzahl = summen.get(key, (Decimal(0), 0))
        summen[key] = (summe + position["bemessungsgrundlage"], anzahl + 1)
    return nachweise, [
        ZmZeile(ust_id=ust_id, meldeart=art, bemessungsgrundlage=summe, positionen=anzahl)
        for (ust_id, art), (summe, anzahl) in sorted(summen.items()) if summe
    ]


def vorschau(db: Session, tenant_id: str, zeitraum: str) -> list[ZmZeile]:
    return _meldedaten(db, tenant_id, _monate(zeitraum))[1]


def meldestand_lesen(db: Session, tenant_id: str, meldestand_id: str) -> ZmMeldestand:
    row = db.execute(text("""
        SELECT id, zeitraum, version, vorversion_id, bearbeiter, begruendung,
               bestaetigte_positionen, zeilen, aenderungen
        FROM domain_erp.zm_meldestaende WHERE tenant_id=:t AND id=:id
    """), {"t": tenant_id, "id": meldestand_id}).mappings().one_or_none()
    if row is None:
        raise EntityNotFoundError("ZM-Meldestand", meldestand_id)
    return ZmMeldestand.model_validate(row)


def meldestand_festhalten(db: Session, tenant_id: str, daten: ZmMeldestandIn, bearbeiter: str) -> ZmMeldestand:
    zeitraum = daten.zeitraum
    monate = _monate(zeitraum)
    _sperre(db, tenant_id)
    bisher = db.execute(text("""
        SELECT id, version, zeilen FROM domain_erp.zm_meldestaende
        WHERE tenant_id=:t AND zeitraum=:zeitraum ORDER BY version DESC LIMIT 1
    """), {"t": tenant_id, "zeitraum": zeitraum}).mappings().one_or_none()
    if daten.vorversion_id != (bisher["id"] if bisher else None):
        raise ConflictError("Eine Berichtigung muss sich auf den letzten Meldestand des ursprünglichen Zeitraums beziehen.")
    zeitraeume = db.execute(text("""
        SELECT DISTINCT zeitraum FROM domain_erp.zm_meldestaende WHERE tenant_id=:t AND zeitraum<>:zeitraum
    """), {"t": tenant_id, "zeitraum": zeitraum}).scalars()
    if any(set(monate).intersection(_monate(anderer)) for anderer in zeitraeume):
        raise ConflictError("Für einen überlappenden Meldezeitraum existiert bereits ein Meldestand.")

    nachweise, zeilen = _meldedaten(db, tenant_id, monate)
    alt = {(z["ust_id"], z["meldeart"]): Decimal(z["bemessungsgrundlage"]) for z in bisher["zeilen"]} if bisher else {}
    neu = {(z.ust_id, z.meldeart): z.bemessungsgrundlage for z in zeilen}
    aenderungen = [
        ZmAenderung(ust_id=key[0], meldeart=key[1], bisher=alt.get(key, Decimal(0)), neu=neu.get(key, Decimal(0)))
        for key in sorted(alt.keys() | neu.keys()) if alt.get(key, Decimal(0)) != neu.get(key, Decimal(0))
    ]
    if bisher and not aenderungen:
        raise ConflictError("Die bestätigten Beträge entsprechen bereits dem letzten Meldestand.")
    if not bisher and not zeilen:
        raise ValidationFailedError("Für den Meldezeitraum liegen keine bestätigten Beträge vor.")
    meldestand_id = uuid7()
    db.execute(text("""
        INSERT INTO domain_erp.zm_meldestaende
            (id, tenant_id, zeitraum, version, vorversion_id, bestaetigte_positionen,
             zeilen, aenderungen, begruendung, bearbeiter)
        VALUES (:id,:t,:zeitraum,:version,:vorversion,CAST(:positionen AS jsonb),
                CAST(:zeilen AS jsonb),CAST(:aenderungen AS jsonb),:grund,:wer)
    """), {"id": meldestand_id, "t": tenant_id, "zeitraum": zeitraum,
           "version": bisher["version"] + 1 if bisher else 1, "vorversion": daten.vorversion_id,
           "positionen": json.dumps(nachweise), "zeilen": json.dumps([z.model_dump(mode="json") for z in zeilen]),
           "aenderungen": json.dumps([z.model_dump(mode="json") for z in aenderungen]),
           "grund": daten.begruendung, "wer": bearbeiter})
    return meldestand_lesen(db, tenant_id, meldestand_id)
