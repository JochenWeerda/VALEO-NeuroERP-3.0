"""Kasse fuer die Abnahme auf valeo_probe: Lager, Steuerschluessel, simulierte TSE, Tresenartikel, Anschrift.

Setzt ``seed.py`` und ``seed_psm.py`` voraus, wiederholbar. Alle Angaben sind erfunden; die TSE ist die ausdruecklich
erlaubte Simulation. Ein Artikel hat absichtlich keinen Steuerschluessel (Kachel nennt den Grund).
Aufruf aus der Wurzel des Arbeitsbaums.
"""
import json
import os
import sys
import uuid

sys.path.insert(0, os.getcwd())

import sqlalchemy as sa  # noqa: E402

T = os.environ.get("ABNAHME_MANDANT", "abnahme")
url = sa.engine.make_url(os.environ["DATABASE_URL"])
if url.database != "valeo_probe":
    sys.exit(f"Nur valeo_probe, nicht {url.database}.")
engine = sa.create_engine(url, poolclass=sa.pool.NullPool, connect_args={"application_name": "agent:abnahme"})

ARTIKEL = [  # Nummer, Name, Netto, Steuerschluessel, Warengruppe, Strichcode
    ("SYN-K-FUTTER", "Hühnerfutter 5 kg", "9.99", "2", "Futter", "4006381333931"),
    ("SYN-K-HAFER", "Pferdehafer 25 kg", "14.02", "2", "Futter", None),
    ("SYN-K-ZANGE", "Drahtzange 180 mm", "8.39", "3", "Werkzeug", "5901234123457"),
    ("SYN-K-HANDSCHUH", "Arbeitshandschuhe Gr. 10", "4.19", "3", "Werkzeug", None),
    ("SYN-K-OHNE", "Artikel ohne Steuerschlüssel", "5.00", None, "Werkzeug", None),
]
with engine.begin() as db:
    def sql(anweisung, **werte):
        return db.execute(sa.text(anweisung), {"t": T, **werte})

    sql("UPDATE domain_shared.tenants SET settings = COALESCE(settings, '{}'::jsonb) || CAST(:s AS jsonb) WHERE id = :t",
        s=json.dumps({"anschrift": {"strasse": "Probeweg 1", "plz": "26000", "ort": "Probedorf"},
                      "steuernummer": "SYN-12/345"}))
    if not sql("SELECT 1 FROM domain_inventory.warehouses WHERE tenant_id = :t").first():
        sql("INSERT INTO domain_inventory.warehouses (id, warehouse_code, name, tenant_id) "
            "VALUES (:l, 'LADEN', 'Laden', :t)", l=f"laden-{T}")
    for code, satz in (("2", 7), ("3", 19)):
        if not sql("SELECT 1 FROM domain_erp.tax_keys WHERE tenant_id = :t AND code = :c", c=code).first():
            sql("INSERT INTO domain_erp.tax_keys (id, tenant_id, code, bezeichnung, steuersatz, gueltig_von) "
                "VALUES (:id, :t, :c, 'Kasse', :s, DATE '2020-01-01')", id=str(uuid.uuid4()), c=code, s=satz)
    if not sql("SELECT 1 FROM domain_docflow.pos_fiscal_provider_configs WHERE tenant_id = :t").first():
        sql("INSERT INTO domain_docflow.pos_fiscal_provider_configs (tenant_id, provider, dsfinvk_provider, "
            "cash_register_id, client_id, simulation_allowed, settings) VALUES (:t, 'simulation', 'simulation', "
            "'KASSE-1', 'CLIENT-1', true, CAST(:s AS jsonb))",
            s=json.dumps({"lager": "LADEN", "rabatt_max_prozent": 5}))
    for nr, name, netto, steuer, gruppe, gtin in ARTIKEL:
        neu = sql("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, sales_price, "
                  "steuerschluessel_verkauf, category, warengruppe, current_stock, is_active) VALUES (:id, :t, :nr, :n, "
                  "'Stk', :p, :c, :g, :g, 100, true) ON CONFLICT DO NOTHING RETURNING id",
                  id=f"{T}-{nr}", nr=nr, n=name, p=netto, c=steuer, g=gruppe).first()
        if neu and gtin:
            sql("INSERT INTO domain_inventory.artikel_kennungen (tenant_id, artikel_id, typ, code, hauptkennung, "
                "angelegt_von) VALUES (:t, :a, 'gtin', :w, true, 'abnahme')", a=neu[0], w=gtin)
    sql("UPDATE domain_inventory.articles SET steuerschluessel_verkauf = '3', current_stock = 50 "
        "WHERE tenant_id = :t AND article_number LIKE 'SYN-PSM-%'")
print(json.dumps({"mandant": T, "artikel": [a[0] for a in ARTIKEL], "strichcode": "4006381333931"}))
