"""Artikel -> Warengruppe als mandantengebundener Fremdschluessel (ADR artikelmodell-20261210, Entscheidung 3).

Bisher war ``articles.warengruppe`` Freitext. Er bleibt in diesem Schritt unberuehrt, weil Kontierung
(``kontierungsregeln_agrar.artikelgruppe``), WE/RE und Bestandsbewertung (``lager_kontenzuordnung.artikelgruppe``)
ihn als Kontierungsschluessel lesen; er wird spaeter zur funktionalen Kontenfindungsgruppe (Gap-Analyse Punkt 6).

Neu: ``articles.warengruppe_id`` verweist auf ``domain_shared.warengruppen`` desselben Mandanten (zusammengesetzter
Fremdschluessel ueber ``tenant_id``, mandantenfremde Gruppen sind ausgeschlossen). Bestand wird nur eindeutig
zugeordnet: ueber die Gruppennummer, sonst ueber genau eine gleichnamige Gruppe. Alles andere bleibt leer und
erscheint in der Klaerliste (``/stammdaten/warengruppen/klaerfaelle/artikel``) - kein Raten, kein stilles Leeren.
"""
from alembic import op

revision = "warengruppe_fk_20261210"
down_revision = "standardrollen_umbenennen_20261210"
branch_labels = None
depends_on = None


# Eindeutige Zuordnung des Bestands (auch im Test genutzt): erst Gruppennummer, dann genau eine gleichnamige Gruppe.
ZUORDNEN = """
        UPDATE domain_inventory.articles a SET warengruppe_id = w.id
          FROM domain_shared.warengruppen w
         WHERE a.warengruppe_id IS NULL AND w.tenant_id = a.tenant_id
           AND w.gruppe_nr = btrim(a.warengruppe);

        UPDATE domain_inventory.articles a SET warengruppe_id = t.id
          FROM (SELECT a2.id AS artikel_id, min(w.id) AS id
                  FROM domain_inventory.articles a2
                  JOIN domain_shared.warengruppen w
                    ON w.tenant_id = a2.tenant_id AND lower(w.bezeichnung) = lower(btrim(a2.warengruppe))
                 WHERE a2.warengruppe_id IS NULL
                 GROUP BY a2.id HAVING count(*) = 1) t
         WHERE a.id = t.artikel_id;
"""


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_shared.warengruppen
            ADD CONSTRAINT uq_warengruppen_id_tenant UNIQUE (id, tenant_id);
        ALTER TABLE domain_inventory.articles ADD COLUMN warengruppe_id text;
        COMMENT ON COLUMN domain_inventory.articles.warengruppe_id IS
            'Warengruppe (dritte Ebene der Hierarchie) desselben Mandanten; genau eine je Artikel';
        ALTER TABLE domain_inventory.articles
            ADD CONSTRAINT fk_articles_warengruppe_tenant FOREIGN KEY (warengruppe_id, tenant_id)
            REFERENCES domain_shared.warengruppen (id, tenant_id) ON DELETE RESTRICT;
        CREATE INDEX ix_articles_warengruppe_id ON domain_inventory.articles (tenant_id, warengruppe_id)
            WHERE warengruppe_id IS NOT NULL;
    """)
    # Nur Daten (kein DDL): eindeutige Zuordnung des Bestands
    from sqlalchemy import text

    op.get_bind().execute(text(ZUORDNEN))


def downgrade() -> None:
    op.execute("""
        DROP INDEX IF EXISTS domain_inventory.ix_articles_warengruppe_id;
        ALTER TABLE domain_inventory.articles DROP CONSTRAINT IF EXISTS fk_articles_warengruppe_tenant;
        ALTER TABLE domain_inventory.articles DROP COLUMN IF EXISTS warengruppe_id;
        ALTER TABLE domain_shared.warengruppen DROP CONSTRAINT IF EXISTS uq_warengruppen_id_tenant;
    """)
