"""Funktionale Gruppen des Artikels, zuerst die Kontenfindungsgruppe (Plan 15.12.2026, Paket 2.2).

ADR artikelmodell-20261210, Punkt 3: Funktionale Gruppen (Rabatt, Statistik, Kalkulation, Qualitaet, Kontenfindung,
Disposition) sind eine eigene, generische Zuordnung je Gruppenart - getrennt von der Warengruppe der Hierarchie.

* ``domain_shared.funktionale_gruppen``: die Gruppen je Mandant und Gruppenart (Schluessel, Bezeichnung, aktiv).
* ``domain_inventory.artikel_funktionale_gruppen``: hoechstens eine Gruppe je Artikel und Gruppenart; der
  zusammengesetzte Fremdschluessel haelt Mandant und Gruppenart von Zuordnung und Gruppe gleich.

Die Kontierung (``kontierungsregeln_agrar.artikelgruppe``, ``lager_kontenzuordnung.artikelgruppe``) liest ab jetzt
den Schluessel der Kontenfindungsgruppe des Artikels, nicht mehr den Freitext ``articles.warengruppe``. Vorhandene
Freitexte werden je Mandant zu Kontenfindungsgruppen, die Artikel ihnen zugeordnet - der Freitext bleibt fuer seine
uebrigen Leser stehen (Folgeschnitt).

Revision ID: funktionale_gruppen_20261215
Revises: artikel_merkmale_einort_20261215
"""
from __future__ import annotations

from alembic import op

revision = "funktionale_gruppen_20261215"
down_revision = "artikel_merkmale_einort_20261215"
branch_labels = None
depends_on = None

_GRUPPENARTEN = "('kontenfindung', 'rabatt', 'statistik', 'kalkulation', 'qualitaet', 'disposition')"


def _rls(tabelle: str) -> str:
    return f"""
        ALTER TABLE {tabelle} ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON {tabelle} FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON {tabelle} FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON {tabelle} FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON {tabelle} FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE domain_shared.funktionale_gruppen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            gruppenart varchar(20) NOT NULL CONSTRAINT ck_funktionale_gruppen_art CHECK (gruppenart IN {_GRUPPENARTEN}),
            schluessel varchar(80) NOT NULL CONSTRAINT ck_funktionale_gruppen_schluessel
                CHECK (length(btrim(schluessel)) > 0 AND schluessel = btrim(schluessel)),
            bezeichnung varchar(120) NOT NULL,
            aktiv boolean NOT NULL DEFAULT true,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_funktionale_gruppen_schluessel UNIQUE (tenant_id, gruppenart, schluessel),
            CONSTRAINT uq_funktionale_gruppen_bezug UNIQUE (id, tenant_id, gruppenart)
        );
        COMMENT ON TABLE domain_shared.funktionale_gruppen IS
            'Funktionale Gruppen je Gruppenart (ADR artikelmodell-20261210 Punkt 3), getrennt von der Warengruppe. '
            'Kontenfindung: Schluessel = artikelgruppe der Kontierungsregeln. 15.12.2026.';
        {_rls("domain_shared.funktionale_gruppen")}

        CREATE TABLE domain_inventory.artikel_funktionale_gruppen (
            tenant_id varchar(64) NOT NULL,
            artikel_id varchar NOT NULL,
            gruppenart varchar(20) NOT NULL,
            gruppe_id varchar(36) NOT NULL,
            CONSTRAINT pk_artikel_funktionale_gruppen PRIMARY KEY (tenant_id, artikel_id, gruppenart),
            CONSTRAINT fk_artikel_funktionale_gruppen_artikel FOREIGN KEY (artikel_id, tenant_id)
                REFERENCES domain_inventory.articles (id, tenant_id) ON DELETE CASCADE,
            CONSTRAINT fk_artikel_funktionale_gruppen_gruppe FOREIGN KEY (gruppe_id, tenant_id, gruppenart)
                REFERENCES domain_shared.funktionale_gruppen (id, tenant_id, gruppenart) ON DELETE RESTRICT
        );
        CREATE INDEX ix_artikel_funktionale_gruppen_gruppe ON domain_inventory.artikel_funktionale_gruppen
            (tenant_id, gruppe_id);
        COMMENT ON TABLE domain_inventory.artikel_funktionale_gruppen IS
            'Hoechstens eine funktionale Gruppe je Artikel und Gruppenart. 15.12.2026.';
        {_rls("domain_inventory.artikel_funktionale_gruppen")}

        -- Vorhandene Freitexte werden Kontenfindungsgruppen; die Artikel behalten so ihre Kontierung.
        INSERT INTO domain_shared.funktionale_gruppen (tenant_id, gruppenart, schluessel, bezeichnung)
        SELECT DISTINCT tenant_id, 'kontenfindung', btrim(warengruppe), btrim(warengruppe)
        FROM domain_inventory.articles
        WHERE tenant_id IS NOT NULL AND nullif(btrim(warengruppe), '') IS NOT NULL;
        INSERT INTO domain_inventory.artikel_funktionale_gruppen (tenant_id, artikel_id, gruppenart, gruppe_id)
        SELECT a.tenant_id, a.id, 'kontenfindung', g.id
        FROM domain_inventory.articles a
        JOIN domain_shared.funktionale_gruppen g
          ON g.tenant_id = a.tenant_id AND g.gruppenart = 'kontenfindung' AND g.schluessel = btrim(a.warengruppe);
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_inventory.artikel_funktionale_gruppen")
    op.execute("DROP TABLE domain_shared.funktionale_gruppen")
