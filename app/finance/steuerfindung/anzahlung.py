"""Anzahlungen bei steuerfreien EU-Lieferungen und im Dreiecksgeschaeft: Kz 41/42 und ZM erst mit der Ausfuehrung.

Fachliche Vorgabe 07.12.2026 (Fall 19, docs/specs/steuer/anzahlungen-kz42.md):

* Fuer steuerfreie innergemeinschaftliche Lieferungen und die Lieferung des ersten Abnehmers im Dreiecksgeschaeft
  entsteht mit der Anzahlung nichts Meldepflichtiges: Kz 41/42 und die ZM werden erst im Zeitraum der Ausfuehrung
  bedient (§ 18a Abs. 1, Abs. 8 UStG; die Mindest-Istversteuerung des § 13 Abs. 1 Nr. 1 a Satz 4 UStG betrifft nur
  steuerpflichtige Umsaetze).
* Die Schlussrechnung weist das **gesamte** Nettoentgelt aus (§ 14 Abs. 5 UStG) - Anzahlungen und Restzahlung
  zusammen; die verrechneten Anzahlungsrechnungen nennt der Baustein ``abrechnung`` (Belegpositionen sind nie
  negativ, Abzugszeilen gibt es deshalb nicht).
* Keine doppelte Erfassung: Anzahlungszeilen laufen ueber den **freigegebenen Anzahlungsschluessel**
  der Zuordnung (``anzahlung_steuerschluessel``), dessen Erloeskonto keiner Kennzahl 41/42 zugeordnet ist. Das System
  schlaegt ihn vor (``steuerschluessel`` im Pruefergebnis) - der Anwender waehlt keinen Schluessel (Prinzip
  07.12.2026: Komplexitaet im Backend). Ein anderer Schluessel oder ein Kz-41/42-Konto ist eine Abweichung an der
  Position und eine Klaerung in der Voranmeldung. Die ZM lehnt Anzahlungszeilen ab.

Keine eigene Buchungslogik: gebucht wird wie bisher je Steuerschluessel; Schluessel und Anzahlungskonto legt die
Kanzlei einmal in der Zuordnung fest.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

#: Kategorien, deren Bemessungsgrundlage erst mit der Ausfuehrung gemeldet wird - und ihre Kennzahl.
MELDEKATEGORIEN = {"EU_INTRA_COMMUNITY_SUPPLY": "41", "EU_TRIANGULAR_INTERMEDIARY_SALE": "42"}


def kz_erloeskonten(db: Session, tenant_id: str, am: date) -> dict[str, str]:
    """Erloeskonto -> Kennzahl (41/42) nach den am Stichtag freigegebenen Zuordnungen."""
    from app.finance.steuerfindung.voranmeldung import _freigegeben, ziele

    return {konto: ziel.kennzahl for z in _freigegeben(db, tenant_id, am) if z["richtung"] == "verkauf"
            for konto, ziel in ziele(z) if ziel.feld == "bemessung" and ziel.kennzahl in MELDEKATEGORIEN.values()}


def _schluesselkonten(db: Session, tenant_id: str, codes: set[str], am: date) -> dict[str, str]:
    if not codes:
        return {}
    return {str(c): str(k).strip() for c, k in db.execute(text(
        "SELECT DISTINCT ON (code) code, revenue_account FROM domain_erp.tax_keys WHERE tenant_id = :t "
        "AND code = ANY(:codes) AND gueltig_von <= :am AND (gueltig_bis IS NULL OR gueltig_bis >= :am) "
        "ORDER BY code, gueltig_von DESC"), {"t": tenant_id, "codes": sorted(codes), "am": am}).all() if k}


def _anzahlungsrechnungen(db: Session, tenant_id: str, header: dict[str, Any], nummern: list[str]) -> dict[str, Decimal]:
    """Verrechnete Anzahlungsrechnungen desselben Kunden: Nummer -> Nettobetrag (fehlende fehlen im Ergebnis)."""
    if not nummern:
        return {}
    return {str(n): Decimal(str(b or 0)) for n, b in db.execute(text(
        "SELECT doc_number, total_net FROM domain_docflow.document_headers WHERE tenant_id = :t "
        "AND doc_type = 'sales_invoice' AND doc_number = ANY(:nr) AND customer_id = :kunde AND deleted_at IS NULL "
        "AND status NOT IN ('cancelled', 'reversed') "
        "AND bausteine -> 'abrechnung' ->> 'rechnungsart' = 'anzahlungsrechnung'"),
        {"t": tenant_id, "nr": nummern, "kunde": str(header.get("customer_id") or "")}).all()}


def _markiere(ergebnis: dict[str, Any], schluessel: str, text_: str, fehler: bool) -> None:
    ergebnis[schluessel] = True
    ergebnis.pop("zm_nachweis", None)
    # Die Schluesselabweichung gegen die Lieferzuordnung gilt fuer Anzahlungszeilen nicht - sie laufen bewusst ueber
    # einen anderen Schluessel; massgeblich ist allein, dass dessen Erloeskonto keine Kz 41/42 bedient.
    ergebnis["hinweise"] = [h for h in ergebnis.get("hinweise", []) if not str(h).startswith("Steuerschluessel ")]
    ergebnis["hinweise"].append(text_)
    ergebnis["abweichung"] = fehler or any(str(h).startswith("Pruefbedarf") for h in ergebnis["hinweise"])


def pruefe(db: Session, tenant_id: str, header: dict[str, Any], positionen: list[dict[str, Any]],
           ergebnis: list[dict[str, Any]], am: date) -> list[dict[str, Any]]:
    """Ergaenzt die Steuerpruefung einer Anzahlungs- oder Schlussrechnung (``bausteine.abrechnung``)."""
    abrechnung = (header.get("bausteine") or {}).get("abrechnung") or {}
    art = abrechnung.get("rechnungsart")
    if header.get("doc_type") != "sales_invoice" or art not in ("anzahlungsrechnung", "schlussrechnung"):
        return ergebnis
    meldepflichtig = [e for e in ergebnis if e["kategorie"] in MELDEKATEGORIEN]
    if art == "schlussrechnung":
        _schlussrechnung(db, tenant_id, header, positionen, meldepflichtig, abrechnung)
        return ergebnis
    from app.finance.steuerfindung.zuordnungen import aktuell
    from app.finance.steuerschluessel import kontenrahmen

    zeilen = {p.get("line_number"): p for p in positionen}
    rahmen = kontenrahmen(db, tenant_id) or "SKR03"
    soll = {k: (aktuell(db, tenant_id, k, "verkauf", am, rahmen) or {}).get("anzahlung_steuerschluessel")
            for k in MELDEKATEGORIEN}
    kz = kz_erloeskonten(db, tenant_id, am)
    codes = {str(p.get("tax_code")) for p in positionen if p.get("tax_code")} | {c for c in soll.values() if c}
    konten = _schluesselkonten(db, tenant_id, codes, am)
    for e in meldepflichtig:
        pos = zeilen.get(e["pos"]) or {}
        vorschlag = soll.get(e["kategorie"])
        e["steuerschluessel"] = vorschlag  # Vorschlag fuer die Position (schluesselvorschlag, Maske)
        gewaehlt = str(pos.get("tax_code") or "") or vorschlag or ""
        konto = konten.get(gewaehlt)
        if not vorschlag:
            ziel, fehler = ("Anzahlungsschluessel in der Zuordnung noch nicht freigegeben - Klaerung durch die "
                            "Kanzlei", True)
        elif gewaehlt != vorschlag:
            ziel, fehler = f"Steuerschluessel {gewaehlt} statt des freigegebenen Anzahlungsschluessels {vorschlag}", True
        elif konto is None:
            ziel, fehler = "Erloeskonto des Anzahlungsschluessels unbekannt - Klaerung", True
        elif konto in kz:
            ziel, fehler = f"Erloeskonto {konto} bedient Kz {kz[konto]} - Anzahlungskonto verwenden", True
        else:
            ziel, fehler = f"Anzahlungskonto {konto} (keine Kz 41/42)", False
        _markiere(e, "anzahlung", "Anzahlung: Kz 41/42 und ZM erst mit der Ausfuehrung (Schlussrechnung); "
                  + ziel + ".", fehler)
    return ergebnis


def _schlussrechnung(db: Session, tenant_id: str, header: dict[str, Any], positionen: list[dict[str, Any]],
                     meldepflichtig: list[dict[str, Any]], abrechnung: dict[str, Any]) -> None:
    """Schlussrechnung: weist das Gesamtentgelt aus (Kz 41/42 und ZM im Ausfuehrungszeitraum); die verrechneten
    Anzahlungsrechnungen muessen existieren, vom selben Kunden stammen und duerfen das Entgelt nicht uebersteigen."""
    if not meldepflichtig:
        return
    zeilen = {p.get("line_number"): p for p in positionen}
    entgelt = sum((Decimal(str((zeilen.get(e["pos"]) or {}).get("line_total_net") or 0)) for e in meldepflichtig),
                  Decimal(0))
    nummern = [n.strip() for n in str(abrechnung.get("anzahlungsrechnungen") or "").replace(";", ",").split(",")
               if n.strip()]
    gefunden = _anzahlungsrechnungen(db, tenant_id, header, nummern)
    verrechnet = sum(gefunden.values(), Decimal(0))
    fehler = []
    fehlt = [n for n in nummern if n not in gefunden]
    if fehlt:
        fehler.append("Anzahlungsrechnungen nicht gefunden (Nummer, Kunde, Rechnungsart): " + ", ".join(fehlt))
    if verrechnet > entgelt:
        fehler.append(f"Anzahlungen {verrechnet:.2f} uebersteigen das Gesamtentgelt {entgelt:.2f}")
    ziel = meldepflichtig[0]
    ziel["hinweise"] = [*ziel.get("hinweise", []),
                        f"Schlussrechnung: Gesamtentgelt {entgelt:.2f} in Kz 41/42 und ZM; verrechnete Anzahlungen "
                        f"{verrechnet:.2f}, Restforderung {entgelt - verrechnet:.2f}."
                        + (" " + "; ".join(fehler) + "." if fehler else "")]
    if fehler:
        ziel["abweichung"] = True


def verrechnung(db: Session, tenant_id: str, header: dict[str, Any]) -> list[dict[str, Any]]:
    """Buchhalterische Verrechnung der Anzahlungen mit der Schlussrechnung (Anzahlungskonto an Forderung).

    Je verrechneter Anzahlungsrechnung: Nummer, Datum, Betrag und das Anzahlungskonto, auf das sie gebucht wurde (Erloes-
    konto ihres Steuerschluessels). Klaerung statt Buchung: Anzahlungsrechnung nicht gebucht, mit Steuer (steuerpflichtige
    Anzahlungen sind nicht Teil dieses Schritts), ohne Anzahlungskonto oder schon in einer anderen gebuchten
    Schlussrechnung verrechnet (keine Doppelbuchung). Leer, wenn der Beleg keine Schlussrechnung ist.
    """
    from app.core.exceptions import ConflictError, ValidationFailedError

    abrechnung = (header.get("bausteine") or {}).get("abrechnung") or {}
    if header.get("doc_type") != "sales_invoice" or abrechnung.get("rechnungsart") != "schlussrechnung":
        return []
    nummern = [n.strip() for n in str(abrechnung.get("anzahlungsrechnungen") or "").replace(";", ",").split(",")
               if n.strip()]
    ergebnis: list[dict[str, Any]] = []
    for nummer in nummern:
        zeile = db.execute(text("""
            SELECT h.id, h.document_date::date AS datum, h.status, h.total_net, h.total_tax, h.total_gross
            FROM domain_docflow.document_headers h
            WHERE h.tenant_id = :t AND h.doc_type = 'sales_invoice' AND h.doc_number = :nr AND h.deleted_at IS NULL
              AND h.customer_id = :kunde AND h.bausteine -> 'abrechnung' ->> 'rechnungsart' = 'anzahlungsrechnung'
        """), {"t": tenant_id, "nr": nummer, "kunde": str(header.get("customer_id") or "")}).mappings().first()
        if not zeile or zeile["status"] != "posted":
            raise ValidationFailedError(f"Anzahlungsrechnung {nummer} ist nicht gebucht oder gehoert nicht zum Kunden "
                                        "- Schlussrechnung nicht buchbar.")
        if Decimal(str(zeile["total_tax"] or 0)) != 0:
            raise ValidationFailedError(f"Anzahlungsrechnung {nummer} enthaelt Umsatzsteuer - die Verrechnung "
                                        "steuerpflichtiger Anzahlungen ist nicht Teil dieses Schritts (Klaerung).")
        doppelt = db.execute(text("""
            SELECT doc_number FROM domain_docflow.document_headers
            WHERE tenant_id = :t AND doc_type = 'sales_invoice' AND status = 'posted' AND deleted_at IS NULL
              AND id::text <> :eigen AND bausteine -> 'abrechnung' ->> 'rechnungsart' = 'schlussrechnung'
              AND :nr = ANY(regexp_split_to_array(replace(coalesce(bausteine -> 'abrechnung' ->> 'anzahlungsrechnungen',
                                                                   ''), ' ', ''), '[,;]'))
            LIMIT 1
        """), {"t": tenant_id, "eigen": str(header.get("id") or ""), "nr": nummer}).scalar()
        if doppelt:
            raise ConflictError(f"Anzahlungsrechnung {nummer} ist schon mit Schlussrechnung {doppelt} verrechnet.")
        konten = {str(k).strip() for (k,) in db.execute(text("""
            SELECT DISTINCT tk.revenue_account FROM domain_docflow.document_items i
            JOIN domain_erp.tax_keys tk ON tk.tenant_id = i.tenant_id AND tk.code = i.tax_code
            WHERE i.tenant_id = :t AND i.header_id = :h AND COALESCE(tk.revenue_account, '') <> ''
        """), {"t": tenant_id, "h": zeile["id"]}).all()}
        if len(konten) != 1:
            raise ValidationFailedError(f"Anzahlungskonto der Anzahlungsrechnung {nummer} nicht eindeutig bestimmbar "
                                        f"({', '.join(sorted(konten)) or 'keins'}).")
        ergebnis.append({"nummer": nummer, "datum": zeile["datum"], "konto": konten.pop(),
                         "betrag": Decimal(str(zeile["total_gross"] or 0)).quantize(Decimal("0.01"))})
    if sum((v["betrag"] for v in ergebnis), Decimal(0)) > Decimal(str(header.get("total_gross") or 0)):
        raise ValidationFailedError("Verrechnete Anzahlungen uebersteigen den Rechnungsbetrag der Schlussrechnung.")
    return ergebnis


def ustva_klaerungen(db: Session, tenant_id: str, perioden: list[str], kz_konten: set[str]) -> list[str]:
    """Anzahlungsrechnungen, deren Buchung ein Kz-41/42-Erloeskonto beruehrt - dort waeren sie doppelt erfasst."""
    if not kz_konten:
        return []
    zeilen = db.execute(text("""
        SELECT DISTINCT je.period, h.doc_number, coa.account_number
        FROM domain_docflow.document_postings p
        JOIN domain_docflow.document_headers h ON (h.tenant_id, h.id) = (p.tenant_id, p.header_id)
        JOIN domain_erp.journal_entries je ON je.tenant_id = p.tenant_id AND je.id = p.journal_entry_id
        JOIN domain_erp.journal_entry_lines jel ON jel.journal_entry_id = je.id
        JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = je.tenant_id
        WHERE p.tenant_id = :t AND p.posting_type = 'post' AND je.status IN ('posted', 'reversed') AND je.period = ANY(:ps)
          AND coa.account_number = ANY(:konten)
          AND h.bausteine -> 'abrechnung' ->> 'rechnungsart' = 'anzahlungsrechnung'
        ORDER BY 1, 2
    """), {"t": tenant_id, "ps": perioden, "konten": sorted(kz_konten)}).all()
    return [f"{periode}: Anzahlungsrechnung {nummer} ist auf Erloeskonto {konto} (Kz 41/42) gebucht - Anzahlungen "
            "erst mit der Ausfuehrung melden (Anzahlungskonto verwenden)." for periode, nummer, konto in zeilen]
