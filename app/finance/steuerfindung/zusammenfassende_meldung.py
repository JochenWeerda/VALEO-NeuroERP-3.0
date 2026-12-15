"""Belegbezogene Vorbereitung der Zusammenfassenden Meldung nach § 18a UStG."""
from __future__ import annotations

import json
import re
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.fristen import REGELVERSION, monatsfrist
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
    if db.execute(text("SELECT 1 FROM domain_erp.zm_entgeltaenderungen WHERE tenant_id = :t "
                       "AND aenderung_position_id = :p"), {"t": tenant_id, "p": daten.position_id}).first():
        raise ConflictError("Diese Position ist bereits als Entgeltänderung (Nachberechnung) gemeldet.")
    entscheidung = position["steuerentscheidung"] or {}
    nachweis = entscheidung.get("zm_nachweis") or {}
    if entscheidung.get("anzahlung"):
        # Gemeldet wird das Gesamtentgelt der Schlussrechnung im Zeitraum der Ausführung (Fall 19).
        raise ValidationFailedError("Anzahlungszeilen gehören nicht in die ZM - gemeldet wird das gesamte Entgelt "
                                    "mit der Schlussrechnung im Zeitraum der Ausführung.")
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
    #: Wann der Fehler erkannt wurde - Frist für die Berichtigung: ein Monat (§ 18a Abs. 10 UStG, § 108 AO).
    erkannt_am: date | None = None
    #: Nur wenn das Erkennungsdatum nicht feststellbar ist: begründete Ausnahme statt Datum.
    frist_ausnahme: str | None = Field(default=None, min_length=15, max_length=500)

    @model_validator(mode="after")
    def _erkannt_oder_begruendet(self) -> "ZmBelegberichtigung":
        if self.erkannt_am is None and not self.frist_ausnahme:
            raise ValueError("Berichtigung braucht das Datum, an dem der Fehler erkannt wurde (erkannt_am), "
                             "oder eine begründete Ausnahme (frist_ausnahme).")
        return self


class ZmBerichtigt(BaseModel):
    version: int
    frist_bis: date | None
    frist_versaeumt: bool
    wiedervorlage_am: date | None = None
    #: Angewandte Fristregel (Land der Feiertagsregel oder bundesweit, Regelversion, Kalenderfreigabe).
    fristregel: dict[str, str | None] | None = None
    #: Meldemonate mit Entgeltänderungen dieser Position, deren USt-IdNr./Meldeart sich durch die Berichtigung
    #: ändert - dort ist ein neuer Meldestand (Berichtigung) fällig; gespeicherte Meldestände bleiben unverändert.
    folgezeitraeume: list[str] = Field(default_factory=list)


class ZmEntgeltaenderungIn(BaseModel):
    """Nachträgliche Änderung der Bemessungsgrundlage (§ 17 UStG) über einen gebuchten Beleg.

    * Minderung: Gutschriftposition (``sales_credit_memo``), Bezug über die Belegverknüpfung zur Rechnung.
    * Erhöhung (Nachberechnung, Preisaufschlag): Position einer gebuchten Verkaufsrechnung mit ausdrücklichem
      Bezug ``bezug_position_id`` auf die ursprünglich gemeldete Position.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, populate_by_name=True)

    beleg_position_id: str = Field(min_length=1, max_length=36,
                                   validation_alias=AliasChoices("beleg_position_id", "gutschrift_position_id"))
    bezug_position_id: str | None = Field(default=None, min_length=1, max_length=36)
    #: Zeitpunkt, zu dem sich die Bemessungsgrundlage tatsächlich geändert hat (z. B. Skontozahlung,
    #: Bonusvereinbarung). Ohne Angabe: Belegdatum.
    geaendert_am: date | None = None
    begruendung: str = Field(min_length=5, max_length=500)


class ZmEntgeltaenderung(BaseModel):
    beleg_position_id: str
    position_id: str
    ust_id: str
    meldeart: Meldeart
    geaendert_am: date
    meldemonat: str
    differenz: Decimal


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


class ZmKalenderfreigabeIn(BaseModel):
    """Fachlich bestätigte Behördenzuordnung: regionale Feiertage verlängern die Frist nur mit dieser Freigabe."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    land: str | None = Field(default=None, pattern=r"^(BW|BY|BE|BB|HB|HH|HE|MV|NI|NW|RP|SL|SN|ST|SH|TH)$")
    wiedervorlage_tage: int = Field(default=7, ge=0, le=28)
    gueltig_ab: date
    begruendung: str = Field(min_length=15, max_length=500)


class ZmExportzeile(BaseModel):
    ust_id: str
    meldeart: Meldeart
    bemessungsgrundlage: Decimal


class ZmExport(BaseModel):
    """Zeilen für die Übermittlung. Nullbeträge: bei der Erstmeldung weggelassen, bei der Berichtigung gemeldet -
    ursprünglich falsch gemeldete USt-IdNr./Meldeart werden mit 0 berichtigt (ELSTER-Hilfe ZM). Vor dem
    produktiven Export gegen die geltende BZSt-Schnittstellenbeschreibung prüfen."""

    meldestand_id: str
    zeitraum: str
    meldungsart: Literal["erstmeldung", "berichtigung"]
    zeilen: list[ZmExportzeile]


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


_URSPRUNG = """
    SELECT n.position_id, COALESCE(b.ust_id, n.ust_id) AS ust_id, COALESCE(b.meldeart, n.meldeart) AS meldeart,
           COALESCE(b.bemessungsgrundlage, n.bemessungsgrundlage) AS bemessungsgrundlage,
           COALESCE(b.meldemonat, n.meldemonat) AS meldemonat,
           (SELECT COALESCE(SUM(differenz), 0) FROM domain_erp.zm_entgeltaenderungen e
            WHERE e.tenant_id = n.tenant_id AND e.position_id = n.position_id) AS bisher_geaendert
    FROM domain_erp.zm_belegnachweise n
    LEFT JOIN LATERAL (
        SELECT ust_id, meldeart, meldemonat, bemessungsgrundlage FROM domain_erp.zm_belegberichtigungen
        WHERE tenant_id = n.tenant_id AND position_id = n.position_id ORDER BY version DESC LIMIT 1
    ) b ON true
    WHERE n.tenant_id = :t AND n.position_id = :position
"""


def _ursprung(db: Session, tenant_id: str, position_id: str):
    return db.execute(text(_URSPRUNG), {"t": tenant_id, "position": position_id}).mappings().one_or_none()


def beleg_berichtigen(db: Session, tenant_id: str, position_id: str,
                       daten: ZmBelegberichtigung, bearbeiter: str, heute: date | None = None) -> ZmBerichtigt:
    """Berichtigung (§ 18a Abs. 10 UStG, UStAE 18a.5): ursprünglich falsche oder fehlende Angaben.

    Gehört in den **ursprünglichen** Meldezeitraum und ersetzt nichts: jede Berichtigung ist eine neue Version.
    Eine spätere Änderung des Entgelts (Bonus, Rabatt, Skonto, Nachberechnung) ist keine Berichtigung - dafür
    ``entgeltaenderung_erfassen``. Die Monatsfrist endet nach § 108 Abs. 3 AO am nächsten Werktag am Sitz des BZSt.

    Ändert die Berichtigung USt-IdNr. oder Meldeart, folgen die bereits erfassten Entgeltänderungen der Position der
    berichtigten Fassung (``_meldedaten``); ihre Meldemonate werden als ``folgezeitraeume`` gemeldet.
    """
    ust_id = _ust_id(daten.ust_id)
    _sperre(db, tenant_id)
    bisher = _ursprung(db, tenant_id, position_id)
    if bisher is None:
        raise EntityNotFoundError("ZM-Belegnachweis", position_id)
    if daten.bemessungsgrundlage + bisher["bisher_geaendert"] < 0:
        raise ValidationFailedError("Die berichtigte Bemessungsgrundlage liegt unter den bereits gemeldeten "
                                    "Entgeltminderungen - Sachverhalt klären.")
    frist = monatsfrist(db, tenant_id, "zm_berichtigung", daten.erkannt_am) if daten.erkannt_am else None
    version = db.execute(text("""
        INSERT INTO domain_erp.zm_belegberichtigungen
            (tenant_id, position_id, version, ust_id, meldeart, meldemonat, bemessungsgrundlage, nachweisreferenz,
             begruendung, bearbeiter, erkannt_am, frist_ausnahme, frist_bis, fristregel)
        SELECT :t, :id, COALESCE(MAX(version), 0) + 1, :ust_id, :meldeart, :meldemonat, :bemessungsgrundlage,
               :nachweisreferenz, :begruendung, :wer, :erkannt_am, :frist_ausnahme, :frist_bis,
               CAST(:fristregel AS jsonb)
        FROM domain_erp.zm_belegberichtigungen WHERE tenant_id=:t AND position_id=:id
        RETURNING version
    """), {**daten.model_dump(), "t": tenant_id, "id": position_id, "ust_id": ust_id, "wer": bearbeiter,
           "frist_bis": frist.frist_bis if frist else None,
           "fristregel": json.dumps(frist.regel()) if frist else None}).scalar_one()
    folge: list[str] = []
    if (bisher["ust_id"], bisher["meldeart"]) != (ust_id, daten.meldeart):
        folge = list(db.execute(text("""
            SELECT DISTINCT meldemonat FROM domain_erp.zm_entgeltaenderungen
            WHERE tenant_id = :t AND position_id = :id ORDER BY meldemonat
        """), {"t": tenant_id, "id": position_id}).scalars())
    return ZmBerichtigt(version=version, frist_bis=frist.frist_bis if frist else None,
                        frist_versaeumt=bool(frist and (heute or business_today()) > frist.frist_bis),
                        wiedervorlage_am=frist.wiedervorlage_am if frist else None,
                        fristregel=frist.regel() if frist else None, folgezeitraeume=folge)


def kalender_freigeben(db: Session, tenant_id: str, daten: ZmKalenderfreigabeIn, bearbeiter: str) -> str:
    """Kalenderregel für die ZM-Berichtigungsfrist freigeben (historisiert, nie geändert)."""
    kalender_id = uuid7()
    db.execute(text("""
        INSERT INTO domain_erp.fristen_kalender
            (id, tenant_id, frist_art, land, wiedervorlage_tage, gueltig_ab, regelversion, begruendung, freigegeben_von)
        VALUES (:id, :t, 'zm_berichtigung', :land, :tage, :ab, :version, :grund, :wer)
    """), {"id": kalender_id, "t": tenant_id, "land": daten.land, "tage": daten.wiedervorlage_tage,
           "ab": daten.gueltig_ab, "version": REGELVERSION, "grund": daten.begruendung, "wer": bearbeiter})
    return kalender_id


def entgeltaenderung_erfassen(db: Session, tenant_id: str, daten: ZmEntgeltaenderungIn,
                              bearbeiter: str, heute: date | None = None) -> ZmEntgeltaenderung:
    """Nachträgliche Entgeltänderung (UStAE 18a.4): im Meldezeitraum der Änderung, als Differenzbetrag.

    Gutschrift = Minderung (negativ), Nachberechnung = Erhöhung (positiv). Massgeblich ist der Zeitpunkt der
    tatsächlichen Änderung (``geaendert_am``), nicht zwingend das Belegdatum; beide werden festgehalten. USt-IdNr.
    und Meldeart folgen der ursprünglichen Meldung (in der zuletzt berichtigten Fassung), der ursprüngliche Zeitraum
    bleibt unberührt.
    """
    beleg = db.execute(text("""
        SELECT h.doc_type, h.document_date::date AS datum, h.currency, i.line_total_net,
               i.line_total_tax, l.from_item_id,
               EXISTS (SELECT 1 FROM domain_erp.zm_belegnachweise z
                       WHERE z.tenant_id = i.tenant_id AND z.position_id = i.id) AS selbst_gemeldet
        FROM domain_docflow.document_items i
        JOIN domain_docflow.document_headers h ON (h.tenant_id, h.id) = (i.tenant_id, i.header_id)
        LEFT JOIN domain_docflow.document_links l
               ON l.tenant_id = i.tenant_id AND l.to_item_id = i.id AND l.relation_type = 'invoice_to_credit_memo'
        WHERE i.tenant_id = :t AND i.id = :position AND h.doc_type IN ('sales_credit_memo', 'sales_invoice')
          AND h.status = 'posted' AND h.deleted_at IS NULL
          AND EXISTS (
              SELECT 1 FROM domain_docflow.document_postings p
              JOIN domain_erp.journal_entries j ON j.tenant_id = p.tenant_id AND j.id = p.journal_entry_id
              WHERE p.tenant_id = h.tenant_id AND p.header_id = h.id
                AND p.posting_type = 'post' AND j.status = 'posted'
          )
    """), {"t": tenant_id, "position": daten.beleg_position_id}).mappings().one_or_none()
    if not beleg:
        raise EntityNotFoundError("Gebuchte Gutschrift- oder Rechnungsposition", daten.beleg_position_id)
    gutschrift = beleg["doc_type"] == "sales_credit_memo"
    if gutschrift:
        bezug = beleg["from_item_id"]
        if not bezug:
            raise ValidationFailedError("Die Gutschrift ist mit keiner Rechnungsposition verknüpft - ohne Bezug auf "
                                        "die ursprüngliche Lieferung keine Entgeltänderung in der ZM.")
        if daten.bezug_position_id and daten.bezug_position_id != bezug:
            raise ValidationFailedError("Der angegebene Bezug weicht von der Verknüpfung der Gutschrift ab.")
    else:
        bezug = daten.bezug_position_id
        if not bezug:
            raise ValidationFailedError("Nachberechnung braucht den Bezug auf die ursprünglich gemeldete Position "
                                        "(bezug_position_id).")
        if bezug == daten.beleg_position_id or beleg["selbst_gemeldet"]:
            raise ValidationFailedError("Die Nachberechnung ist selbst als Lieferung gemeldet - eine Position zählt "
                                        "entweder als Lieferung oder als Entgeltänderung.")
    if beleg["currency"] != "EUR" or not beleg["line_total_net"] or not beleg["datum"]:
        raise ValidationFailedError("Entgeltänderung erfordert ein Belegdatum und einen EUR-Nettobetrag.")
    if beleg["line_total_tax"] != 0:
        raise ValidationFailedError("Der Beleg enthält deutsche Umsatzsteuer und benötigt Klärung.")
    _sperre(db, tenant_id)
    ursprung = _ursprung(db, tenant_id, bezug)
    if ursprung is None:
        raise ValidationFailedError("Die ursprüngliche Rechnungsposition ist nicht für die ZM bestätigt - erst die "
                                    "Lieferung bestätigen, dann die Entgeltänderung.")
    betrag = abs(Decimal(beleg["line_total_net"]))
    differenz = -betrag if gutschrift else betrag
    if ursprung["bemessungsgrundlage"] + ursprung["bisher_geaendert"] + differenz < 0:
        raise ValidationFailedError("Die Minderungen übersteigen das gemeldete Entgelt - Sachverhalt klären "
                                    "(Rückgängigmachung oder Berichtigung statt Entgeltänderung).")
    geaendert_am = daten.geaendert_am or beleg["datum"]
    if geaendert_am > beleg["datum"] and geaendert_am > (heute or business_today()):
        # Später als der Beleg nur, wenn die Änderung schon eingetreten ist (z. B. Skontozahlung nach der Gutschrift).
        raise ValidationFailedError("Der Änderungszeitpunkt liegt nach dem Beleg und in der Zukunft.")
    monat = geaendert_am.isoformat()[:7]
    if monat < ursprung["meldemonat"]:
        raise ValidationFailedError("Die Änderung liegt vor dem ursprünglichen Meldezeitraum - Berichtigung prüfen.")
    neu = db.execute(text("""
        INSERT INTO domain_erp.zm_entgeltaenderungen
            (tenant_id, aenderung_position_id, position_id, ust_id, meldeart, geaendert_am, meldemonat,
             differenz, begruendung, bearbeiter, belegdatum)
        VALUES (:t, :gp, :position, :ust_id, :art, :geaendert, :monat, :differenz, :grund, :wer, :belegdatum)
        ON CONFLICT (tenant_id, aenderung_position_id) DO NOTHING RETURNING meldemonat
    """), {"t": tenant_id, "gp": daten.beleg_position_id, "position": bezug, "ust_id": ursprung["ust_id"],
           "art": ursprung["meldeart"], "geaendert": geaendert_am, "monat": monat, "differenz": differenz,
           "grund": daten.begruendung, "wer": bearbeiter, "belegdatum": beleg["datum"]}).scalar_one_or_none()
    if neu is None:
        raise ConflictError("Diese Belegposition ist bereits als Entgeltänderung erfasst.")
    return ZmEntgeltaenderung(beleg_position_id=daten.beleg_position_id, position_id=bezug,
                              ust_id=ursprung["ust_id"], meldeart=ursprung["meldeart"], geaendert_am=geaendert_am,
                              meldemonat=monat, differenz=differenz)


def _meldedaten(db: Session, tenant_id: str, monate: list[str]) -> tuple[list[dict[str, str | int]], list[ZmZeile]]:
    positionen = db.execute(text("""
        SELECT n.position_id, COALESCE(b.version, 0) AS version, 'beleg' AS art,
               COALESCE(b.ust_id, n.ust_id) AS ust_id, COALESCE(b.meldeart, n.meldeart) AS meldeart,
               COALESCE(b.bemessungsgrundlage, n.bemessungsgrundlage) AS bemessungsgrundlage
        FROM domain_erp.zm_belegnachweise n
        LEFT JOIN LATERAL (
            SELECT version, ust_id, meldeart, meldemonat, bemessungsgrundlage
            FROM domain_erp.zm_belegberichtigungen
            WHERE tenant_id = n.tenant_id AND position_id = n.position_id ORDER BY version DESC LIMIT 1
        ) b ON true
        WHERE n.tenant_id = :t AND COALESCE(b.meldemonat, n.meldemonat) = ANY(:monate)
        UNION ALL
        -- Entgeltänderungen im Zeitraum der Änderung, als Differenz (UStAE 18a.4), nie im Ursprungszeitraum.
        -- USt-IdNr. und Meldeart aus der zuletzt berichtigten Fassung der ursprünglichen Position, damit Ursprung
        -- und Änderung nie unter verschiedenen Nummern laufen (gespeicherte Meldestände bleiben unverändert).
        SELECT e.aenderung_position_id, 0, 'entgeltaenderung', COALESCE(b.ust_id, e.ust_id),
               COALESCE(b.meldeart, e.meldeart), e.differenz
        FROM domain_erp.zm_entgeltaenderungen e
        LEFT JOIN LATERAL (
            SELECT ust_id, meldeart FROM domain_erp.zm_belegberichtigungen
            WHERE tenant_id = e.tenant_id AND position_id = e.position_id ORDER BY version DESC LIMIT 1
        ) b ON true
        WHERE e.tenant_id = :t AND e.meldemonat = ANY(:monate)
        ORDER BY 1
    """), {"t": tenant_id, "monate": monate}).mappings()
    nachweise: list[dict[str, str | int]] = []
    summen: dict[tuple[str, Meldeart], tuple[Decimal, int]] = {}
    for position in positionen:
        nachweise.append({"position_id": position["position_id"], "version": position["version"],
                          **({"art": "entgeltaenderung"} if position["art"] == "entgeltaenderung" else {})})
        key = (position["ust_id"], position["meldeart"])
        summe, anzahl = summen.get(key, (Decimal(0), 0))
        summen[key] = (summe + position["bemessungsgrundlage"], anzahl + 1)
    return nachweise, [
        ZmZeile(ust_id=ust_id, meldeart=art, bemessungsgrundlage=summe, positionen=anzahl)
        # Nullsummen bleiben intern erhalten; über das Weglassen entscheidet erst der Export (``exportzeilen``).
        for (ust_id, art), (summe, anzahl) in sorted(summen.items())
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
    if not bisher and not any(z.bemessungsgrundlage for z in zeilen):
        raise ValidationFailedError("Für den Meldezeitraum liegen keine meldepflichtigen Beträge vor.")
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


def exportzeilen(db: Session, tenant_id: str, meldestand_id: str) -> ZmExport:
    """Übermittlungszeilen eines Meldestands: Erstmeldung ohne Nullbeträge; Berichtigung mit allen Zeilen, und jede
    Zeile der Vorversion, die es nicht mehr gibt (falsche USt-IdNr./Meldeart), wird mit 0 gemeldet."""
    stand = meldestand_lesen(db, tenant_id, meldestand_id)
    zeilen = {(z.ust_id, z.meldeart): z.bemessungsgrundlage for z in stand.zeilen}
    if stand.version == 1:
        aus = {k: v for k, v in zeilen.items() if v}
    else:
        vorher = meldestand_lesen(db, tenant_id, stand.vorversion_id or "")
        aus = {**{(z.ust_id, z.meldeart): Decimal(0) for z in vorher.zeilen}, **zeilen}
    return ZmExport(meldestand_id=stand.id, zeitraum=stand.zeitraum,
                    meldungsart="erstmeldung" if stand.version == 1 else "berichtigung",
                    zeilen=[ZmExportzeile(ust_id=k[0], meldeart=k[1], bemessungsgrundlage=v)
                            for k, v in sorted(aus.items())])
