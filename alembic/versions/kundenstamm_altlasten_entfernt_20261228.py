"""Kundenstamm-Altlasten entfernt: leere Untertabellen und zweiter CRM-Kundenspeicher (28.12.2026).

Revision ID: kundenstamm_altlasten_entfernt_20261228
Revises: create_all_tabellen_migriert_20261227

Nutzerentscheidung 28.12.2026: entfernen statt umziehen. Elf Untertabellen von ``public.kunden`` (Profil, Versand,
Lieferung/Zahlung, Datenschutz, Genossenschaft, Freitext, E-Mail-Verteiler, Betriebsgemeinschaften, CpD-Konten,
Rabatte, Preise) und der zweite CRM-Kundenspeicher (``domain_crm.crm_customers`` mit ``crm_contacts``,
``crm_activities``, ``crm_visit_reports``) legte nur ``create_all`` an; alle sind leer und ohne Leser. Die Fachwege
fuehrt der Geschaeftspartner im Kundenstamm (``domain_crm.business_partner_*``), Besuche ``domain_crm.activities``.

``public.kunden`` selbst, ``kunden_ansprechpartner`` und ``kunden_allgemein_erweitert`` bleiben. In einer frischen
Datenbank fehlen die Tabellen ohnehin; die Migration raeumt gewachsene Datenbanken auf und haelt an, sobald eine der
Tabellen Zeilen hat.
"""
from __future__ import annotations

from alembic import op

revision = "kundenstamm_altlasten_entfernt_20261228"
down_revision = "create_all_tabellen_migriert_20261227"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # destruktiv: die Tabellen sind leer und ohne Modell, Weg oder Leser (Nutzerentscheidung 28.12.2026); der DO-Block
    # haelt an, wenn auch nur eine Zeile darin steht, damit nichts verloren geht.
    op.execute(r"""
DO $$
DECLARE
    tabelle text;
    anzahl bigint;
    fk record;
BEGIN
    FOREACH tabelle IN ARRAY ARRAY[
        'public.kunden_profil', 'public.kunden_versand', 'public.kunden_lieferung_zahlung',
        'public.kunden_datenschutz', 'public.kunden_genossenschaft', 'public.kunden_freitext',
        'public.kunden_email_verteiler', 'public.kunden_betriebsgemeinschaften', 'public.kunden_cpd_konto',
        'public.kunden_rabatte_detail', 'public.kunden_preise_detail',
        'domain_crm.crm_visit_reports', 'domain_crm.crm_activities', 'domain_crm.crm_contacts',
        'domain_crm.crm_customers'
    ] LOOP
        IF to_regclass(tabelle) IS NOT NULL THEN
            EXECUTE format('SELECT count(*) FROM %s', tabelle) INTO anzahl;
            IF anzahl > 0 THEN
                RAISE EXCEPTION 'Kundenstamm-Altlast % hat % Zeilen - erst uebernehmen, dann entfernen', tabelle, anzahl;
            END IF;
        END IF;
    END LOOP;

    -- crm_opportunities bleibt; nur ihr Fremdschluessel auf den entfallenden Kundenspeicher faellt weg.
    FOR fk IN
        SELECT c.conname, c.conrelid::regclass AS tab FROM pg_constraint c
         WHERE c.contype = 'f' AND c.confrelid = to_regclass('domain_crm.crm_customers')
           AND c.conrelid = to_regclass('domain_crm.crm_opportunities')
    LOOP
        EXECUTE format('ALTER TABLE %s DROP CONSTRAINT %I', fk.tab, fk.conname);
    END LOOP;
END $$;

DROP TABLE IF EXISTS public.kunden_profil;
DROP TABLE IF EXISTS public.kunden_versand;
DROP TABLE IF EXISTS public.kunden_lieferung_zahlung;
DROP TABLE IF EXISTS public.kunden_datenschutz;
DROP TABLE IF EXISTS public.kunden_genossenschaft;
DROP TABLE IF EXISTS public.kunden_freitext;
DROP TABLE IF EXISTS public.kunden_email_verteiler;
DROP TABLE IF EXISTS public.kunden_betriebsgemeinschaften;
DROP TABLE IF EXISTS public.kunden_cpd_konto;
DROP TABLE IF EXISTS public.kunden_rabatte_detail;
DROP TABLE IF EXISTS public.kunden_preise_detail;
DROP TABLE IF EXISTS domain_crm.crm_visit_reports;
DROP TABLE IF EXISTS domain_crm.crm_activities;
DROP TABLE IF EXISTS domain_crm.crm_contacts;
DROP TABLE IF EXISTS domain_crm.crm_customers;
""")


def downgrade() -> None:
    # irreversibel: die Tabellen waren leer und ohne Modell; eine Migration legte sie nie an, ein Downgrade haette
    # nichts wiederherzustellen und wuerde nur die Altlast zurueckbringen.
    pass
