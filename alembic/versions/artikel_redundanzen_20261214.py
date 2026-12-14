"""Redundanzen am Artikel abloesen (Spec preisbezug-saatguteinheiten-20261210, PR 6; Abschnitt 2, letzte Zeile).

* ``articles.einheit_typ``, ``einheit_faktor``: ersetzt durch die Mengeneinheitengruppe (PR 1) und den
  Mengeneinheitenstamm (``app/core/agrar_units.py``).
* ``articles.gebinde_groesse``, ``gebinde_einheit``: ersetzt durch Gebinde-Mengeneinheiten mit
  ``artikel_gebindefaktoren`` (Sack, Big Bag, Palette; ``gebinde_aufloesung``).
* ``domain_shared.artikel_verpackungen``: dieselbe Gebindeleiter (1-3 Stufen) ein zweites Mal; die Leiter steht in
  den Gebinde-Mengeneinheiten (Gebindetyp bis F1 x F2 x F3 x F4). Die Gewichtsfelder hatten keinen Leser.
* ``domain_inventory.article_units``: entstand nur ueber ``create_all``, keine Migration legt sie an.

Uebernommen wird nur, was eindeutig passt; alles andere haelt an (wie bei PR 1). Weil in keiner Datenbank Werte in
diesen Spalten und Tabellen stehen, bricht die Migration ab, sobald doch einer steht - ohne stille Verluste.

Revision ID: artikel_redundanzen_20261214
Revises: saatgut_eh_20261214
"""
from __future__ import annotations

from alembic import op

revision = "artikel_redundanzen_20261214"
down_revision = "saatgut_eh_20261214"
branch_labels = None
depends_on = None

ARTIKEL = "domain_inventory.articles"
VERPACKUNG = "domain_shared.artikel_verpackungen"

# destruktiv: einheit_typ/einheit_faktor/gebinde_groesse/gebinde_einheit, artikel_verpackungen und article_units
# werden durch Mengeneinheitengruppe und Gebinde-Mengeneinheiten abgeloest (Spec PR 6); die Migration haelt vorher
# an, sobald irgendwo ein Wert steht, und das downgrade legt Spalten und Tabellen wieder an.


def upgrade() -> None:
    op.execute(f"""
        DO $$
        DECLARE
            belegt bigint;
        BEGIN
            SELECT count(*) INTO belegt FROM {ARTIKEL}
             WHERE einheit_typ IS NOT NULL OR einheit_faktor IS NOT NULL
                OR gebinde_groesse IS NOT NULL OR gebinde_einheit IS NOT NULL;
            IF belegt > 0 THEN
                RAISE EXCEPTION '% Artikel tragen noch Einheitentyp/-faktor oder Gebinde: erst in Mengeneinheitengruppe '
                                'und Gebindefaktoren ueberfuehren', belegt;
            END IF;
            IF to_regclass('{VERPACKUNG}') IS NOT NULL THEN
                EXECUTE 'SELECT count(*) FROM {VERPACKUNG}' INTO belegt;
                IF belegt > 0 THEN
                    RAISE EXCEPTION '% Artikelverpackungen vorhanden: erst als Gebinde-Mengeneinheiten anlegen', belegt;
                END IF;
            END IF;
            IF to_regclass('domain_inventory.article_units') IS NOT NULL THEN
                EXECUTE 'SELECT count(*) FROM domain_inventory.article_units' INTO belegt;
                IF belegt > 0 THEN
                    RAISE EXCEPTION '% Zeilen in article_units: erst in den Mengeneinheitenstamm ueberfuehren', belegt;
                END IF;
            END IF;
        END $$;

        ALTER TABLE {ARTIKEL}
            DROP COLUMN einheit_typ,
            DROP COLUMN einheit_faktor,
            DROP COLUMN gebinde_groesse,
            DROP COLUMN gebinde_einheit;
        DROP TABLE IF EXISTS {VERPACKUNG};
        DROP TABLE IF EXISTS domain_inventory.article_units;
    """)


def downgrade() -> None:
    # Struktur wie vorher (fachliche_vertiefung_wave6_20260521, rls_rollout_20261026); article_units legte keine
    # Migration an und entsteht deshalb auch hier nicht.
    op.execute(f"""
        ALTER TABLE {ARTIKEL}
            ADD COLUMN einheit_typ varchar(20),
            ADD COLUMN einheit_faktor numeric(10, 4),
            ADD COLUMN gebinde_groesse numeric(10, 2),
            ADD COLUMN gebinde_einheit varchar(20);
        CREATE TABLE {VERPACKUNG} (
            id varchar PRIMARY KEY,
            tenant_id varchar NOT NULL,
            verpackungs_nr varchar(20) NOT NULL,
            bezeichnung varchar(255) NOT NULL,
            stufen integer,
            stufe1_bezeichnung varchar(100),
            stufe1_menge numeric(12, 4),
            stufe1_einheit varchar(10),
            stufe1_gewicht_kg numeric(10, 4),
            stufe2_bezeichnung varchar(100),
            stufe2_einheiten_pro_stufe2 integer,
            stufe2_gewicht_kg numeric(10, 4),
            stufe3_bezeichnung varchar(100),
            stufe3_einheiten_pro_stufe3 integer,
            stufe3_gewicht_kg numeric(10, 4),
            aktiv boolean,
            created_at timestamptz DEFAULT now()
        );
        CREATE UNIQUE INDEX ix_artikelverp_tenant_nr ON {VERPACKUNG} (tenant_id, verpackungs_nr);
        ALTER TABLE {VERPACKUNG} ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON {VERPACKUNG} FOR SELECT
            USING ((tenant_id)::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON {VERPACKUNG} FOR INSERT
            WITH CHECK ((tenant_id)::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON {VERPACKUNG} FOR UPDATE
            USING ((tenant_id)::text = public.rls_current_tenant())
            WITH CHECK ((tenant_id)::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON {VERPACKUNG} FOR DELETE
            USING ((tenant_id)::text = public.rls_current_tenant());
    """)
