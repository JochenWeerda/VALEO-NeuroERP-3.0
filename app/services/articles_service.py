"""Helper functions for the Articles domain."""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlalchemy import String, func, or_, text
from sqlalchemy.orm import Session

from app.auth.bereich_roles import hat_marge_sicht
from app.finance.steuerschluessel import Steuerklaerung, satz_des_schluessels
from app.services.saatgut_position import deklaration_pruefen
from app.infrastructure.models import Article as ArticleModel
from app.api.v1.schemas.inventory import Article


def resolve_article_tenant(payload_tenant_id: Optional[str], tenant_id: str) -> str:
    requested_tenant = (payload_tenant_id or "").strip()
    if requested_tenant and requested_tenant != tenant_id:
        raise HTTPException(status_code=403, detail="Article payload belongs to a different tenant")
    return tenant_id


def get_article_or_404(db: Session, article_id: str, tenant_id: str) -> ArticleModel:
    article = (
        db.query(ArticleModel)
        .filter(
            or_(ArticleModel.id == article_id, ArticleModel.article_number == article_id),
            ArticleModel.tenant_id == tenant_id,
            ArticleModel.is_active == True,  # noqa: E712
            ArticleModel.deleted_at.is_(None),
        )
        .first()
    )
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    return article


def build_article_dq_datensatz(data: dict) -> dict[str, object]:
    return {
        "artikel_nr": data.get("article_number"),
        "bezeichnung": data.get("name"),
        "einheit": data.get("unit"),
        "mehrwertsteuersatz_pct": float(data["mehrwertsteuer_prozent"]) if data.get("mehrwertsteuer_prozent") is not None else None,
        "ean_code": data.get("ean_code"),
    }


def artikel_ids_mit_kennung(code: str):
    """Artikel mit dieser aktiven Kennung (GTIN, Herstellernummer, BVL-Kennnummer ...): Codes stehen nicht mehr in
    der Volltextsuche des Artikels, sondern in ``artikel_kennungen`` (ADR artikelvarianten-katalogquellen, Punkt 8)."""
    return text(
        "SELECT artikel_id FROM domain_inventory.artikel_kennungen WHERE code = :code "
        "AND (gueltig_bis IS NULL OR gueltig_bis >= current_date)"
    ).bindparams(code=code.strip()).columns(artikel_id=String)


def fulltext_filter(query, search_term: str):
    """Apply PostgreSQL fulltext search with relevance ranking.

    For terms >= 2 chars, uses plainto_tsquery against the GIN-indexed
    search_vector column.  Falls back to ILIKE for very short terms
    where stemming adds no value.
    """
    if len(search_term) < 2:
        like = f"%{search_term}%"
        return query.filter(
            or_(
                ArticleModel.name.ilike(like),
                ArticleModel.article_number.ilike(like),
            )
        ), None

    ts_query = func.plainto_tsquery(text("'german'"), search_term)
    rank = func.ts_rank(ArticleModel.search_vector, ts_query)

    like = f"%{search_term}%"
    filtered = query.filter(
        or_(
            ArticleModel.search_vector.op("@@")(ts_query),
            ArticleModel.name.ilike(like),
            ArticleModel.article_number.ilike(like),
            ArticleModel.id.in_(artikel_ids_mit_kennung(search_term)),
        )
    )
    return filtered, rank


def _bool_attr(row: ArticleModel, name: str, default: bool = False) -> bool:
    value = getattr(row, name, default)
    return default if value is None else bool(value)


def _non_negative_attr(row: ArticleModel, name: str):
    value = getattr(row, name, 0) or 0
    return value if value >= 0 else 0


def _storage_locations(row: ArticleModel) -> list[str]:
    locations = getattr(row, "lagerorte", None) or []
    if not isinstance(locations, list):
        return [str(locations)]

    normalized: list[str] = []
    for location in locations:
        if isinstance(location, str):
            normalized.append(location)
        elif isinstance(location, dict):
            value = location.get("warehouse_code") or location.get("code") or location.get("name")
            if value:
                normalized.append(str(value))
        elif location is not None:
            normalized.append(str(location))
    return normalized


def to_article_schema(row: ArticleModel) -> Article:
    return Article.model_validate(
        {
            "id": str(row.id),
            "tenant_id": str(row.tenant_id),
            "article_number": row.article_number,
            "name": row.name,
            "description": row.description,
            "description2": getattr(row, "description2", None),
            "short_description": getattr(row, "short_description", None),
            "suchbegriff": row.suchbegriff,
            "matchcode2": getattr(row, "matchcode2", None),
            "hersteller": row.hersteller,
            "herkunftsland": row.herkunftsland,
            "naehrwertangaben": row.naehrwertangaben,
            "mhd_erforderlich": bool(row.mhd_erforderlich),
            "lagerartikel": bool(row.lagerartikel),
            "mehrwertsteuer_prozent": row.mehrwertsteuer_prozent,
            "steuerschluessel_verkauf": getattr(row, "steuerschluessel_verkauf", None),
            "steuerschluessel_einkauf": getattr(row, "steuerschluessel_einkauf", None),
            "warengruppe": row.warengruppe,
            "warengruppe_id": getattr(row, "warengruppe_id", None),
            "warengruppe_nr": getattr(row, "warengruppe_nr", None),
            "warengruppe_bezeichnung": getattr(row, "warengruppe_bezeichnung", None),
            "kontenfindungsgruppe": getattr(row, "kontenfindungsgruppe", None),
            "gefahrgutklasse": row.gefahrgutklasse,
            "gefahrgut_un_nummer": getattr(row, "gefahrgut_un_nummer", None),
            "gefahrgut_verpackungsgruppe": getattr(row, "gefahrgut_verpackungsgruppe", None),
            "gefahrgut_anhaenge": getattr(row, "gefahrgut_anhaenge", None),
            "lagerorte": _storage_locations(row),
            "chargenpflicht": bool(row.chargenpflicht),
            "qs_pruefung_erforderlich": bool(row.qs_pruefung_erforderlich),
            "zolltarifnummer": row.zolltarifnummer,
            "bio_kennzeichnung": bool(row.bio_kennzeichnung),
            "gmp_plus_relevanz": bool(row.gmp_plus_relevanz),
            "kennzeichnung_bio": getattr(row, "kennzeichnung_bio", None),
            "kennzeichnung_vegan": getattr(row, "kennzeichnung_vegan", None),
            "kennzeichnung_vegetarisch": getattr(row, "kennzeichnung_vegetarisch", None),
            "kennzeichnung_allergene": getattr(row, "kennzeichnung_allergene", None),
            "kennzeichnung_herkunft": getattr(row, "kennzeichnung_herkunft", None),
            "lager_min_temperatur": getattr(row, "lager_min_temperatur", None),
            "lager_max_temperatur": getattr(row, "lager_max_temperatur", None),
            "lager_lagerdauer_tage": getattr(row, "lager_lagerdauer_tage", None),
            "lager_zentral": _bool_attr(row, "lager_zentral"),
            "lager_silo": _bool_attr(row, "lager_silo"),
            "analyse_protein": getattr(row, "analyse_protein", None),
            "analyse_feuchtigkeit": getattr(row, "analyse_feuchtigkeit", None),
            "analyse_schadex": getattr(row, "analyse_schadex", None),
            "analyse_fremdstoffe": getattr(row, "analyse_fremdstoffe", None),
            "analyse_sonstiges": getattr(row, "analyse_sonstiges", None),
            "ean_code": getattr(row, "ean_code", None),
            "kunden_artikelnummer": getattr(row, "kunden_artikelnummer", None),
            "verwendungszweck": getattr(row, "verwendungszweck", None),
            "nachhaltige_biomasse": _bool_attr(row, "nachhaltige_biomasse"),
            "pool_artikel": _bool_attr(row, "pool_artikel"),
            "rabatt_auftrag_rechnung": getattr(row, "rabatt_auftrag_rechnung", None),
            "rabatt_lose": getattr(row, "rabatt_lose", None),
            "rabatt_selbstabholer": getattr(row, "rabatt_selbstabholer", None),
            "zu_abschlag_1_code": getattr(row, "zu_abschlag_1_code", None),
            "zu_abschlag_1_prozent": getattr(row, "zu_abschlag_1_prozent", None),
            "zu_abschlag_2_code": getattr(row, "zu_abschlag_2_code", None),
            "zu_abschlag_2_prozent": getattr(row, "zu_abschlag_2_prozent", None),
            "berechne_zu_abschlag_auf_netto": _bool_attr(row, "berechne_zu_abschlag_auf_netto"),
            "einfuegen_summe_nach_zu_abschlag": _bool_attr(row, "einfuegen_summe_nach_zu_abschlag"),
            "skontofaehig": _bool_attr(row, "skontofaehig", True),
            "warenrueckverguetung": _bool_attr(row, "warenrueckverguetung"),
            "bonus_faehig": _bool_attr(row, "bonus_faehig"),
            "rabattfaehig": _bool_attr(row, "rabattfaehig", True),
            "unit": row.unit,
            "category": row.category,
            "subcategory": row.subcategory,
            "customer_article_number": getattr(row, "customer_article_number", None),
            "purchase_price": row.purchase_price,
            "sales_price": row.sales_price,
            "currency": row.currency or "EUR",
            "min_stock": row.min_stock,
            "max_stock": row.max_stock,
            "weight": row.weight,
            "dimensions": row.dimensions,
            "mengeneinheitengruppe_id": getattr(row, "mengeneinheitengruppe_id", None),
            "mengeneinheitengruppe_nr": getattr(row, "mengeneinheitengruppe_nr", None),
            "mengeneinheitengruppe_bezeichnung": getattr(row, "mengeneinheitengruppe_bezeichnung", None),
            "preiseinheit_abweichend": getattr(row, "preiseinheit_abweichend", None),
            "saatgut_koerner_je_eh": getattr(row, "saatgut_koerner_je_eh", None),
            "saatgut_kornbezug": getattr(row, "saatgut_kornbezug", None),
            "kalkulation_preiseinheit": (getattr(row, "preiseinheit_abweichend", None)
                                         or getattr(row, "gruppe_preiseinheit", None)),
            "current_stock": _non_negative_attr(row, "current_stock"),
            "reserved_stock": _non_negative_attr(row, "reserved_stock"),
            "available_stock": _non_negative_attr(row, "available_stock"),
            "is_active": row.is_active,
            "image_url": getattr(row, "image_url", None),
            "created_at": row.created_at,
            "updated_at": row.updated_at,
            "deleted_at": row.deleted_at,
        }
    )


def warengruppe_id_zur_nummer(db: Session, tenant_id: str, gruppe_nr: Optional[str]) -> Optional[str]:
    """Die aktive Warengruppe des Mandanten zur Nummer - leer heisst: keine Warengruppe."""
    nr = (gruppe_nr or "").strip()
    if not nr:
        return None
    gid = db.execute(text("SELECT id FROM domain_shared.warengruppen WHERE tenant_id = :t AND gruppe_nr = :nr "
                          "AND aktiv"), {"t": tenant_id, "nr": nr}).scalar()
    if gid is None:
        raise HTTPException(status_code=422, detail=f"Warengruppe {nr} ist beim Mandanten nicht angelegt oder "
                                                    "inaktiv - zuerst in der Warengruppenpflege anlegen.")
    return str(gid)


def mengeneinheitengruppe_id_zur_nummer(db: Session, tenant_id: str, gruppe_nr: Optional[str]) -> Optional[str]:
    """Die aktive Mengeneinheitengruppe des Mandanten zur Nummer - leer heisst: keine Gruppe."""
    nr = (gruppe_nr or "").strip()
    if not nr:
        return None
    gid = db.execute(text("SELECT id FROM domain_shared.artikel_mengeneinheitengruppen WHERE tenant_id = :t "
                          "AND gruppe_nr = :nr AND aktiv"), {"t": tenant_id, "nr": nr}).scalar()
    if gid is None:
        raise HTTPException(status_code=422, detail=f"Mengeneinheitengruppe {nr} ist beim Mandanten nicht angelegt "
                                                    "oder inaktiv - zuerst in der Mengeneinheitenpflege anlegen.")
    return str(gid)


def mengeneinheitengruppe_vorschlag(db: Session, tenant_id: str, warengruppe_id: Optional[str]) -> Optional[str]:
    """Vorschlag der Warengruppe fuer neue Artikel (Vorgabe 10.12.2026) - nur eine aktive Gruppe, sonst keiner."""
    if not warengruppe_id:
        return None
    gid = db.execute(text(
        "SELECT g.id FROM domain_shared.warengruppen w JOIN domain_shared.artikel_mengeneinheitengruppen g "
        "ON g.id = w.mengeneinheitengruppe_id AND g.tenant_id = w.tenant_id AND g.aktiv "
        "WHERE w.id = :w AND w.tenant_id = :t"), {"w": warengruppe_id, "t": tenant_id}).scalar()
    return str(gid) if gid is not None else None


def preiseinheit_pruefen(db: Session, tenant_id: str, kuerzel: Optional[str]) -> Optional[str]:
    """Abweichender Kalkulationspreisbezug: Kuerzel einer aktiven Mengeneinheit des Mandanten - leer heisst: keiner."""
    kz = (kuerzel or "").strip()
    if not kz:
        return None
    treffer = db.execute(text("SELECT einheit_kuerzel FROM domain_shared.artikel_mengeneinheiten WHERE tenant_id = :t "
                              "AND lower(einheit_kuerzel) = lower(:kz) AND aktiv"), {"t": tenant_id, "kz": kz}).scalar()
    if treffer is None:
        raise HTTPException(status_code=422, detail=f"Preiseinheit {kz} ist keine aktive Mengeneinheit des Mandanten.")
    return str(treffer)


def zuordnungen_der_anlage(db: Session, tenant_id: str, daten) -> dict:
    """Warengruppe, Mengeneinheitengruppe und abweichender Preisbezug fuer einen neuen Artikel. Ohne Angabe der Gruppe
    gilt der Vorschlag der Warengruppe; eine leere Angabe heisst bewusst keine Gruppe."""
    warengruppe_id = warengruppe_id_zur_nummer(db, tenant_id, daten.warengruppe_nr)
    if "mengeneinheitengruppe_nr" in daten.model_fields_set:
        gruppe = mengeneinheitengruppe_id_zur_nummer(db, tenant_id, daten.mengeneinheitengruppe_nr)
    else:
        gruppe = mengeneinheitengruppe_vorschlag(db, tenant_id, warengruppe_id)
    koerner, bezug = deklaration_pruefen(db, tenant_id, gruppe, daten.saatgut_koerner_je_eh, daten.saatgut_kornbezug)
    return {"warengruppe_id": warengruppe_id, "mengeneinheitengruppe_id": gruppe,
            "preiseinheit_abweichend": preiseinheit_pruefen(db, tenant_id, daten.preiseinheit_abweichend),
            "saatgut_koerner_je_eh": koerner, "saatgut_kornbezug": bezug}


def zuordnungen_der_aenderung(db: Session, tenant_id: str, artikel, payload: dict) -> None:
    """Uebersetzt die Nummern der Maske im Aenderungs-Payload (an Ort und Stelle) in Fremdschluessel. Beim
    Warengruppenwechsel ohne Mengeneinheitengruppe gilt deren Vorschlag - eine gepflegte Gruppe bleibt."""
    if "warengruppe_nr" in payload:  # Anzeigewert; gespeichert wird der Fremdschluessel
        payload["warengruppe_id"] = warengruppe_id_zur_nummer(db, tenant_id, payload.pop("warengruppe_nr"))
    if "mengeneinheitengruppe_nr" in payload:
        payload["mengeneinheitengruppe_id"] = mengeneinheitengruppe_id_zur_nummer(
            db, tenant_id, payload.pop("mengeneinheitengruppe_nr"))
    elif payload.get("warengruppe_id") and not getattr(artikel, "mengeneinheitengruppe_id", None):
        vorschlag = mengeneinheitengruppe_vorschlag(db, tenant_id, payload["warengruppe_id"])
        if vorschlag:
            payload["mengeneinheitengruppe_id"] = vorschlag
    if "preiseinheit_abweichend" in payload:
        payload["preiseinheit_abweichend"] = preiseinheit_pruefen(db, tenant_id, payload["preiseinheit_abweichend"])
    saatgut = ("saatgut_koerner_je_eh", "saatgut_kornbezug", "mengeneinheitengruppe_id")
    if any(feld in payload for feld in saatgut):
        # Der Endzustand zaehlt: Deklaration und Gruppe nach der Aenderung muessen zusammenpassen.
        werte = {feld: payload[feld] if feld in payload else getattr(artikel, feld, None) for feld in saatgut}
        koerner, bezug = deklaration_pruefen(db, tenant_id, werte["mengeneinheitengruppe_id"],
                                             werte["saatgut_koerner_je_eh"], werte["saatgut_kornbezug"])
        if "saatgut_koerner_je_eh" in payload or "saatgut_kornbezug" in payload:
            payload["saatgut_koerner_je_eh"], payload["saatgut_kornbezug"] = koerner, bezug


def steuerschluessel_pruefen(db: Session, tenant_id: str, werte: dict) -> None:
    """Die Steuerschlüssel des Artikels müssen dem Mandanten gehören und zur Richtung passen.

    Der Satz in ``mehrwertsteuer_prozent`` ist nur noch das Abbild des Verkaufsschlüssels: Mit einem
    Schlüssel wird er daraus gesetzt, ein abweichend mitgeschickter Satz wird abgelehnt.
    """
    for feld, richtung in (("steuerschluessel_verkauf", "verkauf"), ("steuerschluessel_einkauf", "einkauf")):
        if feld not in werte:
            continue
        werte[feld] = (werte[feld] or "").strip() or None
        if werte[feld] is None:
            continue
        try:
            satz = satz_des_schluessels(db, tenant_id, werte[feld], richtung)
        except Steuerklaerung as klaerung:
            raise HTTPException(status_code=422, detail=str(klaerung)) from klaerung
        if richtung == "verkauf":
            angegeben = werte.get("mehrwertsteuer_prozent")
            if angegeben is not None and angegeben != satz:
                raise HTTPException(
                    status_code=422,
                    detail=f"Steuersatz {angegeben} % widerspricht dem Steuerschlüssel {werte[feld]} ({satz.normalize():f} %).",
                )
            werte["mehrwertsteuer_prozent"] = satz


def artikel_fuer(row, user: Optional[dict]) -> Article:
    """Artikel lesen; den Einkaufspreis nur mit Sicht auf EK und Marge (Spec preisbezug-saatguteinheiten)."""
    artikel = to_article_schema(row)
    return artikel if hat_marge_sicht(user) else artikel.model_copy(update={"purchase_price": None})


def bevorzugte_lieferanten(db: Session, tenant_id: str, artikel_ids: list[str]) -> dict[str, str]:
    """Partner-ID des bevorzugten Lieferanten je Artikel (Plan 15.12.2026, Paket 2.1).

    Der Lieferant steht an einem Ort, ``domain_inventory.article_suppliers``; der Artikel selbst traegt keine
    Lieferantennummer mehr. Ohne bevorzugten Eintrag gilt der zuletzt bezogene, sonst der zuerst angelegte."""
    from sqlalchemy import bindparam, text

    if not artikel_ids:
        return {}
    zeilen = db.execute(text(
        "SELECT DISTINCT ON (article_id) article_id, partner_id FROM domain_inventory.article_suppliers "
        "WHERE tenant_id = :t AND article_id IN :ids "
        "ORDER BY article_id, is_preferred DESC NULLS LAST, letzter_bezug DESC NULLS LAST, created_at"
    ).bindparams(bindparam("ids", expanding=True)), {"t": tenant_id, "ids": list(artikel_ids)}).all()
    return {str(artikel_id): str(partner_id) for artikel_id, partner_id in zeilen}
