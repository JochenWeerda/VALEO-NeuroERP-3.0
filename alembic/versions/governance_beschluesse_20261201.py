"""Governance-Kern: Organe, Mandate, Sitzungen, Beschluesse, Abstimmungen, Nachweise (M3, 01.12.2026, ADR-089).

Revision ID: governance_beschluesse_20261201
Revises: geno_mitgliederabrechnung_20261130

- ``governance_gremien``: Organe des Mandanten (Vorstand, Aufsichtsrat, General- oder Vertreterversammlung), historisiert.
- ``governance_mandate``: wer wann mit welcher Funktion einem Organ angehoert; einzig das Amtsende ist einmal setzbar.
- ``governance_sitzungen``: Sitzung, gemeinsame Sitzung, Umlaufverfahren oder Versammlung - mit Protokoll im Archiv.
- ``governance_beschluesse``: der Beschluss als unveraenderbares Objekt; nur der Zustand wechselt, und nur erlaubt.
- ``governance_abstimmungen``: je Organ getrennt (nie zusammengezaehlt), nur anfuegen.
- ``governance_nachweise``: Pruefungsberichte und Nachtragspruefungen (§ 48 Abs. 2 GenG), nur anfuegen.
- ``governance_beschluss_ereignisse``: jeder Zustandswechsel, nur anfuegen.

DDL als feste Texte, damit es statisch pruefbar bleibt.
"""
from __future__ import annotations

from alembic import op

revision = "governance_beschluesse_20261201"
down_revision = "geno_mitgliederabrechnung_20261130"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_shared.governance_gremien (
            id text PRIMARY KEY,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            organ text NOT NULL CHECK (organ IN ('BOARD', 'SUPERVISORY_BOARD', 'GENERAL_ASSEMBLY',
                                                 'REPRESENTATIVE_ASSEMBLY')),
            bezeichnung text NOT NULL CHECK (length(btrim(bezeichnung)) > 0),
            gueltig_ab date NOT NULL,
            gueltig_bis date CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_ab),
            erfasst_von text NOT NULL,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_governance_gremium_id_tenant UNIQUE (id, tenant_id),
            CONSTRAINT uq_governance_gremium_beginn UNIQUE (tenant_id, organ, gueltig_ab)
        )
    """)
    op.execute("""
        CREATE TABLE domain_shared.governance_mandate (
            id text PRIMARY KEY,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            gremium_id text NOT NULL,
            person_name text NOT NULL CHECK (length(btrim(person_name)) > 0),
            partner_id text,
            mitglieds_id varchar(36),
            identitaet text,
            funktion text NOT NULL CHECK (funktion IN ('CHAIR', 'DEPUTY_CHAIR', 'MEMBER', 'SUBSTITUTE', 'SECRETARY')),
            wahlbezirk text,
            stimmrecht boolean NOT NULL DEFAULT true,
            amtsbeginn date NOT NULL,
            amtsende date CHECK (amtsende IS NULL OR amtsende >= amtsbeginn),
            bestellungsnachweis text NOT NULL CHECK (length(btrim(bestellungsnachweis)) > 0),
            erfasst_von text NOT NULL,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_governance_mandat_id_tenant UNIQUE (id, tenant_id),
            CONSTRAINT fk_governance_mandat_gremium FOREIGN KEY (gremium_id, tenant_id)
                REFERENCES domain_shared.governance_gremien (id, tenant_id)
        )
    """)
    op.execute("""
        CREATE TABLE domain_shared.governance_sitzungen (
            id text PRIMARY KEY,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            art text NOT NULL CHECK (art IN ('SESSION', 'JOINT_SESSION', 'CIRCULAR', 'ASSEMBLY')),
            datum date NOT NULL,
            gremien text[] NOT NULL CHECK (cardinality(gremien) > 0),
            veranlasst_von_mandat text,
            widerspruch boolean NOT NULL DEFAULT false,
            protokoll_nummer text,
            protokoll_artifact_id text,
            protokoll_sha256 char(64),
            erfasst_von text NOT NULL,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_governance_sitzung_id_tenant UNIQUE (id, tenant_id),
            CONSTRAINT ck_governance_sitzung_protokoll CHECK (
                (protokoll_artifact_id IS NULL) = (protokoll_sha256 IS NULL)),
            CONSTRAINT fk_governance_sitzung_veranlasser FOREIGN KEY (veranlasst_von_mandat, tenant_id)
                REFERENCES domain_shared.governance_mandate (id, tenant_id)
        )
    """)
    op.execute("""
        CREATE TABLE domain_shared.governance_beschluesse (
            id text PRIMARY KEY,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            gegenstand text NOT NULL CHECK (gegenstand IN ('MEMBER_REBATE', 'ANNUAL_ACCOUNTS_ADOPTION',
                                                           'PROFIT_APPROPRIATION', 'LOSS_COVERAGE')),
            geschaeftsjahr integer NOT NULL,
            satzungsprofil_id text NOT NULL REFERENCES domain_shared.geno_satzungsprofile (id),
            verfahren text NOT NULL CHECK (verfahren IN ('JOINT_SESSION_SEPARATE_VOTES', 'SEPARATE_ORGAN_RESOLUTIONS',
                                                         'CIRCULAR_RESOLUTION', 'SINGLE_ORGAN_RESOLUTION')),
            beschluss_datum date NOT NULL,
            inhalt jsonb NOT NULL CHECK (jsonb_typeof(inhalt) = 'object'),
            inhalt_hash char(64) NOT NULL,
            prozess_referenz text NOT NULL CHECK (length(btrim(prozess_referenz)) > 0),
            abschluss_hash char(64),
            ersetzt_beschluss text,
            ersetzungsart text CHECK (ersetzungsart IN ('REVOKE', 'SUPERSEDE')),
            status text NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT', 'PROPOSED', 'VOTED', 'REJECTED',
                'PENDING_EFFECTIVENESS', 'EFFECTIVE', 'EXECUTED', 'REVOKED', 'SUPERSEDED')),
            ergebnis text,
            bedingungen jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(bedingungen) = 'array'),
            wirksam_ab date,
            erfasst_von text NOT NULL,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            bestaetigt_von text,
            bestaetigt_am timestamptz,
            ausgefuehrt_von text,
            ausgefuehrt_am timestamptz,
            ausfuehrung jsonb,
            CONSTRAINT uq_governance_beschluss_id_tenant UNIQUE (id, tenant_id),
            CONSTRAINT ck_governance_beschluss_ersetzung CHECK ((ersetzt_beschluss IS NULL) = (ersetzungsart IS NULL)),
            CONSTRAINT ck_governance_beschluss_vier_augen CHECK (bestaetigt_von IS NULL OR bestaetigt_von <> erfasst_von),
            CONSTRAINT fk_governance_beschluss_ersetzt FOREIGN KEY (ersetzt_beschluss, tenant_id)
                REFERENCES domain_shared.governance_beschluesse (id, tenant_id)
        )
    """)
    # Ein Beschluss je Gegenstand und Vorgang wird hoechstens einmal ausgefuehrt.
    op.execute("""
        CREATE UNIQUE INDEX uq_governance_beschluss_ausgefuehrt ON domain_shared.governance_beschluesse
            (tenant_id, gegenstand, prozess_referenz) WHERE status = 'EXECUTED'
    """)
    op.execute("""
        CREATE TABLE domain_shared.governance_abstimmungen (
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            beschluss_id text NOT NULL,
            organ text NOT NULL CHECK (organ IN ('BOARD', 'SUPERVISORY_BOARD', 'GENERAL_ASSEMBLY',
                                                 'REPRESENTATIVE_ASSEMBLY')),
            gremium_id text NOT NULL,
            sitzung_id text NOT NULL,
            mitglieder integer CHECK (mitglieder IS NULL OR mitglieder >= 0),
            mitwirkende_mandate text[],
            mitwirkende integer NOT NULL CHECK (mitwirkende >= 0),
            ja integer NOT NULL CHECK (ja >= 0),
            nein integer NOT NULL CHECK (nein >= 0),
            enthaltung integer NOT NULL DEFAULT 0 CHECK (enthaltung >= 0),
            ungueltig integer NOT NULL DEFAULT 0 CHECK (ungueltig >= 0),
            beschlussfaehig boolean NOT NULL,
            angenommen boolean NOT NULL,
            grund text NOT NULL,
            erfasst_von text NOT NULL,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id, beschluss_id, organ),
            CONSTRAINT ck_governance_abstimmung_summe CHECK (ja + nein + enthaltung + ungueltig = mitwirkende),
            CONSTRAINT fk_governance_abstimmung_beschluss FOREIGN KEY (beschluss_id, tenant_id)
                REFERENCES domain_shared.governance_beschluesse (id, tenant_id),
            CONSTRAINT fk_governance_abstimmung_gremium FOREIGN KEY (gremium_id, tenant_id)
                REFERENCES domain_shared.governance_gremien (id, tenant_id),
            CONSTRAINT fk_governance_abstimmung_sitzung FOREIGN KEY (sitzung_id, tenant_id)
                REFERENCES domain_shared.governance_sitzungen (id, tenant_id)
        )
    """)
    op.execute("""
        CREATE TABLE domain_shared.governance_nachweise (
            id text PRIMARY KEY,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            art text NOT NULL CHECK (art IN ('AUDIT_REPORT', 'SUPPLEMENTARY_AUDIT')),
            geschaeftsjahr integer NOT NULL,
            abschluss_hash char(64) NOT NULL,
            rolle text NOT NULL CHECK (rolle IN ('AUDIT_ASSOCIATION', 'COOPERATIVE_AUDITOR', 'PUBLIC_ACCOUNTANT',
                                                 'TAX_ADVISOR')),
            aussteller text NOT NULL CHECK (length(btrim(aussteller)) > 0),
            artifact_id text NOT NULL,
            sha256 char(64) NOT NULL,
            erfasst_von text NOT NULL,
            erfasst_am timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE domain_shared.governance_beschluss_ereignisse (
            id text PRIMARY KEY,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            beschluss_id text NOT NULL,
            von text,
            nach text NOT NULL,
            akteur text NOT NULL,
            bemerkung text,
            zeitpunkt timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT fk_governance_ereignis_beschluss FOREIGN KEY (beschluss_id, tenant_id)
                REFERENCES domain_shared.governance_beschluesse (id, tenant_id)
        )
    """)
    op.execute("""
        CREATE FUNCTION domain_shared.governance_nur_anfuegen() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% ist nur anfuegbar - Aenderung und Loeschung sind ausgeschlossen', TG_TABLE_NAME;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION domain_shared.governance_mandat_aenderung() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'Mandate sind historisiert - beenden statt loeschen';
            END IF;
            IF OLD.amtsende IS NOT NULL OR NEW.amtsende IS NULL
               OR (to_jsonb(NEW) - 'amtsende') IS DISTINCT FROM (to_jsonb(OLD) - 'amtsende') THEN
                RAISE EXCEPTION 'An einem Mandat ist nur das Amtsende einmal setzbar';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION domain_shared.governance_sitzung_aenderung() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'Sitzungen werden nicht geloescht';
            END IF;
            IF OLD.protokoll_artifact_id IS NOT NULL OR NEW.protokoll_artifact_id IS NULL
               OR (to_jsonb(NEW) - 'protokoll_artifact_id' - 'protokoll_sha256' - 'protokoll_nummer')
                  IS DISTINCT FROM (to_jsonb(OLD) - 'protokoll_artifact_id' - 'protokoll_sha256' - 'protokoll_nummer')
            THEN
                RAISE EXCEPTION 'An einer Sitzung ist nur das Protokoll einmal hinterlegbar';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION domain_shared.governance_beschluss_aenderung() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            veraenderlich constant text[] := ARRAY['status', 'ergebnis', 'bedingungen', 'wirksam_ab', 'bestaetigt_von',
                'bestaetigt_am', 'ausgefuehrt_von', 'ausgefuehrt_am', 'ausfuehrung'];
            erlaubt boolean;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'Beschluesse werden nicht geloescht - aufheben durch Folgebeschluss';
            END IF;
            IF (to_jsonb(NEW) - veraenderlich) IS DISTINCT FROM (to_jsonb(OLD) - veraenderlich) THEN
                RAISE EXCEPTION 'Inhalt, Gegenstand und Verfahren eines Beschlusses sind unveraenderlich';
            END IF;
            IF OLD.status = NEW.status THEN
                IF (to_jsonb(NEW) - 'bedingungen') IS DISTINCT FROM (to_jsonb(OLD) - 'bedingungen')
                   OR OLD.status <> 'PENDING_EFFECTIVENESS' THEN
                    RAISE EXCEPTION 'Beschluss %: ohne Zustandswechsel ist keine Aenderung erlaubt', OLD.id;
                END IF;
                RETURN NEW;
            END IF;
            erlaubt := CASE OLD.status
                WHEN 'DRAFT' THEN NEW.status IN ('PROPOSED')
                WHEN 'PROPOSED' THEN NEW.status IN ('VOTED', 'REJECTED')
                WHEN 'VOTED' THEN NEW.status IN ('PENDING_EFFECTIVENESS', 'EFFECTIVE', 'REVOKED', 'SUPERSEDED')
                WHEN 'PENDING_EFFECTIVENESS' THEN NEW.status IN ('EFFECTIVE', 'REVOKED', 'SUPERSEDED')
                WHEN 'EFFECTIVE' THEN NEW.status IN ('EXECUTED', 'REVOKED', 'SUPERSEDED')
                ELSE false END;
            IF NOT erlaubt THEN
                RAISE EXCEPTION 'Beschluss %: Wechsel von % nach % ist nicht erlaubt', OLD.id, OLD.status, NEW.status;
            END IF;
            IF OLD.bestaetigt_von IS NOT NULL AND NEW.bestaetigt_von IS DISTINCT FROM OLD.bestaetigt_von
               OR OLD.ausgefuehrt_von IS NOT NULL AND NEW.ausgefuehrt_von IS DISTINCT FROM OLD.ausgefuehrt_von THEN
                RAISE EXCEPTION 'Beschluss %: Bestaetigung und Ausfuehrung sind einmalig', OLD.id;
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER tr_governance_abstimmungen_nur_anfuegen BEFORE UPDATE OR DELETE ON domain_shared.governance_abstimmungen
        FOR EACH ROW EXECUTE FUNCTION domain_shared.governance_nur_anfuegen()
    """)
    op.execute("""
        CREATE TRIGGER tr_governance_nachweise_nur_anfuegen BEFORE UPDATE OR DELETE ON domain_shared.governance_nachweise
        FOR EACH ROW EXECUTE FUNCTION domain_shared.governance_nur_anfuegen()
    """)
    op.execute("""
        CREATE TRIGGER tr_governance_beschluss_ereignisse_nur_anfuegen BEFORE UPDATE OR DELETE ON domain_shared.governance_beschluss_ereignisse
        FOR EACH ROW EXECUTE FUNCTION domain_shared.governance_nur_anfuegen()
    """)
    op.execute("""
        CREATE TRIGGER tr_governance_mandat_aenderung BEFORE UPDATE OR DELETE ON domain_shared.governance_mandate
        FOR EACH ROW EXECUTE FUNCTION domain_shared.governance_mandat_aenderung()
    """)
    op.execute("""
        CREATE TRIGGER tr_governance_sitzung_aenderung BEFORE UPDATE OR DELETE ON domain_shared.governance_sitzungen
        FOR EACH ROW EXECUTE FUNCTION domain_shared.governance_sitzung_aenderung()
    """)
    op.execute("""
        CREATE TRIGGER tr_governance_beschluss_aenderung BEFORE UPDATE OR DELETE
        ON domain_shared.governance_beschluesse
        FOR EACH ROW EXECUTE FUNCTION domain_shared.governance_beschluss_aenderung()
    """)
    op.execute("""
        ALTER TABLE domain_shared.governance_gremien ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.governance_gremien FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.governance_gremien FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.governance_gremien FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.governance_gremien FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_shared.governance_mandate ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.governance_mandate FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.governance_mandate FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.governance_mandate FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.governance_mandate FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_shared.governance_sitzungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.governance_sitzungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.governance_sitzungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.governance_sitzungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.governance_sitzungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_shared.governance_beschluesse ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.governance_beschluesse FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.governance_beschluesse FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.governance_beschluesse FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.governance_beschluesse FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_shared.governance_abstimmungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.governance_abstimmungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.governance_abstimmungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.governance_abstimmungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.governance_abstimmungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_shared.governance_nachweise ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.governance_nachweise FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.governance_nachweise FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.governance_nachweise FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.governance_nachweise FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_shared.governance_beschluss_ereignisse ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.governance_beschluss_ereignisse FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.governance_beschluss_ereignisse FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.governance_beschluss_ereignisse FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.governance_beschluss_ereignisse FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_shared.governance_beschluss_ereignisse")
    op.execute("DROP TABLE IF EXISTS domain_shared.governance_nachweise")
    op.execute("DROP TABLE IF EXISTS domain_shared.governance_abstimmungen")
    op.execute("DROP TABLE IF EXISTS domain_shared.governance_beschluesse")
    op.execute("DROP TABLE IF EXISTS domain_shared.governance_sitzungen")
    op.execute("DROP TABLE IF EXISTS domain_shared.governance_mandate")
    op.execute("DROP TABLE IF EXISTS domain_shared.governance_gremien")
    op.execute("DROP FUNCTION IF EXISTS domain_shared.governance_beschluss_aenderung()")
    op.execute("DROP FUNCTION IF EXISTS domain_shared.governance_sitzung_aenderung()")
    op.execute("DROP FUNCTION IF EXISTS domain_shared.governance_mandat_aenderung()")
    op.execute("DROP FUNCTION IF EXISTS domain_shared.governance_nur_anfuegen()")
