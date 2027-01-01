"""Dienstankuendigungen: geaenderte Lohnparameter an die Mandanten melden, Kenntnisnahme je Mandant.

Lohnparameter gelten fuer alle Mandanten (Klasse D) und werden von der Plattform gepflegt. Eine freigegebene
Aenderung veraendert die Abrechnung jedes Mandanten und den Lohnexport an dessen Steuerberater. Sie wird darum
angekuendigt (eine Zeile je freigegebener Parameterzeile, fuer alle Mandanten sichtbar) und von den Lohnzustaendigen
jedes Mandanten zur Kenntnis genommen (eine Zeile je Mandant, RLS). Der Monatsabschluss zeigt die Aenderungen des
Monats und bleibt gesperrt, solange eine davon beim Mandanten nicht zur Kenntnis genommen ist.

Beide Tabellen sind Nachweise: kein UPDATE, kein DELETE (Trigger).

Startbestand: die Aenderungen zum Jahreswechsel 2027 (freigegebene, nicht abgeloeste Werte ab 01.01.2027, die vom
Vorjahreswert abweichen) - sie sind seit 01.01.2027 anzuwenden und wurden den Mandanten bisher nicht gemeldet.
"""
from __future__ import annotations

from alembic import op

revision = "dienst_ankuendigungen_20270101"
down_revision = "lohn_parameter_einheit_20270101"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_shared.dienst_ankuendigungen (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            bereich text NOT NULL CHECK (bereich IN ('PERSONAL')),
            art text NOT NULL CHECK (art IN ('lohnparameter')),
            lohn_parameter_id uuid UNIQUE REFERENCES domain_hr.lohn_parameter (id),
            titel text NOT NULL CHECK (length(btrim(titel)) > 0),
            text text NOT NULL CHECK (length(btrim(text)) > 0),
            wert_alt numeric(14, 6),
            wert_neu numeric(14, 6),
            einheit text,
            gueltig_ab date NOT NULL,
            anwendbar_ab_periode date NOT NULL,
            rueckwirkend boolean NOT NULL,
            rueckrechnung_grundlage text,
            quelle_fundstelle text NOT NULL,
            veroeffentlicht_von text NOT NULL CHECK (length(btrim(veroeffentlicht_von)) > 0),
            veroeffentlicht_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_dienst_ankuendigung_bezug CHECK (art <> 'lohnparameter' OR lohn_parameter_id IS NOT NULL),
            CONSTRAINT ck_dienst_ankuendigung_rueckwirkung CHECK (
                NOT rueckwirkend OR length(btrim(coalesce(rueckrechnung_grundlage, ''))) > 0)
        )
    """)
    op.execute("""
        CREATE INDEX ix_dienst_ankuendigungen_anwendbar
            ON domain_shared.dienst_ankuendigungen (bereich, anwendbar_ab_periode)
    """)
    op.execute("""
        CREATE TABLE domain_shared.dienst_ankuendigung_kenntnisnahmen (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id character varying NOT NULL DEFAULT public.rls_current_tenant(),
            ankuendigung_id uuid NOT NULL REFERENCES domain_shared.dienst_ankuendigungen (id),
            zur_kenntnis_von text NOT NULL CHECK (length(btrim(zur_kenntnis_von)) > 0),
            zur_kenntnis_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_dienst_ankuendigung_kenntnisnahme UNIQUE (tenant_id, ankuendigung_id)
        )
    """)
    op.execute("ALTER TABLE domain_shared.dienst_ankuendigung_kenntnisnahmen ENABLE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY tenant_isolation_select ON domain_shared.dienst_ankuendigung_kenntnisnahmen FOR SELECT USING (tenant_id = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_insert ON domain_shared.dienst_ankuendigung_kenntnisnahmen FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_update ON domain_shared.dienst_ankuendigung_kenntnisnahmen FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_delete ON domain_shared.dienst_ankuendigung_kenntnisnahmen FOR DELETE USING (tenant_id = public.rls_current_tenant())")
    op.execute("""
        CREATE FUNCTION domain_shared.dienst_ankuendigung_nachweis() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Dienstankuendigungen und Kenntnisnahmen sind Nachweise und bleiben unveraendert'
                USING ERRCODE = 'integrity_constraint_violation';
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER tr_dienst_ankuendigungen_nachweis BEFORE UPDATE OR DELETE ON domain_shared.dienst_ankuendigungen
        FOR EACH ROW EXECUTE FUNCTION domain_shared.dienst_ankuendigung_nachweis()
    """)
    op.execute("""
        CREATE TRIGGER tr_dienst_ankuendigung_kenntnisnahmen_nachweis
        BEFORE UPDATE OR DELETE ON domain_shared.dienst_ankuendigung_kenntnisnahmen
        FOR EACH ROW EXECUTE FUNCTION domain_shared.dienst_ankuendigung_nachweis()
    """)
    op.execute("""
        INSERT INTO domain_shared.dienst_ankuendigungen
            (bereich, art, lohn_parameter_id, titel, text, wert_alt, wert_neu, einheit, gueltig_ab,
             anwendbar_ab_periode, rueckwirkend, rueckrechnung_grundlage, quelle_fundstelle, veroeffentlicht_von)
        SELECT 'PERSONAL', 'lohnparameter', neu.id,
               'Lohnparameter ' || neu.schluessel || ' ab ' || to_char(neu.gueltig_ab, 'DD.MM.YYYY'),
               'Jahreswechsel 2027: ' || neu.schluessel || ' ' || trim_scale(vor.wert)::text || ' -> '
                   || trim_scale(neu.wert)::text || ' ' || neu.einheit || ', anzuwenden ab Abrechnungsmonat '
                   || to_char(neu.anwendbar_ab_periode, 'MM/YYYY') || '. Stand: ' || neu.status
                   || '. Fundstelle: ' || neu.quelle_fundstelle,
               vor.wert, neu.wert, neu.einheit, neu.gueltig_ab, neu.anwendbar_ab_periode, false, NULL,
               neu.quelle_fundstelle, 'migration dienst_ankuendigungen_20270101'
          FROM domain_hr.lohn_parameter neu
          JOIN LATERAL (
                SELECT v.wert FROM domain_hr.lohn_parameter v
                 WHERE v.schluessel = neu.schluessel AND v.szenario = 'verbindlich'
                   AND v.freigegeben_von IS NOT NULL AND v.gueltig_ab < neu.gueltig_ab
                   AND NOT EXISTS (SELECT 1 FROM domain_hr.lohn_parameter n WHERE n.ersetzt_id = v.id)
                 ORDER BY v.gueltig_ab DESC LIMIT 1) vor ON true
         WHERE neu.szenario = 'verbindlich' AND neu.freigegeben_von IS NOT NULL
           AND neu.gueltig_ab = DATE '2027-01-01' AND neu.wert <> vor.wert
           AND NOT EXISTS (SELECT 1 FROM domain_hr.lohn_parameter n WHERE n.ersetzt_id = neu.id)
    """)


def downgrade() -> None:
    # destruktiv: entfernt Ankuendigungen und Kenntnisnahmen (Nachweise); nur fuer die Rueckkehr auf den Stand davor.
    op.execute("DROP TABLE domain_shared.dienst_ankuendigung_kenntnisnahmen")
    op.execute("DROP TABLE domain_shared.dienst_ankuendigungen")
    op.execute("DROP FUNCTION domain_shared.dienst_ankuendigung_nachweis()")
