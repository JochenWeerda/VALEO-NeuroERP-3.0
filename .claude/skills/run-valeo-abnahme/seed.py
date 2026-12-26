"""Grundbestand eines Abnahme-Mandanten auf valeo_probe: Kunde, Lieferant, Grundeinheiten, EH-Saatgut mit Partie.

Idempotent je Mandant (vorhanden -> nichts). Aufruf aus der Wurzel des Arbeitsbaums. Gibt die Kennungen als JSON aus.
Angelegt: Kunde + Lieferant (tests/stammsaetze), Gruppe EH-EH, Artikel HY-<MANDANT> (VK 120, EK 95, 900.000 keimfaehige
Koerner je EH), Partie P-42 (TKG 42 g, Keimfaehigkeit 95 %, 100 EH), Saatgutstamm mit Aussaatstaerke 150 kg/ha.
"""
import json
import os
import sys
import uuid

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "tests"))

import sqlalchemy as sa  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

T = os.environ.get("ABNAHME_MANDANT", "abnahme")
# agrar_saatgut.artikelnummer ist systemweit eindeutig (nicht je Mandant) - daher Mandant in der Artikelnummer.
NR = f"HY-{T.upper()}"[:30]
url = sa.engine.make_url(os.environ["DATABASE_URL"])
if url.database != "valeo_probe":
    sys.exit(f"Nur valeo_probe, nicht {url.database}.")
engine = sa.create_engine(url, poolclass=sa.pool.NullPool, connect_args={"application_name": "agent:abnahme"})

from app.services.mengeneinheiten_grund import richte_grundeinheiten_ein  # noqa: E402
from stammsaetze import lege_kunden_an, lege_lieferanten_an  # noqa: E402


def steuer_einrichten(db) -> None:
    """SKR03-Steuerschluessel und Saetze; Saatgut zum ermaessigten Satz (7 %, Anlage 2 UStG).

    Ohne Schluessel am Artikel meldete die Steuerfindung 'Steuerklasse unbekannt' und die Abnahmerechnungen
    zeigten 0 % (VK-05-Abnahme 26.12.2026). Laeuft auch fuer einen schon angelegten Mandanten.
    """
    from app.finance.steuerschluessel import richte_skr03_ein

    richte_skr03_ein(db, T)
    db.execute(sa.text(
        "UPDATE domain_inventory.articles SET steuerschluessel_verkauf = '2', steuerschluessel_einkauf = '8' "
        "WHERE tenant_id = :t AND article_number = :nr AND (steuerschluessel_verkauf IS NULL "
        "OR steuerschluessel_einkauf IS NULL)"), {"t": T, "nr": NR})
    db.commit()


with Session(engine) as db:
    if db.execute(sa.text("SELECT 1 FROM domain_shared.tenants WHERE id = :t"), {"t": T}).first():
        kunde = db.execute(sa.text("SELECT id FROM domain_crm.customers WHERE tenant_id = :t LIMIT 1"),
                           {"t": T}).scalar()
        steuer_einrichten(db)
        print(json.dumps({"mandant": T, "kunde": str(kunde) if kunde else None, "artikel": NR,
                          "partie": "P-42", "neu": False}))
        sys.exit(0)
    db.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :n, true)"),
               {"t": T, "n": f"Abnahme {T}"})
    kunde, lieferant = str(uuid.uuid4()), str(uuid.uuid4())
    lege_kunden_an(db, T, kunde)
    lege_lieferanten_an(db, T, lieferant)
    richte_grundeinheiten_ein(db, T)
    gruppe = str(uuid.uuid4())
    db.execute(sa.text(
        "INSERT INTO domain_shared.artikel_mengeneinheitengruppen (id, tenant_id, gruppe_nr, bezeichnung, "
        "bestand_einheit, ek_einheit, vk_einheit, preis_einheit, aktiv) VALUES (:id, :t, 'EH-EH', 'EH-EH', 'eh', 'eh', "
        "'eh', 'eh', true)"), {"id": gruppe, "t": T})
    db.execute(sa.text(
        "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, sales_price, purchase_price, "
        "category, mengeneinheitengruppe_id, saatgut_koerner_je_eh, saatgut_kornbezug, lagerorte, is_active) "
        "VALUES (:id, :t, :nr, 'Hybridgerste Abnahme', 'EH', 120, 95, 'Saatgut', :g, 900000, 'keimfaehig', "
        "'[]', true)"), {"id": f"{T}-{NR}", "t": T, "g": gruppe, "nr": NR})
    db.execute(sa.text(
        "INSERT INTO domain_inventory.inventory_lots (id, tenant_id, article_id, warehouse_id, lot_number, initial_qty, "
        "current_qty, unit, tkg_gramm, keimfaehigkeit_prozent) VALUES (:id, :t, :a, 'LAGER-1', 'P-42', 100, 100, 'EH', "
        "42, 95)"), {"id": str(uuid.uuid4()), "t": T, "a": f"{T}-{NR}"})
    db.execute(sa.text(
        "INSERT INTO domain_agrar.agrar_saatgut (id, tenant_id, artikelnummer, name, sorte, art, ist_aktiv, "
        "aussaatstaerke) VALUES (:id, :t, :nr, 'Hybridgerste', 'Abnahmesorte', 'Gerste', true, 150)"),
        {"id": str(uuid.uuid4()), "t": T, "nr": NR})
    db.commit()
    steuer_einrichten(db)
    print(json.dumps({"mandant": T, "kunde": kunde, "artikel": NR, "partie": "P-42", "neu": True}))
