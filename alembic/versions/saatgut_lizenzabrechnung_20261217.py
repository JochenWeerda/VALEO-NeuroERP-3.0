"""Lizenzabrechnung je Sorte und Wirtschaftsjahr (ADR artikelvarianten-katalogquellen-20261215, Punkt 26; S1c).

``domain_agrar.agrar_saatgut_lizenzen`` hing am alten Saatgutstamm (``agrar_saatgut``), rechnete in EUR/t und hatte
keinen Leser. Die Gebuehren stehen seit K4b je Sorte und Wirtschaftsjahr in EUR/dt (``agrar_sorten_gebuehren``); die
abgegebene Menge liefert die Aufzeichnung nach SaatAufzV (S1a). Die Tabelle wird zur festgeschriebenen Abrechnung:
eine Zeile je Sorte, Wirtschaftsjahr und Gebuehrenart mit Menge, Satz, Betrag und Herkunft des Satzes.

* Die festgeschriebene Abrechnung bleibt (Trigger): nur ``bezahlt``/``bezahlt_am`` werden einmal gesetzt; geloescht
  wird nur eine unbezahlte Abrechnung (zur Neuberechnung).

Tabelle in Entwicklungs- und Pruefstandsdatenbank leer; Entwicklungsphase ohne Produktivdaten.

Revision ID: saatgut_lizenzabrechnung_20261217
Revises: saatgut_partie_anerkennung_20261217
"""
from __future__ import annotations

from alembic import op

revision = "saatgut_lizenzabrechnung_20261217"
down_revision = "saatgut_partie_anerkennung_20261217"
branch_labels = None
depends_on = None

_TABELLE = "domain_agrar.agrar_saatgut_lizenzen"


def upgrade() -> None:
    # destruktiv: leere Tabelle ohne Leser; saatgut_id (alter Saatgutstamm) und EUR/t weichen Sorte und EUR/dt.
    op.execute(f"""
        DELETE FROM {_TABELLE};
        ALTER TABLE {_TABELLE}
            DROP CONSTRAINT IF EXISTS agrar_saatgut_lizenzen_saatgut_id_fkey,
            DROP COLUMN saatgut_id,
            DROP COLUMN gebuehr_pro_tonne;
        ALTER TABLE {_TABELLE} RENAME COLUMN saison TO wirtschaftsjahr;
        ALTER TABLE {_TABELLE}
            ALTER COLUMN wirtschaftsjahr TYPE varchar(7),
            ALTER COLUMN typ TYPE varchar(10),
            ALTER COLUMN gesamt_gebuehr TYPE numeric(14, 2),
            ALTER COLUMN gesamt_gebuehr SET NOT NULL,
            ALTER COLUMN bezahlt SET DEFAULT false,
            ALTER COLUMN bezahlt SET NOT NULL,
            ALTER COLUMN created_at SET DEFAULT now(),
            ALTER COLUMN created_at SET NOT NULL,
            ADD COLUMN sorte_id varchar NOT NULL,
            ADD COLUMN menge_kg numeric(14, 3) NOT NULL,
            ADD COLUMN positionen integer NOT NULL,
            ADD COLUMN gebuehr_eur_dt numeric(10, 4) NOT NULL,
            ADD COLUMN gebuehr_quelle text NOT NULL,
            ADD COLUMN festgeschrieben_von text NOT NULL,
            ADD CONSTRAINT fk_saatgut_lizenz_sorte FOREIGN KEY (sorte_id, tenant_id)
                REFERENCES domain_shared.agrar_sorten (id, tenant_id),
            ADD CONSTRAINT uq_saatgut_lizenz UNIQUE (tenant_id, sorte_id, wirtschaftsjahr, typ),
            ADD CONSTRAINT ck_saatgut_lizenz_typ CHECK (typ IN ('lizenz', 'nachbau')),
            ADD CONSTRAINT ck_saatgut_lizenz_wj CHECK (wirtschaftsjahr ~ '^[0-9]{{4}}/[0-9]{{2}}$'),
            ADD CONSTRAINT ck_saatgut_lizenz_werte CHECK (menge_kg >= 0 AND positionen > 0 AND gebuehr_eur_dt >= 0
                AND gesamt_gebuehr >= 0 AND length(btrim(gebuehr_quelle)) > 0
                AND length(btrim(festgeschrieben_von)) > 0),
            ADD CONSTRAINT ck_saatgut_lizenz_bezahlt CHECK (bezahlt = (bezahlt_am IS NOT NULL));

        CREATE FUNCTION domain_agrar.saatgut_lizenz_festgeschrieben() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                IF OLD.bezahlt THEN
                    RAISE EXCEPTION 'Eine bezahlte Lizenzabrechnung wird nicht geloescht.'
                        USING ERRCODE = 'check_violation';
                END IF;
                RETURN OLD;
            END IF;
            IF OLD.bezahlt OR (to_jsonb(NEW) - 'bezahlt' - 'bezahlt_am') <> (to_jsonb(OLD) - 'bezahlt' - 'bezahlt_am')
            THEN
                RAISE EXCEPTION 'Die festgeschriebene Lizenzabrechnung bleibt unveraendert; nur die Zahlung wird einmal vermerkt.'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER trg_saatgut_lizenz_festgeschrieben BEFORE UPDATE OR DELETE ON {_TABELLE}
            FOR EACH ROW EXECUTE FUNCTION domain_agrar.saatgut_lizenz_festgeschrieben();
    """)  # nosec B608 - feste Bezeichner


def downgrade() -> None:
    op.execute(f"""
        DROP TRIGGER IF EXISTS trg_saatgut_lizenz_festgeschrieben ON {_TABELLE};
        DROP FUNCTION IF EXISTS domain_agrar.saatgut_lizenz_festgeschrieben();
        DELETE FROM {_TABELLE};
        ALTER TABLE {_TABELLE}
            DROP CONSTRAINT IF EXISTS ck_saatgut_lizenz_bezahlt,
            DROP CONSTRAINT IF EXISTS ck_saatgut_lizenz_werte,
            DROP CONSTRAINT IF EXISTS ck_saatgut_lizenz_wj,
            DROP CONSTRAINT IF EXISTS ck_saatgut_lizenz_typ,
            DROP CONSTRAINT IF EXISTS uq_saatgut_lizenz,
            DROP CONSTRAINT IF EXISTS fk_saatgut_lizenz_sorte,
            DROP COLUMN festgeschrieben_von,
            DROP COLUMN gebuehr_quelle,
            DROP COLUMN gebuehr_eur_dt,
            DROP COLUMN positionen,
            DROP COLUMN menge_kg,
            DROP COLUMN sorte_id,
            ALTER COLUMN created_at DROP NOT NULL,
            ALTER COLUMN bezahlt DROP NOT NULL,
            ALTER COLUMN bezahlt DROP DEFAULT,
            ALTER COLUMN gesamt_gebuehr DROP NOT NULL,
            ALTER COLUMN gesamt_gebuehr TYPE numeric(10, 2),
            ALTER COLUMN typ TYPE varchar(50),
            ALTER COLUMN wirtschaftsjahr TYPE varchar(9);
        ALTER TABLE {_TABELLE} RENAME COLUMN wirtschaftsjahr TO saison;
        ALTER TABLE {_TABELLE}
            ADD COLUMN gebuehr_pro_tonne numeric(8, 2),
            ADD COLUMN saatgut_id varchar NOT NULL,
            ADD CONSTRAINT agrar_saatgut_lizenzen_saatgut_id_fkey FOREIGN KEY (saatgut_id)
                REFERENCES domain_agrar.agrar_saatgut (id);
    """)  # nosec B608 - feste Bezeichner
