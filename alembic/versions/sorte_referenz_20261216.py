"""Sorte als Referenz und Gebuehren je Wirtschaftsjahr (ADR artikelvarianten-katalogquellen-20261215, Punkte 24, 32;
Schritt K4b).

* ``agrar_sorten``: amtliche Kennungen und Herkunft - BSA-Registerkennung (``NLI AHO 00062``) und -Nummer, UPOV-Code,
  Art botanisch, EU-Katalogkennung, STV-Zahlencode, Sortenschutzart (EU/D), Schutzinhaber (Unternehmen aus
  ``<733>``/``<730>``, ohne Anschrift), BSA-Status mit Datenstand und Katalogeintrag. Die BSA-Kennung ist je Mandant
  eindeutig. Gepflegte Felder (Reifezahl, Qualitaetsgruppe, Beschreibung) bleiben Sache des Mandanten.
* ``agrar_sorten_gebuehren``: je Sorte und Wirtschaftsjahr (``JJJJ/JJ``, beginnt am 1. Juli) Lizenzgebuehr und
  Nachbaugebuehr in EUR/dt, Umsatzsteuersatz und Quelle - historisiert statt ueberschrieben.

Revision ID: sorte_referenz_20261216
Revises: katalog_lieferantenpreise_20261216
"""
from __future__ import annotations

from alembic import op

revision = "sorte_referenz_20261216"
down_revision = "katalog_lieferantenpreise_20261216"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_shared.agrar_sorten
            ADD COLUMN bsa_kennung varchar(40),
            ADD COLUMN bsa_nr varchar(30),
            ADD COLUMN upov_code varchar(20),
            ADD COLUMN art_botanisch varchar(200),
            ADD COLUMN eu_katalog_kennung varchar(60),
            ADD COLUMN stv_zahlencode varchar(30),
            ADD COLUMN sortenschutz_art varchar(2) CONSTRAINT ck_sorten_schutzart CHECK (sortenschutz_art IN ('EU', 'D')),
            ADD COLUMN schutzinhaber varchar(255),
            ADD COLUMN bsa_status varchar(60),
            ADD COLUMN bsa_gueltig_bis date,
            ADD COLUMN bsa_quelle_stand varchar(80),
            ADD COLUMN katalog_eintrag_id varchar(36),
            ADD CONSTRAINT uq_agrar_sorten_id_tenant UNIQUE (id, tenant_id);
        CREATE UNIQUE INDEX uq_agrar_sorten_bsa ON domain_shared.agrar_sorten (tenant_id, bsa_kennung)
            WHERE bsa_kennung IS NOT NULL;

        CREATE TABLE domain_agrar.agrar_sorten_gebuehren (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar NOT NULL,
            sorte_id varchar NOT NULL,
            wirtschaftsjahr varchar(7) NOT NULL CONSTRAINT ck_sortengebuehr_wj CHECK (wirtschaftsjahr ~ '^[0-9]{4}/[0-9]{2}$'),
            lizenzgebuehr_eur_dt numeric(12, 4) CONSTRAINT ck_sortengebuehr_lizenz CHECK (lizenzgebuehr_eur_dt >= 0),
            nachbaugebuehr_eur_dt numeric(12, 4) CONSTRAINT ck_sortengebuehr_nachbau CHECK (nachbaugebuehr_eur_dt >= 0),
            ust_satz numeric(5, 2) CONSTRAINT ck_sortengebuehr_ust CHECK (ust_satz >= 0 AND ust_satz < 100),
            quelle varchar(200) NOT NULL CONSTRAINT ck_sortengebuehr_quelle CHECK (length(btrim(quelle)) > 0),
            angelegt_von varchar(120) NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_sortengebuehr_wert CHECK (lizenzgebuehr_eur_dt IS NOT NULL OR nachbaugebuehr_eur_dt IS NOT NULL),
            CONSTRAINT uq_sortengebuehr UNIQUE (tenant_id, sorte_id, wirtschaftsjahr),
            CONSTRAINT fk_sortengebuehr_sorte FOREIGN KEY (sorte_id, tenant_id)
                REFERENCES domain_shared.agrar_sorten (id, tenant_id) ON DELETE CASCADE
        );
        COMMENT ON TABLE domain_agrar.agrar_sorten_gebuehren IS
            'Lizenz- und Nachbaugebuehr je Sorte und Wirtschaftsjahr (ADR Punkt 24; K4b)';
        ALTER TABLE domain_agrar.agrar_sorten_gebuehren ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_agrar.agrar_sorten_gebuehren FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_agrar.agrar_sorten_gebuehren FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_agrar.agrar_sorten_gebuehren FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_agrar.agrar_sorten_gebuehren FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    # destruktiv: Gebuehren und amtliche Kennungen der Sorten entfallen.
    op.execute("""
        DROP TABLE domain_agrar.agrar_sorten_gebuehren;
        DROP INDEX domain_shared.uq_agrar_sorten_bsa;
        ALTER TABLE domain_shared.agrar_sorten
            DROP CONSTRAINT uq_agrar_sorten_id_tenant,
            DROP COLUMN katalog_eintrag_id, DROP COLUMN bsa_quelle_stand, DROP COLUMN bsa_gueltig_bis,
            DROP COLUMN bsa_status, DROP COLUMN schutzinhaber, DROP COLUMN sortenschutz_art,
            DROP COLUMN stv_zahlencode, DROP COLUMN eu_katalog_kennung, DROP COLUMN art_botanisch,
            DROP COLUMN upov_code, DROP COLUMN bsa_nr, DROP COLUMN bsa_kennung;
    """)
