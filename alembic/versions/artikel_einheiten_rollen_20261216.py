"""Einheiten je Zweck, Umrechnung mit Gueltigkeit, Artikelrollen (ADR artikelvarianten-katalogquellen-20261215, A3).

* Punkt 9: Die Mengeneinheitengruppe bekommt Abrechnungs-, Verpackungs- und Transporteinheit zu Bestand, Einkauf,
  Verkauf und Preisbezug. Artikelspezifische Umrechnungen (``artikel_gebindefaktoren``) erhalten ``gueltig_ab`` /
  ``gueltig_bis``; ueberlappende Zeitraeume derselben Einheit am selben Artikel verhindert eine Ausschlussbedingung.
  Bestehende Faktoren gelten unbegrenzt rueckwirkend (``gueltig_ab`` 2000-01-01) - kein Beleg rechnet anders als bisher.
* Punkt 12: ``domain_inventory.artikel_rollen`` - mehrere Rollen je Artikel aus festem Wertebereich. Vorbelegt wird
  ``handelsware`` fuer Lagerartikel; ``standardrolle`` bleibt fuer Systemfunktionen.

Revision ID: artikel_einheiten_rollen_20261216
Revises: beleg_artikel_id_20261215
"""
from __future__ import annotations

from alembic import op

revision = "artikel_einheiten_rollen_20261216"
down_revision = "beleg_artikel_id_20261215"
branch_labels = None
depends_on = None

ROLLEN = ("handelsware", "rohstoff", "produktionsartikel", "dienstleistung", "leergut_pfand")


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_shared.artikel_mengeneinheitengruppen
            ADD COLUMN abrechnung_einheit varchar(10),
            ADD COLUMN verpackung_einheit varchar(10),
            ADD COLUMN transport_einheit varchar(10);
        COMMENT ON COLUMN domain_shared.artikel_mengeneinheitengruppen.abrechnung_einheit IS
            'Einheit der Abrechnung (z. B. Lizenz je EH, Fracht je t); leer = Verkaufseinheit. A3, 16.12.2026.';
        COMMENT ON COLUMN domain_shared.artikel_mengeneinheitengruppen.verpackung_einheit IS
            'Verpackungseinheit (Sack, Big Bag, Kanister); Faktoren in artikel_gebindefaktoren. A3, 16.12.2026.';
        COMMENT ON COLUMN domain_shared.artikel_mengeneinheitengruppen.transport_einheit IS
            'Transporteinheit (Palette, Silozug). A3, 16.12.2026.';

        ALTER TABLE domain_shared.artikel_gebindefaktoren
            ADD COLUMN gueltig_ab date NOT NULL DEFAULT DATE '2000-01-01',
            ADD COLUMN gueltig_bis date,
            ADD CONSTRAINT ck_gebindefaktor_gueltigkeit CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_ab),
            DROP CONSTRAINT uq_gebindefaktor,
            ADD CONSTRAINT uq_gebindefaktor UNIQUE (tenant_id, einheit_kuerzel, stufe, artikel_id, gueltig_ab),
            ADD CONSTRAINT ex_gebindefaktor_ueberlappung EXCLUDE USING gist (
                tenant_id WITH =, einheit_kuerzel WITH =, stufe WITH =, artikel_id WITH =,
                daterange(gueltig_ab, gueltig_bis, '[]') WITH &&);
        COMMENT ON COLUMN domain_shared.artikel_gebindefaktoren.gueltig_ab IS
            'Beginn der Gueltigkeit; ein Beleg rechnet mit dem am Belegdatum gueltigen Faktor. A3, 16.12.2026.';

        CREATE TABLE domain_inventory.artikel_rollen (
            tenant_id varchar(64) NOT NULL,
            artikel_id varchar(36) NOT NULL,
            rolle varchar(20) NOT NULL CONSTRAINT ck_artikel_rollen_rolle
                CHECK (rolle IN ('handelsware', 'rohstoff', 'produktionsartikel', 'dienstleistung', 'leergut_pfand')),
            angelegt_von varchar(120) NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_artikel_rollen PRIMARY KEY (tenant_id, artikel_id, rolle),
            CONSTRAINT fk_artikel_rollen_artikel FOREIGN KEY (artikel_id, tenant_id)
                REFERENCES domain_inventory.articles (id, tenant_id) ON DELETE CASCADE
        );
        COMMENT ON TABLE domain_inventory.artikel_rollen IS
            'Rollen eines Artikels, mehrfach (ADR artikelvarianten-katalogquellen-20261215, Punkt 12). 16.12.2026.';
        ALTER TABLE domain_inventory.artikel_rollen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_inventory.artikel_rollen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_inventory.artikel_rollen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_inventory.artikel_rollen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_inventory.artikel_rollen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());

        INSERT INTO domain_inventory.artikel_rollen (tenant_id, artikel_id, rolle, angelegt_von)
        SELECT tenant_id, id, 'handelsware', 'migration:artikel_einheiten_rollen_20261216'
        FROM domain_inventory.articles WHERE tenant_id IS NOT NULL AND coalesce(lagerartikel, true);
    """)


def downgrade() -> None:
    # destruktiv: Rueckbau A3 - Gueltigkeitsspalten und neue Einheitenzwecke entfallen, aeltere Faktorgenerationen auch
    op.execute("""
        DROP TABLE domain_inventory.artikel_rollen;
        ALTER TABLE domain_shared.artikel_gebindefaktoren
            DROP CONSTRAINT ex_gebindefaktor_ueberlappung,
            DROP CONSTRAINT uq_gebindefaktor,
            DROP CONSTRAINT ck_gebindefaktor_gueltigkeit;
        DELETE FROM domain_shared.artikel_gebindefaktoren f USING domain_shared.artikel_gebindefaktoren n
            WHERE f.tenant_id = n.tenant_id AND f.einheit_kuerzel = n.einheit_kuerzel AND f.stufe = n.stufe
              AND f.artikel_id = n.artikel_id AND f.gueltig_ab < n.gueltig_ab;
        -- destruktiv: Gueltigkeit gibt es vor A3 nicht; je Artikel und Einheit bleibt der juengste Faktor
        ALTER TABLE domain_shared.artikel_gebindefaktoren
            ADD CONSTRAINT uq_gebindefaktor UNIQUE (tenant_id, einheit_kuerzel, stufe, artikel_id),
            DROP COLUMN gueltig_bis,
            DROP COLUMN gueltig_ab;
        -- destruktiv: Rueckbau A3
        ALTER TABLE domain_shared.artikel_mengeneinheitengruppen
            DROP COLUMN transport_einheit, DROP COLUMN verpackung_einheit, DROP COLUMN abrechnung_einheit;
    """)
