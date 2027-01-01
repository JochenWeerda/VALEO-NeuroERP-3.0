"""Dienstankuendigungen: geaenderte Lohnparameter den Mandanten melden, Kenntnisnahme je Mandant (01.01.2027).

Lohnparameter gelten fuer alle Mandanten und werden von der Plattform freigegeben. Jede freigegebene verbindliche
Zeile wird in derselben Transaktion angekuendigt (``domain_shared.dienst_ankuendigungen``, fuer alle Mandanten
sichtbar). Die Lohnzustaendigen jedes Mandanten nehmen sie zur Kenntnis (``dienst_ankuendigung_kenntnisnahmen``,
RLS). Die Uebergabe an den Steuerberater (Monatsabschluss) zeigt die Aenderungen ihres Monats und sperrt, solange
eine davon beim Mandanten nicht zur Kenntnis genommen ist.

Entwurfswerte werden nicht angekuendigt: sie sind nie abrechenbar.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

BLOCKER_KENNTNISNAHME = "PARAMETERAENDERUNG_KENNTNISNAHME_OFFEN"

_SPALTEN = """
    a.id::text AS id, a.bereich, a.art, a.lohn_parameter_id::text AS lohn_parameter_id, a.titel, a.text,
    a.wert_alt, a.wert_neu, a.einheit, a.gueltig_ab, a.anwendbar_ab_periode, a.rueckwirkend,
    a.rueckrechnung_grundlage, a.quelle_fundstelle, a.veroeffentlicht_von, a.veroeffentlicht_am,
    k.zur_kenntnis_von, k.zur_kenntnis_am
"""


class AnkuendigungNichtGefunden(LookupError):
    pass


def _zahl(wert: Decimal | None) -> str:
    if wert is None:
        return "-"
    return format(wert.normalize(), "f")


def lohnparameter_ankuendigen(db: Session, zeile_id: str, veroeffentlicht_von: str) -> str | None:
    """Kuendigt eine eben freigegebene Parameterzeile an; Entwuerfe nicht. Gibt die Kennung zurueck."""
    neu = db.execute(text("""
        SELECT id::text AS id, schluessel, wert, einheit, gueltig_ab, anwendbar_ab_periode, rueckrechnung_grundlage,
               status, szenario, quelle_fundstelle, ersetzt_id::text AS ersetzt_id
          FROM domain_hr.lohn_parameter WHERE id = CAST(:i AS uuid) AND freigegeben_von IS NOT NULL
    """), {"i": zeile_id}).mappings().first()
    if neu is None or neu["szenario"] != "verbindlich":
        return None
    if neu["ersetzt_id"]:
        vorher = db.execute(text("SELECT wert FROM domain_hr.lohn_parameter WHERE id = CAST(:i AS uuid)"),
                            {"i": neu["ersetzt_id"]}).scalar()
    else:
        vorher = db.execute(text("""
            SELECT v.wert FROM domain_hr.lohn_parameter v
             WHERE v.schluessel = :s AND v.szenario = 'verbindlich' AND v.freigegeben_von IS NOT NULL
               AND v.gueltig_ab < :ab AND v.id <> CAST(:i AS uuid)
               AND NOT EXISTS (SELECT 1 FROM domain_hr.lohn_parameter n
                                WHERE n.ersetzt_id = v.id AND n.freigegeben_von IS NOT NULL)
             ORDER BY v.gueltig_ab DESC LIMIT 1
        """), {"s": neu["schluessel"], "ab": neu["gueltig_ab"], "i": zeile_id}).scalar()
    gueltig_ab: date = neu["gueltig_ab"]
    anwendbar: date = neu["anwendbar_ab_periode"]
    rueckwirkend = anwendbar > gueltig_ab.replace(day=1)
    art = "Korrektur" if neu["ersetzt_id"] else "Aenderung"
    satz = (f"{art}: {neu['schluessel']} {_zahl(vorher)} -> {_zahl(neu['wert'])} {neu['einheit']}, "
            f"gueltig ab {gueltig_ab:%d.%m.%Y}, anzuwenden ab Abrechnungsmonat {anwendbar:%m/%Y}. "
            f"Stand: {neu['status']}. Fundstelle: {neu['quelle_fundstelle']}.")
    if rueckwirkend:
        satz += (f" Rueckwirkend: Abrechnungsmonate {gueltig_ab:%m/%Y} bis vor {anwendbar:%m/%Y} neu rechnen "
                 f"(Grundlage: {neu['rueckrechnung_grundlage']}).")
    return db.execute(text("""
        INSERT INTO domain_shared.dienst_ankuendigungen
            (bereich, art, lohn_parameter_id, titel, text, wert_alt, wert_neu, einheit, gueltig_ab,
             anwendbar_ab_periode, rueckwirkend, rueckrechnung_grundlage, quelle_fundstelle, veroeffentlicht_von)
        VALUES ('PERSONAL', 'lohnparameter', CAST(:i AS uuid), :titel, :text, :alt, :neu, :einheit, :ab,
                :anwendbar, :rueck, :grundlage, :quelle, :von)
        RETURNING id::text
    """), {"i": zeile_id, "titel": f"Lohnparameter {neu['schluessel']} ab {gueltig_ab:%d.%m.%Y}", "text": satz,
           "alt": vorher, "neu": neu["wert"], "einheit": neu["einheit"], "ab": gueltig_ab, "anwendbar": anwendbar,
           "rueck": rueckwirkend, "grundlage": neu["rueckrechnung_grundlage"] if rueckwirkend else None,
           "quelle": neu["quelle_fundstelle"], "von": veroeffentlicht_von}).scalar_one()


def _zeile(r: Any) -> dict[str, Any]:
    d = dict(r)
    for schluessel in ("wert_alt", "wert_neu"):
        d[schluessel] = None if d[schluessel] is None else float(d[schluessel])
    d["stand"] = "zur_kenntnis_genommen" if d["zur_kenntnis_von"] else "offen"
    return d


def liste(db: Session, tenant_id: str, *, nur_offen: bool = False, limit: int = 200) -> list[dict[str, Any]]:
    sql = f"""
        SELECT {_SPALTEN}
          FROM domain_shared.dienst_ankuendigungen a
          LEFT JOIN domain_shared.dienst_ankuendigung_kenntnisnahmen k
            ON k.ankuendigung_id = a.id AND k.tenant_id = :t
         {"WHERE k.id IS NULL" if nur_offen else ""}
         ORDER BY a.veroeffentlicht_am DESC, a.titel
         LIMIT :limit
    """  # noqa: S608 - nur feste Teile
    return [_zeile(r) for r in db.execute(text(sql), {"t": tenant_id, "limit": limit}).mappings()]


def zur_kenntnis_nehmen(db: Session, tenant_id: str, ankuendigung_id: str, nutzer: str) -> dict[str, Any]:
    if db.execute(text("SELECT 1 FROM domain_shared.dienst_ankuendigungen WHERE id = CAST(:i AS uuid)"),
                  {"i": ankuendigung_id}).first() is None:
        raise AnkuendigungNichtGefunden(ankuendigung_id)
    # Zweite Kenntnisnahme desselben Mandanten aendert nichts: die erste bleibt der Nachweis.
    db.execute(text("""
        INSERT INTO domain_shared.dienst_ankuendigung_kenntnisnahmen (tenant_id, ankuendigung_id, zur_kenntnis_von)
        VALUES (:t, CAST(:i AS uuid), :n)
        ON CONFLICT (tenant_id, ankuendigung_id) DO NOTHING
    """), {"t": tenant_id, "i": ankuendigung_id, "n": nutzer})
    row = db.execute(text(f"""
        SELECT {_SPALTEN}
          FROM domain_shared.dienst_ankuendigungen a
          LEFT JOIN domain_shared.dienst_ankuendigung_kenntnisnahmen k
            ON k.ankuendigung_id = a.id AND k.tenant_id = :t
         WHERE a.id = CAST(:i AS uuid)
    """), {"t": tenant_id, "i": ankuendigung_id}).mappings().one()  # noqa: S608 - nur feste Teile
    return _zeile(row)


def aenderungen_der_periode(db: Session, tenant_id: str, periode: date) -> list[dict[str, Any]]:
    """Lohnparameter-Ankuendigungen, die den Abrechnungsmonat betreffen: gueltig ab diesem Monat oder ab ihm
    (rueckwirkend) anzuwenden - mit der Kenntnisnahme des Mandanten."""
    monat = periode.replace(day=1)
    rows = db.execute(text(f"""
        SELECT {_SPALTEN}
          FROM domain_shared.dienst_ankuendigungen a
          LEFT JOIN domain_shared.dienst_ankuendigung_kenntnisnahmen k
            ON k.ankuendigung_id = a.id AND k.tenant_id = :t
         WHERE a.art = 'lohnparameter'
           AND (date_trunc('month', a.gueltig_ab)::date = :m OR a.anwendbar_ab_periode = :m)
         ORDER BY a.titel
    """), {"t": tenant_id, "m": monat}).mappings()  # noqa: S608 - nur feste Teile
    return [_zeile(r) for r in rows]


def sperren_ohne_kenntnisnahme(aenderungen: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [{
        "code": BLOCKER_KENNTNISNAHME,
        "message": f"{a['titel']}: Aenderung beim Mandanten noch nicht zur Kenntnis genommen "
                   "(Maske Dienstankuendigungen). Erst danach an den Steuerberater uebergeben.",
        "ankuendigungId": a["id"],
    } for a in aenderungen if a["stand"] == "offen"]
