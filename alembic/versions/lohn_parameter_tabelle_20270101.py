"""Lohn- und SV-Parameter als versionierte Tabelle (Nutzerentscheidung 01.01.2027).

Revision ID: lohn_parameter_tabelle_20270101
Revises: agrar_stammdaten_mandant_20270101

``domain_hr.lohn_parameter`` fuehrt jeden Wert der Lohnvorschau (Beitragsbemessungsgrenzen, Rechengroessen,
Beitragssaetze, Tarif § 32a EStG, Soli-Freigrenze) mit Gueltigkeit (auch unterjaehrig), Herkunft (verkuendet,
Uebergang, Entwurf, ungeprueft), Fundstelle und Vier-Augen-Freigabe. Bis dahin standen die Werte als Konstanten
in ``app/services/lohn_service.py``; jede Aenderung brauchte ein Deployment, keine trug eine Quelle.

Zwei Zeitachsen: ``gueltig_ab``/``gueltig_bis`` ist die fachliche Gueltigkeit, ``anwendbar_ab_periode`` der
Abrechnungsmonat, ab dem die Software den Stand anwendet. Ein rueckwirkend verkuendeter Tarif (PAP-Update zum
1. Januar, im Mai eingespielt) traegt gueltig_ab 2027-01-01 und anwendbar_ab 2027-05; die im Januar versandte
Abrechnung bleibt mit dem Stand Januar nachrechenbar. Rueckwirkung braucht eine Grundlage
(``rueckrechnung_grundlage``: § 41c Abs. 1 EStG bei der Lohnsteuer, korrigierte Beitragsnachweise bei der SV).

Zeilen sind unveraenderbar: einmal setzbar ist nur die Freigabe. Eine Korrektur ist eine neue Zeile mit
``ersetzt_id``; Loeschen ist ausgeschlossen. Systemweite Referenzdaten ohne Mandant (RLS-Klasse D).

Startwerte: die bisherigen Konstanten 2025-2027 und das Entwurfsszenario 2027. Sie gelten als freigegeben durch
die Bestandsuebernahme; ihre Herkunft steht im Status (2027: Lohnsteuer im Uebergang, Beitragssaetze ungeprueft).

DDL als feste Texte, damit es statisch pruefbar bleibt.
"""
from __future__ import annotations

from alembic import op

revision = "lohn_parameter_tabelle_20270101"
down_revision = "agrar_stammdaten_mandant_20270101"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS domain_hr")
    op.execute("""
        CREATE TABLE domain_hr.lohn_parameter (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            schluessel text NOT NULL CHECK (schluessel ~ '^[a-z0-9_]+$'),
            block text NOT NULL CHECK (block IN ('sozialversicherung', 'beitragssaetze', 'lohnsteuer')),
            wert numeric(14, 6) NOT NULL,
            einheit text NOT NULL CHECK (einheit IN ('EUR/Monat', 'EUR/Jahr', 'Satz', 'Faktor')),
            gueltig_ab date NOT NULL,
            gueltig_bis date CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_ab),
            anwendbar_ab_periode date NOT NULL,
            veroeffentlicht_am date,
            rueckrechnung_grundlage text,
            status text NOT NULL CHECK (status IN ('enacted', 'transitional', 'draft', 'unverified')),
            szenario text NOT NULL DEFAULT 'verbindlich' CHECK (szenario IN ('verbindlich', 'entwurf')),
            quelle_fundstelle text NOT NULL CHECK (length(btrim(quelle_fundstelle)) > 0),
            quelle_url text,
            quelle_abgerufen_am date,
            ersetzt_id uuid REFERENCES domain_hr.lohn_parameter (id),
            erfasst_von text NOT NULL CHECK (length(btrim(erfasst_von)) > 0),
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            freigegeben_von text,
            freigegeben_am timestamptz,
            CONSTRAINT ck_lohn_parameter_vier_augen CHECK (freigegeben_von IS NULL OR freigegeben_von <> erfasst_von),
            CONSTRAINT ck_lohn_parameter_freigabe_vollstaendig CHECK ((freigegeben_von IS NULL) = (freigegeben_am IS NULL)),
            CONSTRAINT ck_lohn_parameter_entwurf CHECK (szenario = 'verbindlich' OR status = 'draft'),
            CONSTRAINT ck_lohn_parameter_nicht_sich_selbst CHECK (ersetzt_id IS NULL OR ersetzt_id <> id),
            CONSTRAINT ck_lohn_parameter_anwendbar_monat CHECK (
                anwendbar_ab_periode = date_trunc('month', anwendbar_ab_periode)::date
                AND anwendbar_ab_periode >= date_trunc('month', gueltig_ab)::date),
            CONSTRAINT ck_lohn_parameter_rueckwirkung_begruendet CHECK (
                anwendbar_ab_periode = date_trunc('month', gueltig_ab)::date
                OR length(btrim(coalesce(rueckrechnung_grundlage, ''))) > 0)
        )
    """)
    op.execute("""
        CREATE INDEX ix_lohn_parameter_gueltig ON domain_hr.lohn_parameter (schluessel, szenario, gueltig_ab)
    """)
    op.execute("""
        CREATE FUNCTION domain_hr.lohn_parameter_aenderung() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'Lohnparameter werden nicht geloescht - ersetzen durch eine neue Zeile';
            END IF;
            IF OLD.freigegeben_von IS NOT NULL THEN
                RAISE EXCEPTION 'Lohnparameter %: freigegeben und damit unveraenderlich', OLD.id;
            END IF;
            IF (to_jsonb(NEW) - ARRAY['freigegeben_von', 'freigegeben_am'])
                    IS DISTINCT FROM (to_jsonb(OLD) - ARRAY['freigegeben_von', 'freigegeben_am'])
                    OR NEW.freigegeben_von IS NULL THEN
                RAISE EXCEPTION 'Lohnparameter %: einmal setzbar ist nur die Freigabe', OLD.id;
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER tr_lohn_parameter_unveraenderlich BEFORE UPDATE OR DELETE ON domain_hr.lohn_parameter
        FOR EACH ROW EXECUTE FUNCTION domain_hr.lohn_parameter_aenderung()
    """)
    op.execute("""
        INSERT INTO domain_hr.lohn_parameter (schluessel, block, wert, einheit, gueltig_ab, gueltig_bis, anwendbar_ab_periode,
                                              status, szenario,
                                              quelle_fundstelle, quelle_url, quelle_abgerufen_am,
                                              erfasst_von, freigegeben_von, freigegeben_am)
        SELECT v.schluessel, v.block, v.wert::numeric, v.einheit, v.gueltig_ab::date, v.gueltig_bis::date,
               v.gueltig_ab::date, v.status,
               v.szenario, v.quelle_fundstelle, v.quelle_url, v.quelle_abgerufen_am::date,
               'migration lohn_parameter_tabelle_20270101',
               'Bestandsuebernahme der Konstanten aus lohn_service (Stand 01.01.2027)', now()
          FROM (VALUES
            ('bbg_kv_pv_month', 'sozialversicherung', 5512.50, 'EUR/Monat', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2025', NULL, NULL),
            ('bbg_rv_alv_month', 'sozialversicherung', 8050.00, 'EUR/Monat', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2025', NULL, NULL),
            ('kv_general_rate', 'beitragssaetze', 0.146, 'Satz', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('kv_additional_rate_avg', 'beitragssaetze', 0.025, 'EUR/Jahr', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('rv_rate', 'beitragssaetze', 0.186, 'Satz', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('alv_rate', 'beitragssaetze', 0.026, 'Satz', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('pv_rate', 'beitragssaetze', 0.036, 'Satz', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('pv_childless_surcharge_employee', 'beitragssaetze', 0.006, 'Satz', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('grundfreibetrag_year', 'lohnsteuer', 12096.00, 'EUR/Jahr', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('arbeitnehmer_pauschbetrag_year', 'lohnsteuer', 1230.00, 'EUR/Jahr', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone2_bis', 'lohnsteuer', 17443, 'EUR/Jahr', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone2_faktor', 'lohnsteuer', 932.30, 'Faktor', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone3_bis', 'lohnsteuer', 68480, 'EUR/Jahr', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone3_faktor', 'lohnsteuer', 176.64, 'Faktor', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone3_sockel', 'lohnsteuer', 1015.13, 'EUR/Jahr', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone4_bis', 'lohnsteuer', 277825, 'EUR/Jahr', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone4_abzug', 'lohnsteuer', 10911.92, 'EUR/Jahr', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone5_abzug', 'lohnsteuer', 19246.67, 'EUR/Jahr', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('soli_freigrenze_year', 'lohnsteuer', 19950, 'EUR/Jahr', '2025-01-01', '2025-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('bbg_kv_pv_month', 'sozialversicherung', 5812.50, 'EUR/Monat', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2026', NULL, NULL),
            ('bbg_rv_alv_month', 'sozialversicherung', 8450.00, 'EUR/Monat', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2026', NULL, NULL),
            ('jaeg_year', 'sozialversicherung', 77400, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2026', NULL, NULL),
            ('jaeg_6_7_year', 'sozialversicherung', 69750, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2026', NULL, NULL),
            ('kv_general_rate', 'beitragssaetze', 0.146, 'Satz', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('kv_additional_rate_avg', 'beitragssaetze', 0.029, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('rv_rate', 'beitragssaetze', 0.186, 'Satz', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('alv_rate', 'beitragssaetze', 0.026, 'Satz', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('pv_rate', 'beitragssaetze', 0.036, 'Satz', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('pv_childless_surcharge_employee', 'beitragssaetze', 0.006, 'Satz', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 241 SGB V, durchschnittlicher Zusatzbeitrag § 242a SGB V, RV-Beitragssatz, § 341 SGB III, § 55 SGB XI', NULL, NULL),
            ('grundfreibetrag_year', 'lohnsteuer', 12348.00, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('arbeitnehmer_pauschbetrag_year', 'lohnsteuer', 1230.00, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone2_bis', 'lohnsteuer', 17799, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone2_faktor', 'lohnsteuer', 914.51, 'Faktor', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone3_bis', 'lohnsteuer', 69878, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone3_faktor', 'lohnsteuer', 173.10, 'Faktor', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone3_sockel', 'lohnsteuer', 1034.87, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone4_bis', 'lohnsteuer', 277825, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone4_abzug', 'lohnsteuer', 11135.63, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('tarif_zone5_abzug', 'lohnsteuer', 19470.38, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('soli_freigrenze_year', 'lohnsteuer', 20350, 'EUR/Jahr', '2026-01-01', '2026-12-31', 'enacted', 'verbindlich', '§ 32a, § 9a EStG, § 3 SolZG i.d.F. Steuerfortentwicklungsgesetz (BGBl. 2024 I Nr. 449)', NULL, NULL),
            ('bbg_kv_pv_month', 'sozialversicherung', 6375.00, 'EUR/Monat', '2027-01-01', NULL, 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2027 (Bundesrat 20.11.2026); vor Produktivlauf gegen BGBl. pruefen', 'https://www.bmas.de/DE/Service/Gesetze-und-Gesetzesvorhaben/sozialversicherungs-rechengroessenverordnung-2027.html', '2027-01-01'),
            ('bbg_rv_alv_month', 'sozialversicherung', 8850.00, 'EUR/Monat', '2027-01-01', NULL, 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2027 (Bundesrat 20.11.2026); vor Produktivlauf gegen BGBl. pruefen', 'https://www.bmas.de/DE/Service/Gesetze-und-Gesetzesvorhaben/sozialversicherungs-rechengroessenverordnung-2027.html', '2027-01-01'),
            ('bbg_knappschaft_month', 'sozialversicherung', 10900.00, 'EUR/Monat', '2027-01-01', NULL, 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2027 (Bundesrat 20.11.2026); vor Produktivlauf gegen BGBl. pruefen', 'https://www.bmas.de/DE/Service/Gesetze-und-Gesetzesvorhaben/sozialversicherungs-rechengroessenverordnung-2027.html', '2027-01-01'),
            ('bezugsgroesse_month', 'sozialversicherung', 4130.00, 'EUR/Monat', '2027-01-01', NULL, 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2027 (Bundesrat 20.11.2026); vor Produktivlauf gegen BGBl. pruefen', 'https://www.bmas.de/DE/Service/Gesetze-und-Gesetzesvorhaben/sozialversicherungs-rechengroessenverordnung-2027.html', '2027-01-01'),
            ('jaeg_year', 'sozialversicherung', 84150, 'EUR/Jahr', '2027-01-01', NULL, 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2027 (Bundesrat 20.11.2026); vor Produktivlauf gegen BGBl. pruefen', 'https://www.bmas.de/DE/Service/Gesetze-und-Gesetzesvorhaben/sozialversicherungs-rechengroessenverordnung-2027.html', '2027-01-01'),
            ('jaeg_6_7_year', 'sozialversicherung', 72900, 'EUR/Jahr', '2027-01-01', NULL, 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2027 (Bundesrat 20.11.2026); vor Produktivlauf gegen BGBl. pruefen', 'https://www.bmas.de/DE/Service/Gesetze-und-Gesetzesvorhaben/sozialversicherungs-rechengroessenverordnung-2027.html', '2027-01-01'),
            ('jaeg_6_8_year', 'sozialversicherung', 80550, 'EUR/Jahr', '2027-01-01', NULL, 'enacted', 'verbindlich', 'Sozialversicherungsrechengroessen-Verordnung 2027 (Bundesrat 20.11.2026); vor Produktivlauf gegen BGBl. pruefen', 'https://www.bmas.de/DE/Service/Gesetze-und-Gesetzesvorhaben/sozialversicherungs-rechengroessenverordnung-2027.html', '2027-01-01'),
            ('kv_general_rate', 'beitragssaetze', 0.146, 'Satz', '2027-01-01', NULL, 'unverified', 'verbindlich', 'aus 2026 uebernommen - fuer 2027 nicht geprueft', NULL, NULL),
            ('kv_additional_rate_avg', 'beitragssaetze', 0.029, 'EUR/Jahr', '2027-01-01', NULL, 'unverified', 'verbindlich', 'aus 2026 uebernommen - fuer 2027 nicht geprueft', NULL, NULL),
            ('rv_rate', 'beitragssaetze', 0.186, 'Satz', '2027-01-01', NULL, 'unverified', 'verbindlich', 'aus 2026 uebernommen - fuer 2027 nicht geprueft', NULL, NULL),
            ('alv_rate', 'beitragssaetze', 0.026, 'Satz', '2027-01-01', NULL, 'unverified', 'verbindlich', 'aus 2026 uebernommen - fuer 2027 nicht geprueft', NULL, NULL),
            ('pv_rate', 'beitragssaetze', 0.036, 'Satz', '2027-01-01', NULL, 'unverified', 'verbindlich', 'aus 2026 uebernommen - fuer 2027 nicht geprueft', NULL, NULL),
            ('pv_childless_surcharge_employee', 'beitragssaetze', 0.006, 'Satz', '2027-01-01', NULL, 'unverified', 'verbindlich', 'aus 2026 uebernommen - fuer 2027 nicht geprueft', NULL, NULL),
            ('grundfreibetrag_year', 'lohnsteuer', 12348.00, 'EUR/Jahr', '2027-01-01', NULL, 'transitional', 'verbindlich', 'Uebergang: Tarif/PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG', NULL, NULL),
            ('arbeitnehmer_pauschbetrag_year', 'lohnsteuer', 1230.00, 'EUR/Jahr', '2027-01-01', NULL, 'transitional', 'verbindlich', 'Uebergang: Tarif/PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG', NULL, NULL),
            ('tarif_zone2_bis', 'lohnsteuer', 17799, 'EUR/Jahr', '2027-01-01', NULL, 'transitional', 'verbindlich', 'Uebergang: Tarif/PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG', NULL, NULL),
            ('tarif_zone2_faktor', 'lohnsteuer', 914.51, 'Faktor', '2027-01-01', NULL, 'transitional', 'verbindlich', 'Uebergang: Tarif/PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG', NULL, NULL),
            ('tarif_zone3_bis', 'lohnsteuer', 69878, 'EUR/Jahr', '2027-01-01', NULL, 'transitional', 'verbindlich', 'Uebergang: Tarif/PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG', NULL, NULL),
            ('tarif_zone3_faktor', 'lohnsteuer', 173.10, 'Faktor', '2027-01-01', NULL, 'transitional', 'verbindlich', 'Uebergang: Tarif/PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG', NULL, NULL),
            ('tarif_zone3_sockel', 'lohnsteuer', 1034.87, 'EUR/Jahr', '2027-01-01', NULL, 'transitional', 'verbindlich', 'Uebergang: Tarif/PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG', NULL, NULL),
            ('tarif_zone4_bis', 'lohnsteuer', 277825, 'EUR/Jahr', '2027-01-01', NULL, 'transitional', 'verbindlich', 'Uebergang: Tarif/PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG', NULL, NULL),
            ('tarif_zone4_abzug', 'lohnsteuer', 11135.63, 'EUR/Jahr', '2027-01-01', NULL, 'transitional', 'verbindlich', 'Uebergang: Tarif/PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG', NULL, NULL),
            ('tarif_zone5_abzug', 'lohnsteuer', 19470.38, 'EUR/Jahr', '2027-01-01', NULL, 'transitional', 'verbindlich', 'Uebergang: Tarif/PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG', NULL, NULL),
            ('soli_freigrenze_year', 'lohnsteuer', 20350, 'EUR/Jahr', '2027-01-01', NULL, 'transitional', 'verbindlich', 'Uebergang: Tarif/PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG', NULL, NULL),
            ('grundfreibetrag_year', 'lohnsteuer', 12564.00, 'EUR/Jahr', '2027-01-01', NULL, 'draft', 'entwurf', 'Entwurf Tarif 2027 (Angabe 01.01.2027, Quelle nicht geprueft)', NULL, NULL),
            ('arbeitnehmer_pauschbetrag_year', 'lohnsteuer', 1430.00, 'EUR/Jahr', '2027-01-01', NULL, 'draft', 'entwurf', 'Entwurf Tarif 2027 (Angabe 01.01.2027, Quelle nicht geprueft)', NULL, NULL)
          ) AS v(schluessel, block, wert, einheit, gueltig_ab, gueltig_bis, status, szenario,
                 quelle_fundstelle, quelle_url, quelle_abgerufen_am)
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_hr.lohn_parameter")
    op.execute("DROP FUNCTION domain_hr.lohn_parameter_aenderung()")
