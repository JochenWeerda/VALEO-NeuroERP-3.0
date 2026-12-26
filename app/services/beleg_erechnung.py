"""E-Rechnung (XRechnung 3.0, UBL 2.1) aus dem DocFlow-Beleg (BELEG-052 Phase 2, 10.11.2026; Gutschrift 389 seit 15.12.).

Die XRechnung-Wege lasen nur den alten Rechnungsspeicher; Rechnungen entstehen seit der Belegmaske in DocFlow - fuer
sie gab es keine E-Rechnung (B2B-Pflicht, § 14 UStG). Hier: aus dem Belegvertrag (Partner, Positionen, Steuer je
Schluessel, Summen, Zahlungsbaustein) in den vorhandenen Generator (``einvoice_generator``), das XML als fuehrendes
Original ins GoBD-Archiv (``document_artifacts``) - vor jeder Auslieferung, eine Wiederholung legt kein zweites an.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.belegvertrag import Beleg
from app.core.exceptions import ValidationFailedError

E_RECHNUNG_ARTEN = {"sales_invoice": "380", "sales_credit_memo": "381",
                    # 389 = Gutschrift im Gutschriftsverfahren (selbst ausgestellte Rechnung, § 14 Abs. 2 Satz 2 UStG);
                    # eine gewoehnliche Eingangsrechnung stellt der Lieferant aus - fuer sie gibt es keine.
                    "purchase_invoice": "389"}

#: Besteuerung des Landwirts in der Gutschrift (Steuerkontext der Warenposition) -> BT-22-Hinweis bzw. Befreiung.
HINWEIS_GUTSCHRIFT = "Gutschrift"
HINWEIS_P24 = "Durchschnittssatz nach § 24 UStG"
GRUND_P19 = "Kein Ausweis von Umsatzsteuer, da Kleinunternehmer gemäß § 19 UStG"

# Einheiten nach UN/ECE Recommendation 20 (Pflicht in der XRechnung). Unbekanntes wird nicht geraten.
_EINHEIT_CODE = {"dt": "DTN", "kg": "KGM", "t": "TNE", "g": "GRM", "l": "LTR", "m3": "MTQ", "m": "MTR",
                 "stk": "C62", "st": "C62", "stueck": "C62", "h": "HUR", "ha": "HAR", "pal": "PF", "sack": "SA"}


def einheit_code(einheit: Optional[str], db: Optional[Session] = None, tenant_id: Optional[str] = None) -> str:
    """UN/ECE-Code der Einheit: zuerst die UN-Mengeneinheit des Mandantenstamms (a.eins-Feld, 24.11.2026), dann die
    Tabelle der Grundeinheiten. Unbekanntes wird nicht geraten."""
    from app.core.agrar_units import normalisiere

    schluessel = normalisiere(einheit).lower() if einheit else ""
    if db is not None and tenant_id and einheit:
        stamm = db.execute(text(
            "SELECT un_code FROM domain_shared.artikel_mengeneinheiten WHERE tenant_id = :t AND aktiv "
            "AND LOWER(einheit_kuerzel) IN (:roh, :norm) AND COALESCE(un_code, '') <> '' LIMIT 1"),
            {"t": tenant_id, "roh": str(einheit).strip().lower(), "norm": schluessel}).scalar()
        if stamm:
            return str(stamm)
    code = _EINHEIT_CODE.get(schluessel)
    if not code:
        raise ValidationFailedError(f"Einheit {einheit!r} hat keinen UN/ECE-Code fuer die E-Rechnung.")
    return code


def _verkaeufer(db: Session, tenant_id: str) -> dict[str, Any]:
    zeile = db.execute(text("SELECT name, settings FROM domain_shared.tenants WHERE id = :t"), {"t": tenant_id}).first()
    einstellungen = (zeile[1] if zeile else None) or {}
    adresse = einstellungen.get("anschrift") or einstellungen.get("standort") or {}
    kontakt = einstellungen.get("rechnungskontakt") or {}
    email = kontakt.get("email") or einstellungen.get("email", "")
    return {"name": einstellungen.get("firmenname") or (zeile[0] if zeile else None) or tenant_id, "street": adresse.get("strasse", ""),
            "postal_code": adresse.get("plz", ""), "city": adresse.get("ort", ""), "country_code": "DE",
            "vat_id": einstellungen.get("ust_id", ""), "email": email,
            "endpoint": kontakt.get("elektronische_adresse") or email, "contact_name": kontakt.get("name", ""),
            "phone": kontakt.get("telefon", ""), "iban": (einstellungen.get("bank") or {}).get("iban", "")}


#: Pflichtangaben des Verkaeufers fuer die XRechnung (BR-DE-2/5/6/7, PEPPOL-EN16931-R020) - fehlen sie, wird keine
#: ungueltige Rechnung erzeugt, sondern die fehlende Stammangabe angefordert.
_VERKAEUFER_PFLICHT = {"street": "Anschrift (Strasse)", "postal_code": "Anschrift (PLZ)", "city": "Anschrift (Ort)",
                       "endpoint": "elektronische Rechnungsadresse", "contact_name": "Rechnungskontakt (Name)",
                       "phone": "Rechnungskontakt (Telefon)", "email": "Rechnungskontakt (E-Mail)"}


def _steuerart(db: Session, tenant_id: str, schluessel: Optional[str], satz: Decimal) -> str:
    if schluessel:
        zeile = db.execute(text("SELECT reverse_charge, steuersatz FROM domain_erp.tax_keys "
                                "WHERE tenant_id = :t AND code = :c LIMIT 1"), {"t": tenant_id, "c": schluessel}).first()
        if zeile and zeile[0]:
            return "AE"  # Steuerschuldnerschaft des Leistungsempfaengers
    return "S" if satz > 0 else "E"


def _entscheidungen(db: Session, tenant_id: str, beleg_id: str) -> dict[int, dict[str, Any]]:
    """Bei der Freigabe festgehaltene Steuerentscheidung je Position (``metadata.steuerentscheidung``)."""
    return {int(n): dict(e) for n, e in db.execute(text(
        "SELECT line_number, metadata -> 'steuerentscheidung' FROM domain_docflow.document_items "
        "WHERE tenant_id = :t AND header_id = :h AND metadata ? 'steuerentscheidung'"),
        {"t": tenant_id, "h": beleg_id}).all() if n is not None and e}


def _landwirt(db: Session, tenant_id: str, kennung: str) -> dict[str, Any]:
    """Der Landwirt als Verkaeufer der Gutschrift (BG-4): Anschrift, Steuernummer/USt-IdNr., Kontakt, IBAN."""
    zeile = db.execute(text(
        "SELECT c.customer_number, bp.partner_number, c.company_name, c.contact_person, c.email AS c_email, c.phone AS c_phone, c.postal_code AS c_plz, "
        "c.city AS c_ort, c.country, c.tax_id, bp.name_1, bp.street, bp.house_number, bp.postal_code, bp.city, "
        "bp.vat_id, bp.tax_number, bp.email, bp.phone, bp.iban "
        "FROM domain_crm.customers c LEFT JOIN domain_crm.business_partners bp "
        "ON bp.partner_id = c.business_partner_id AND bp.tenant_id = c.tenant_id "
        "WHERE c.id = :id AND c.tenant_id = :t"), {"id": kennung, "t": tenant_id}).mappings().first()
    if not zeile:
        raise ValidationFailedError("E-Rechnung: der Landwirt der Gutschrift ist im Kundenstamm nicht zu finden.")

    def erstes(*werte: Any) -> str:
        return next((str(w).strip() for w in werte if w and str(w).strip()), "")

    name = erstes(zeile["name_1"], zeile["company_name"])
    email = erstes(zeile["email"], zeile["c_email"])
    return {"name": name, "street": " ".join(p for p in (zeile["street"], zeile["house_number"]) if p).strip(),
            "postal_code": erstes(zeile["postal_code"], zeile["c_plz"]), "city": erstes(zeile["city"], zeile["c_ort"]),
            "country_code": erstes(zeile["country"], "DE"), "vat_id": erstes(zeile["vat_id"], zeile["tax_id"]),
            "tax_number": erstes(zeile["tax_number"]), "email": email, "endpoint": email,
            # BT-29: wer die Gutschrift ausstellt, fuehrt den Landwirt unter eigener Nummer (BR-CO-26 ohne USt-IdNr.).
            "party_id": erstes(zeile["partner_number"], zeile["customer_number"]),
            "contact_name": erstes(zeile["contact_person"], name), "phone": erstes(zeile["phone"], zeile["c_phone"]),
            "iban": erstes(zeile["iban"]).replace(" ", "")}


def _gutschrift_parteien(db: Session, tenant_id: str, kennung: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Gutschrift 389: Verkaeufer ist der Landwirt, Kaeufer der Mandant, der die Gutschrift ausstellt."""
    landwirt = _landwirt(db, tenant_id, kennung)
    mandant = _verkaeufer(db, tenant_id)
    kaeufer = {k: mandant.get(k, "") for k in ("name", "street", "postal_code", "city", "country_code", "vat_id",
                                               "email", "endpoint")}
    fehlt = [f"{text_} des Landwirts" for feld, text_ in _VERKAEUFER_PFLICHT.items() if not landwirt.get(feld)]
    if not (landwirt.get("vat_id") or landwirt.get("tax_number")):  # BR-S-02 / BR-E-02
        fehlt.append("Steuernummer oder USt-IdNr. des Landwirts")
    fehlt += [f"{text_} des Mandanten" for feld, text_ in (("endpoint", "elektronische Rechnungsadresse"),
                                                           ("city", "Ort"), ("postal_code", "PLZ")) if not kaeufer.get(feld)]
    if fehlt:
        raise ValidationFailedError("Fuer die E-Rechnung fehlen Stammangaben: " + ", ".join(fehlt) + ".")
    return landwirt, kaeufer


def _gutschrift_steuer(db: Session, tenant_id: str, beleg: Beleg, zeilen: list[dict[str, Any]]) -> dict[str, Any]:
    """Besteuerung aus dem Steuerkontext der Warenposition (bei der Freigabe festgehalten, nie neu berechnet)."""
    kontext = {int(n): dict(k) for n, k in db.execute(text(
        "SELECT line_number, metadata -> 'gutschriftsverfahren' FROM domain_docflow.document_items "
        "WHERE tenant_id = :t AND header_id = :h AND metadata ? 'gutschriftsverfahren'"),
        {"t": tenant_id, "h": beleg.beleg_id}).all() if n is not None and k}
    hinweise, befreiungen = [HINWEIS_GUTSCHRIFT], {}
    for zeile in zeilen:
        art = (kontext.get(int(zeile["line_id"])) or {}).get("taxation_type") if str(zeile["line_id"]).isdigit() else None
        if art == "small_business":
            if zeile["vat_rate_percent"]:
                raise ValidationFailedError(f"Position {zeile['line_id']}: Kleinunternehmer (§ 19 UStG) mit "
                                            "ausgewiesener Steuer - keine E-Rechnung.")
            zeile["vat_category_code"] = "E"
            befreiungen["E"] = {"code": "", "reason": GRUND_P19}
        elif art == "ustg24_flat_rate" and HINWEIS_P24 not in hinweise:
            hinweise.append(HINWEIS_P24)
    return {"tax_exemptions": befreiungen, "notes": hinweise}


def xrechnung_eingabe(db: Session, tenant_id: str, beleg: Beleg) -> dict[str, Any]:
    if beleg.belegart not in E_RECHNUNG_ARTEN:
        raise ValidationFailedError(f"Fuer {beleg.belegart} gibt es keine E-Rechnung.")
    if beleg.status != "posted":
        raise ValidationFailedError("E-Rechnung nur fuer einen gebuchten Beleg.")
    if beleg.belegart == "purchase_invoice":
        if not beleg.gutschriftsverfahren:
            raise ValidationFailedError("E-Rechnung nur fuer eine Gutschrift im Gutschriftsverfahren - eine "
                                        "Eingangsrechnung stellt der Lieferant aus.")
        return _gutschrift_eingabe(db, tenant_id, beleg)
    from app.services.business_partner_service import BusinessPartnerService

    kennung = db.execute(text("SELECT customer_id FROM domain_docflow.document_headers WHERE id = :id AND tenant_id = :t"),
                         {"id": beleg.beleg_id, "t": tenant_id}).scalar()
    if not kennung:
        raise ValidationFailedError("E-Rechnung ohne Kunde nicht moeglich.")
    kunde = BusinessPartnerService(db, tenant_id).get_customer_party(str(kennung))
    kunde = {**kunde, "endpoint": kunde.get("endpoint") or kunde.get("email", "")}
    zahlung = beleg.bausteine.get("zahlung") or {}
    verkaeufer = _verkaeufer(db, tenant_id)
    fehlt = [text_ for feld, text_ in _VERKAEUFER_PFLICHT.items() if not verkaeufer.get(feld)]
    if not kunde.get("endpoint"):
        fehlt.append("elektronische Rechnungsadresse des Kunden")
    fehlt += [f"{text_} des Kunden" for feld, text_ in (("city", "Ort"), ("postal_code", "PLZ"))  # BR-DE-8/9
              if not kunde.get(feld)]
    if fehlt:
        raise ValidationFailedError("Fuer die E-Rechnung fehlen Stammangaben: " + ", ".join(fehlt) + ".")
    zeilen = _zeilen(db, tenant_id, beleg)
    from app.services.erechnung_steuer import steuerangaben

    zusatz = steuerangaben(beleg, _entscheidungen(db, tenant_id, beleg.beleg_id), zeilen, verkaeufer, kunde)
    summen = beleg.summen
    daten = {
        **zusatz,
        "invoice_number": beleg.beleg_nr, "invoice_date": beleg.belegdatum.isoformat(),
        "invoice_type_code": E_RECHNUNG_ARTEN[beleg.belegart], "currency": beleg.waehrung,
        "buyer_reference": (beleg.bausteine.get("referenzen") or {}).get("fremde_referenz") or beleg.beleg_nr,
        "payment_due_date": zahlung.get("faellig_am", ""),
        # Zahlungstext aus dem Stamm (beleg_kopfauswahl), sonst die Bedingung selbst (Altbelege mit Freitext).
        "payment_terms_text": zahlung.get("zahlungstext") or zahlung.get("zahlungsbedingung", ""),
        "supplier": verkaeufer, "customer": kunde, "lines": zeilen,
        "total_net": float(summen.netto if summen else 0), "total_vat": float(summen.steuer if summen else 0),
        "total_gross": float(summen.brutto if summen else 0),
        # Fremde Waehrung: Steuer zusaetzlich in Euro (BT-6/BT-111) mit dem bei der Freigabe festgehaltenen Kurs.
        **_steuer_in_euro(beleg.bausteine.get("umrechnung") or {}),
    }
    from app.finance.steuerfindung.anzahlung import verrechnung
    from app.services.erechnung_steuer import pruefe_dreieck

    # Schlussrechnung: verrechnete Anzahlungen als BT-113, Restbetrag als BT-115, Bezug BT-25/26 (gleiche Quelle wie
    # die Buchung - anzahlung.verrechnung).
    anzahlungen = verrechnung(db, tenant_id, {"doc_type": beleg.belegart, "bausteine": beleg.bausteine,
                                              "customer_id": str(kennung), "id": beleg.beleg_id,
                                              "total_gross": daten["total_gross"]})
    if anzahlungen:
        daten["prepaid_amount"] = float(sum(a["betrag"] for a in anzahlungen))
        daten["preceding_invoices"] = [{"id": a["nummer"], "date": a["datum"].isoformat() if a["datum"] else ""}
                                       for a in anzahlungen]
    pruefe_dreieck(daten, beleg.bausteine.get("dreiecksgeschaeft") or {})
    return daten


def _zeilen(db: Session, tenant_id: str, beleg: Beleg) -> list[dict[str, Any]]:
    return [{
        "line_id": str(p.pos_nr), "article": p.artikel_nr, "description": p.bezeichnung or p.artikel_nr,
        "quantity": float(p.menge), "unit_code": einheit_code(p.einheit, db, tenant_id),
        "unit_price_net": float(p.einzelpreis or 0), "line_net_amount": float(p.netto or 0),
        "vat_rate_percent": float(p.steuersatz or 0),
        "vat_category_code": _steuerart(db, tenant_id, p.steuerschluessel, Decimal(str(p.steuersatz or 0))),
    } for p in beleg.positionen]


def _gutschrift_eingabe(db: Session, tenant_id: str, beleg: Beleg) -> dict[str, Any]:
    """Gutschrift 389 (Selbstfakturierung, 15.12.2026): der Mandant stellt sie im Namen des Landwirts aus und zahlt.

    Verkaeufer = Landwirt (Zahlung auf seine IBAN), Kaeufer = Mandant; die Besteuerung des Landwirts (Regel, § 24,
    § 19) kommt aus dem bei der Freigabe festgehaltenen Steuerkontext der Warenposition.
    """
    kennung = db.execute(text("SELECT supplier_id FROM domain_docflow.document_headers WHERE id = :id AND tenant_id = :t"),
                         {"id": beleg.beleg_id, "t": tenant_id}).scalar()
    if not kennung:
        raise ValidationFailedError("E-Rechnung: die Gutschrift nennt keinen Landwirt.")
    landwirt, mandant = _gutschrift_parteien(db, tenant_id, str(kennung))
    zeilen = _zeilen(db, tenant_id, beleg)
    zahlung = beleg.bausteine.get("zahlung") or {}
    summen = beleg.summen
    return {
        **_gutschrift_steuer(db, tenant_id, beleg, zeilen),
        "invoice_number": beleg.beleg_nr, "invoice_date": beleg.belegdatum.isoformat(),
        "invoice_type_code": E_RECHNUNG_ARTEN["purchase_invoice"], "currency": beleg.waehrung,
        "buyer_reference": (beleg.bausteine.get("referenzen") or {}).get("fremde_referenz") or beleg.beleg_nr,
        "payment_due_date": zahlung.get("faellig_am", ""),
        "payment_terms_text": zahlung.get("zahlungstext") or zahlung.get("zahlungsbedingung", ""),
        "supplier": landwirt, "customer": mandant, "lines": zeilen,
        "total_net": float(summen.netto if summen else 0), "total_vat": float(summen.steuer if summen else 0),
        "total_gross": float(summen.brutto if summen else 0),
    }


def _steuer_in_euro(umrechnung: dict) -> dict:
    if not umrechnung.get("steuer_eur"):
        return {}
    return {"tax_currency": "EUR", "total_vat_tax_currency": float(umrechnung["steuer_eur"]),
            "exchange_rate_note": umrechnung.get("angabe")}


def archivierte_xrechnung(db: Session, tenant_id: str, beleg_id: str) -> Optional[tuple[str, bytes]]:
    zeile = db.execute(text("""
        SELECT file_name, content_bytes FROM domain_docflow.document_artifacts
        WHERE tenant_id = :t AND header_id = :h AND artifact_type = 'xml' AND content_bytes IS NOT NULL
        ORDER BY version DESC LIMIT 1
    """), {"t": tenant_id, "h": beleg_id}).first()
    return (str(zeile[0]), bytes(zeile[1])) if zeile else None


def erzeuge_und_archiviere(db: Session, tenant_id: str, beleg: Beleg, akteur: Optional[str]) -> tuple[str, bool]:
    """XRechnung bauen, mit dem KoSIT-Validator pruefen und archivieren. Gibt (Dateiname, neu) zurueck.

    Gleicher Inhalt wird nicht doppelt archiviert. Der Pruefbericht (Regelversion, Dokument-Hash, Meldungen) liegt
    als eigenes Artefakt neben dem Original; abgelehnt = keine E-Rechnung (Qualitaetsprinzip 07.12.2026).
    """
    from app.core.gobd_artifact import register_artifact, sha256_hex
    from app.services.einvoice_generator import build_xrechnung_xml
    from app.services.einvoice_validierung import pflicht, pruefe_xrechnung

    xml = build_xrechnung_xml(xrechnung_eingabe(db, tenant_id, beleg)).encode("utf-8")
    hash_ = sha256_hex(xml)
    dateiname = f"XRechnung_{beleg.beleg_nr}.xml".replace("/", "-")
    schon = db.execute(text(
        "SELECT 1 FROM domain_docflow.document_artifacts WHERE tenant_id = :t AND header_id = :h "
        "AND artifact_type = 'xml' AND content_hash_sha256 = :x"), {"t": tenant_id, "h": beleg.beleg_id, "x": hash_}).first()
    if schon:
        return dateiname, False
    pruefung = pruefe_xrechnung(xml, dateiname)
    if pruefung is None and pflicht():
        raise ValidationFailedError("E-Rechnung nicht erzeugt: der Referenzvalidator (KoSIT) ist nicht verfuegbar.")
    if pruefung is not None and not pruefung.angenommen:
        raise ValidationFailedError("E-Rechnung vom KoSIT-Validator abgelehnt: " + "; ".join(pruefung.meldungen[:5]))
    register_artifact(db=db, tenant_id=tenant_id, doc_number=beleg.beleg_nr, artifact_type="xml",
                      content_hash_sha256=hash_, storage_key=f"einvoice/xrechnung/{beleg.beleg_nr}",
                      file_name=dateiname, created_by=akteur, doc_type=beleg.belegart, content=xml)
    bericht = _pruefbericht(pruefung, hash_)
    register_artifact(db=db, tenant_id=tenant_id, doc_number=beleg.beleg_nr, artifact_type="other",
                      content_hash_sha256=sha256_hex(bericht), storage_key=f"einvoice/pruefbericht/{beleg.beleg_nr}",
                      file_name=f"Pruefbericht_{dateiname}", created_by=akteur, doc_type=beleg.belegart,
                      content=bericht)
    return dateiname, True


def _pruefbericht(pruefung: Any, dokument_hash: str) -> bytes:
    """KoSIT-Bericht (enthaelt Validatorversion, Szenario und Dokument-Hash) - oder ein Vermerk "nicht geprueft"."""
    if pruefung is not None and pruefung.bericht:
        return pruefung.bericht.encode("utf-8")
    from app.services.einvoice_validierung import REGELVERSION

    return (f'<?xml version="1.0" encoding="UTF-8"?><pruefvermerk status="nicht_geprueft" regelversion="{REGELVERSION}"'
            f' dokument_sha256="{dokument_hash}">Referenzvalidator nicht verfuegbar</pruefvermerk>').encode("utf-8")
