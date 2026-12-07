"""Steuerfindung am Beleg (Steuer-Wave C1, Vorgabe 03.12.2026).

Setzt je Position den Steuerfall aus Beleg, Artikel, Partnerstatus, USt-IdNr.-Pruefung und Warenbewegung zusammen,
entscheidet mit ``engine.bestimme`` und gleicht mit dem gewaehlten Steuerschluessel ab.

Noch **pruefend, nicht ersetzend**: Die Schluessel fuer steuerfreie, nicht steuerbare und Reverse-Charge-Umsaetze
werden erst mit dem Kontenmapping (Wave D) freigegeben; bis dahin waehlt der Beleg weiter seinen Schluessel, und die
Steuerfindung meldet Abweichungen als Hinweis. Verhaeltnismaessigkeit: der stimmige Inlandsfall erzeugt keinen
Hinweis, nichts sperrt.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.finance.steuerfindung.engine import Steuerfall, bestimme
from app.finance.steuerfindung.kategorien import Art, kategorie
from app.finance.steuerfindung.saetze import leser

_KLASSE = {Decimal("19"): "regel", Decimal("7"): "ermaessigt", Decimal("0"): "null"}
_UNTERNEHMER = {"eu_unternehmer": True, "eu_privat": False}


def _tag(wert: Any) -> Optional[date]:
    if isinstance(wert, datetime):
        return wert.date()
    if isinstance(wert, date):
        return wert
    if isinstance(wert, str) and wert:
        return date.fromisoformat(wert[:10])
    return None


def _partner(db: Session, tenant_id: str, header: dict[str, Any]) -> Optional[dict[str, Any]]:
    from app.services.beleg_abladestellen import geschaeftspartner

    kennung = header.get("customer_id") or header.get("supplier_id")
    bp = geschaeftspartner(db, tenant_id, str(header.get("doc_type")), str(kennung)) if kennung else None
    if not bp:
        return None
    zeile = db.execute(text("SELECT partner_id, country, vat_id, tax_type FROM domain_crm.business_partners "
                            "WHERE tenant_id = :t AND partner_id::text = :bp"), {"t": tenant_id, "bp": bp}).mappings().first()
    return dict(zeile) if zeile else None


def _artikel(db: Session, tenant_id: str, nummern: list[str], einkauf: bool) -> dict[str, dict[str, Any]]:
    spalte = "steuerschluessel_einkauf" if einkauf else "steuerschluessel_verkauf"
    zeilen = db.execute(text(  # nosec B608 - Spalte aus fester Auswahl
        f"""SELECT a.article_number, a.urerzeugnis, a.forstwirtschaftlich, k.steuersatz
            FROM domain_inventory.articles a
            LEFT JOIN domain_erp.tax_keys k ON k.tenant_id = a.tenant_id AND k.code = a.{spalte}
            WHERE a.tenant_id = :t AND a.article_number = ANY(:nr) AND a.deleted_at IS NULL"""),
        {"t": tenant_id, "nr": nummern}).mappings().all()
    return {z["article_number"]: dict(z) for z in zeilen}


def steuerpruefung(db: Session, tenant_id: str, header: dict[str, Any],
                   positionen: list[dict[str, Any]], *, meldedaten_festhalten: bool = False
                   ) -> list[dict[str, Any]]:
    """Steuerentscheidung je Position mit Abgleich gegen den gewaehlten Satz."""
    from app.core.belegvertrag import BELEGARTEN
    from app.finance.steuerfindung.partnerstatus import status_am
    from app.finance.steuerfindung.ust_id_pruefung import auslaendisch_eu, letzter_status, normalisieren

    variante = BELEGARTEN.get(str(header.get("doc_type")))
    if variante is None or not variante.mit_preisen:
        return []
    einkauf = variante.richtung == "einkauf"
    bausteine = header.get("bausteine") or {}
    lieferung = bausteine.get("lieferung") or {}
    bewegung = bausteine.get("warenbewegung") or {}
    einfuhr = bausteine.get("einfuhr") or {}
    dreieck = bausteine.get("dreiecksgeschaeft") or None
    gegenbeleg = _dreieck_gegenbeleg(db, tenant_id, dreieck, einkauf, header, positionen) if dreieck else None
    datum = _tag(lieferung.get("liefertermin")) or _tag(header.get("document_date")) or business_today()
    partner = _partner(db, tenant_id, header) or {}
    stand = status_am(db, tenant_id, partner["partner_id"], datum) if partner.get("partner_id") else None
    vat_id = partner.get("vat_id") or ""
    ust_status = letzter_status(db, tenant_id, vat_id) if vat_id and auslaendisch_eu(vat_id) else "NOT_CHECKED"
    artikel = _artikel(db, tenant_id, [str(p.get("article_number") or "") for p in positionen], einkauf)
    ziel = str(bewegung.get("bestimmungsland") or "DE").upper()
    nachweis = "ausstehend"
    if ziel != "DE" and header.get("id"):
        from app.finance.steuerfindung.engine import EU
        from app.finance.steuerfindung.nachweise import status as nachweisstatus

        nachweis = nachweisstatus(db, tenant_id, str(header["id"]),
                                  "gelangensnachweis" if ziel in EU else "ausfuhrnachweis")
    saetze = leser(db, tenant_id)
    ergebnis = []
    inland = str(bewegung.get("abgangsland") or "DE").upper() == "DE" and         str(bewegung.get("bestimmungsland") or "DE").upper() == "DE"
    for pos in positionen:
        art = artikel.get(str(pos.get("article_number") or "")) or {}
        merkmale = pos.get("metadata")
        rc_tatbestand = merkmale.get("rc_tatbestand") if isinstance(merkmale, dict) else None
        if not art and inland and not rc_tatbestand:
            # Freitext ohne ausdruecklichen Steuerpruefanlass bleibt im Inland hinweisfrei.
            continue
        satz_artikel = Decimal(str(art["steuersatz"])) if art.get("steuersatz") is not None else None
        fall = Steuerfall(
            richtung="einkauf" if einkauf else "verkauf", leistungsdatum=datum,
            warenklasse=_KLASSE.get(satz_artikel, "unbekannt") if satz_artikel is not None else "unbekannt",
            eigenerzeugnis=bool(art.get("urerzeugnis")), forstwirtschaftlich=bool(art.get("forstwirtschaftlich")),
            partnerstatus=stand.status if stand else "unbekannt",
            partner_land=str(partner.get("country") or "DE").upper()[:2] or "DE",
            partner_unternehmer=_UNTERNEHMER.get(str(partner.get("tax_type") or "")),
            abgangsland=str(bewegung.get("abgangsland") or "DE"), bestimmungsland=str(bewegung.get("bestimmungsland") or "DE"),
            ust_id_status=ust_status, nachweis=nachweis,
            rc_tatbestand=rc_tatbestand, dreieck=dreieck, dreieck_gegenbeleg=gegenbeleg,
            dreieck_ust_status=_dreieck_ust_status(db, tenant_id, dreieck) if dreieck else None)
        entscheidung = bestimme(fall, saetze)
        zuordnung = _zuordnung(db, tenant_id, entscheidung.kategorie, fall.richtung, datum)
        if entscheidung.kategorie == "THIRD_COUNTRY_IMPORT" and einfuhr.get("zoll_mrn"):
            # Zollbeleg liegt vor: kein Erfassungshinweis mehr.
            from dataclasses import replace

            entscheidung = replace(entscheidung, hinweise=tuple(h for h in entscheidung.hinweise
                                                                 if not h.startswith("Zollbeleg erfassen")))
        pruefergebnis = _abgleich(pos, entscheidung, (stand.hinweise if stand else ()), zuordnung)
        if (meldedaten_festhalten and header.get("doc_type") == "sales_invoice"
                and entscheidung.kategorie in _ZM_MELDEART and not entscheidung.pruefung_noetig):
            # ZM-Meldeart folgt aus der Steuerentscheidung, nie aus einer freien Auswahl (Vorgabe 06.12.2026).
            dreieck_id = (dreieck or {}).get("ust_id_letzter_abnehmer")
            pruefergebnis["zm_nachweis"] = {
                "ust_id": normalisieren(dreieck_id if entscheidung.kategorie.startswith("EU_TRIANGULAR") else vat_id),
                "pruefstatus": ust_status,
                "steuerpruefdatum": datum.isoformat(),
                "meldeart": _ZM_MELDEART[entscheidung.kategorie],
            }
        ergebnis.append(pruefergebnis)
    return ergebnis


_ZM_MELDEART = {"EU_INTRA_COMMUNITY_SUPPLY": "lieferung", "EU_TRIANGULAR_INTERMEDIARY_SALE": "dreieck"}


def _dreieck_ust_status(db: Session, tenant_id: str, dreieck: dict[str, Any]) -> dict[str, str]:
    """VIES-Status je auslaendischer USt-IdNr. der Beteiligten - dieselbe Pruefung wie bei jeder EU-Lieferung."""
    from app.finance.steuerfindung.ust_id_pruefung import auslaendisch_eu, letzter_status, normalisieren

    nummern = {normalisieren(str(dreieck.get(f"ust_id_{k}") or ""))
               for k in ("erster_lieferer", "erster_abnehmer", "letzter_abnehmer")}
    return {n: letzter_status(db, tenant_id, n) for n in nummern if n and auslaendisch_eu(n)}


def _mengen(positionen: list[dict[str, Any]]) -> dict[str, str]:
    mengen: dict[str, Decimal] = {}
    for p in positionen:
        nr = str(p.get("article_number") or "").strip()
        if nr:
            mengen[nr] = mengen.get(nr, Decimal(0)) + Decimal(str(p.get("quantity") or 0))
    return {k: str(v) for k, v in mengen.items()}


def _dreieck_gegenbeleg(db: Session, tenant_id: str, dreieck: dict[str, Any], einkauf: bool,
                        header: dict[str, Any], positionen: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Baustein ``dreiecksgeschaeft`` des verknuepften Gegenbelegs (Verkauf <-> Einkauf), None = nicht gefunden.

    Unter ``_beleg`` liegen die Daten fuer den Abgleich der Belegkette (``dreieck.gegenbeleg_abweichungen``):
    Belegart, Status, Warenbewegung, Artikelmengen, Rechnungstexte und der Rueckverweis. Gesucht wird nur im
    eigenen Mandanten und nur in der gegenlaeufigen Belegart.
    """
    nummer = str(dreieck.get("gegenbeleg") or "").strip()
    if not nummer:
        return None
    arten = ["sales_order", "sales_invoice"] if einkauf else ["purchase_order", "purchase_invoice"]
    zeilen = db.execute(text(
        "SELECT id, doc_type, status, bausteine FROM domain_docflow.document_headers "
        "WHERE tenant_id = :t AND doc_number = :nr AND doc_type = ANY(:arten) AND deleted_at IS NULL "
        "ORDER BY updated_at DESC NULLS LAST"), {"t": tenant_id, "nr": nummer, "arten": arten}).mappings().all()
    if not zeilen:
        return None
    gegen = zeilen[0]
    bausteine = gegen["bausteine"] or {}
    artikel = db.execute(text(
        "SELECT article_number, quantity FROM domain_docflow.document_items WHERE tenant_id = :t AND header_id = :h"),
        {"t": tenant_id, "h": gegen["id"]}).mappings().all()
    rueck = str((bausteine.get("dreiecksgeschaeft") or {}).get("gegenbeleg") or "").strip()
    eigene_nummer = str(header.get("doc_number") or "").strip()
    eigene_arten = ["purchase_order", "purchase_invoice"] if einkauf else ["sales_order", "sales_invoice"]
    rueck_fremd = bool(rueck) and rueck != eigene_nummer and db.execute(text(
        "SELECT 1 FROM domain_docflow.document_headers WHERE tenant_id = :t AND doc_number = :nr "
        "AND doc_type = ANY(:arten) AND deleted_at IS NULL LIMIT 1"),
        {"t": tenant_id, "nr": rueck, "arten": eigene_arten}).first() is not None
    bewegung = bausteine.get("warenbewegung") or {}
    return {**dict(bausteine.get("dreiecksgeschaeft") or {}), "_beleg": {
        "anzahl": len(zeilen), "doc_type": gegen["doc_type"], "status": gegen["status"], "doc_number": nummer,
        "eigene_nummer": eigene_nummer, "rueckverweis_fremd": rueck_fremd,
        "abgangsland": str(bewegung.get("abgangsland") or "DE").upper(),
        "bestimmungsland": str(bewegung.get("bestimmungsland") or "DE").upper(),
        "artikel": _mengen([dict(a) for a in artikel]), "eigene_artikel": _mengen(positionen),
        "texte": bausteine.get("texte") or {}}}


def _zuordnung(db: Session, tenant_id: str, kat: str, richtung: str, am: date) -> Optional[dict[str, Any]]:
    """Freigegebene Zuordnung der Kategorie (Wave D) - nur sie wirkt; Entwuerfe nie."""
    from app.finance.steuerfindung.zuordnungen import aktuell
    from app.finance.steuerschluessel import kontenrahmen

    return aktuell(db, tenant_id, kat, richtung, am, kontenrahmen(db, tenant_id) or "SKR03")


def _abgleich(pos: dict[str, Any], e: Any, statushinweise: tuple[str, ...],
              zuordnung: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    gewaehlt = Decimal(str(pos.get("tax_rate") or 0))
    art = kategorie(e.kategorie).art
    abweichung: Optional[str] = None
    soll = (zuordnung or {}).get("steuerschluessel")
    if soll and not e.pruefung_noetig and (pos.get("tax_code") or "") != soll:
        abweichung = (f"Steuerschluessel {pos.get('tax_code') or '-'} - freigegebene Zuordnung fuer "
                      f"{e.kategorie}: {soll} ({e.begruendung}).")
    elif e.pruefung_noetig:
        abweichung = f"Pruefbedarf: {e.begruendung}"
    elif art in (Art.STEUERPFLICHTIG, Art.PAUSCHAL, Art.NULLSATZ) and e.satz is not None and gewaehlt != e.satz:
        abweichung = (f"Steuersatz {gewaehlt.normalize():f} % - Steuerfindung ergibt {e.satz.normalize():f} % "
                      f"({e.begruendung} {e.rechtsgrundlage}).")
    elif art not in (Art.STEUERPFLICHTIG, Art.PAUSCHAL, Art.NULLSATZ) and gewaehlt > 0:
        abweichung = (f"Steuerfindung: {e.begruendung} ({e.rechtsgrundlage}) - der passende Steuerschluessel wird "
                      "mit dem Kontenmapping freigegeben.")
    hinweise = [*([abweichung] if abweichung else []), *e.hinweise,
                *(statushinweise if art == Art.PAUSCHAL else ())]
    return {"pos": pos.get("line_number"), "kategorie": e.kategorie, "steuerschluessel": soll,
            "satz": str(e.satz) if e.satz is not None else None, "rechtsgrundlage": e.rechtsgrundlage,
            "begruendung": e.begruendung, "hinweise": hinweise, "wiedervorlage": e.wiedervorlage,
            "abweichung": abweichung is not None}


def nachweisbedarf(db: Session, tenant_id: str, header: dict[str, Any]) -> Optional[str]:
    """Welcher Nachweis zum Beleg gehoert (``gelangensnachweis``/``ausfuhrnachweis``) - aus Warenbewegung und Partner,
    unabhaengig von Preisen (auch der Lieferschein); ``None`` im Inland oder wenn keine Steuerfreiheit in Frage kommt."""
    from app.finance.steuerfindung.ust_id_pruefung import auslaendisch_eu, letzter_status

    bewegung = (header.get("bausteine") or {}).get("warenbewegung") or {}
    if str(bewegung.get("bestimmungsland") or "DE").upper() == "DE":
        return None
    partner = _partner(db, tenant_id, header) or {}
    vat_id = partner.get("vat_id") or ""
    fall = Steuerfall(
        richtung="verkauf", leistungsdatum=_tag(header.get("document_date")) or business_today(), warenklasse="regel",
        partner_land=str(partner.get("country") or "DE").upper()[:2] or "DE",
        partner_unternehmer=_UNTERNEHMER.get(str(partner.get("tax_type") or "")),
        abgangsland=str(bewegung.get("abgangsland") or "DE"), bestimmungsland=str(bewegung.get("bestimmungsland")),
        ust_id_status=letzter_status(db, tenant_id, vat_id) if vat_id and auslaendisch_eu(vat_id) else "NOT_CHECKED")
    return bestimme(fall, lambda art, am: Decimal("0")).wiedervorlage


def hinweistext(pruefung: list[dict[str, Any]]) -> Optional[str]:
    """Hinweise fuer den Belegkopf, je Position eine Zeile; ``None`` wenn alles stimmig ist."""
    zeilen = [f"Pos. {p['pos']}: {h}" for p in pruefung for h in p["hinweise"]]
    return "\n".join(zeilen) or None


def schluesselvorschlag(db: Session, tenant_id: str, header: dict[str, Any], artikel_nr: str) -> Optional[str]:
    """Steuerschluessel aus der freigegebenen Zuordnung fuer eine Position ohne gewaehlten Schluessel - oder ``None``."""
    pruefung = steuerpruefung(db, tenant_id, header, [{"line_number": 0, "article_number": artikel_nr, "tax_rate": 0}])
    return pruefung[0]["steuerschluessel"] if pruefung else None
