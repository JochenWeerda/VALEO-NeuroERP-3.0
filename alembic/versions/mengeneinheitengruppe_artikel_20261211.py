"""Mengeneinheitengruppe am Artikel, Vorschlag aus der Warengruppe (Spec preisbezug-saatguteinheiten-20261210, PR 1).

Die Mengeneinheitengruppe (``domain_shared.artikel_mengeneinheitengruppen``: Bestands-, EK-, VK- und **eine**
Preiseinheit) wird Traeger des Kalkulationspreisbezugs. EK- und VK-Preisbezug sind damit standardmaessig identisch.

- ``articles.mengeneinheitengruppe_id``: die Gruppe des Artikels, zusammengesetzter Fremdschluessel ueber
  ``tenant_id`` (mandantenfremde Gruppen sind ausgeschlossen).
- ``warengruppen.mengeneinheitengruppe_id``: Vorschlag fuer neue Artikel der Warengruppe (Vorgabe 10.12.2026:
  Mengeneinheiten sind anpassbare Vorschlaege bei der Stammdatenanlage).
- ``articles.preiseinheit_abweichend``: abweichender Kalkulationspreisbezug am Artikel (Kuerzel des
  Mengeneinheitenstamms); leer heisst: Preiseinheit der Gruppe.

Abgeloest wird der Freitext ``articles.einheit_preiseinheit`` (z. B. "100 kg"). Werte, die eindeutig einer aktiven
Mengeneinheit des Mandanten entsprechen, wandern nach ``preiseinheit_abweichend``. Bleibt ein nicht leerer Wert
ohne eindeutiges Ziel (unbekannt oder mehrdeutig), bricht die Migration ab, statt ihn mit der Spalte zu loeschen.
"""
from alembic import op

revision = "mengeneinheitengruppe_artikel_20261211"
down_revision = "agent_workflow_zwischenstand_20261210"
branch_labels = None
depends_on = None


# Uebernahme des Freitexts (auch im Test genutzt): gaengige Schreibweisen auf das Kuerzel, dann nur bei genau
# einem Treffer im aktiven Mengeneinheitenstamm des Mandanten. Der Index ix_mengeneinheit_tenant_kz unterscheidet
# Gross-/Kleinschreibung; "kg" und "KG" koennen also beide aktiv sein - dann wird nichts geraten.
_ZIEL = """CASE lower(regexp_replace(a.einheit_preiseinheit, '\\s+', '', 'g'))
                   WHEN '100kg' THEN 'dt' WHEN 'dz' THEN 'dt' WHEN '1000kg' THEN 't' WHEN 'to' THEN 't'
                   WHEN 'ltr' THEN 'l' WHEN 'stk' THEN 'st'
                   ELSE lower(btrim(a.einheit_preiseinheit)) END"""

UEBERNEHMEN = f"""
        UPDATE domain_inventory.articles a SET preiseinheit_abweichend = (
               SELECT min(m.einheit_kuerzel) FROM domain_shared.artikel_mengeneinheiten m
                WHERE m.tenant_id = a.tenant_id AND m.aktiv AND lower(m.einheit_kuerzel) = {_ZIEL})
         WHERE a.preiseinheit_abweichend IS NULL AND a.einheit_preiseinheit IS NOT NULL
           AND (SELECT count(*) FROM domain_shared.artikel_mengeneinheiten m
                 WHERE m.tenant_id = a.tenant_id AND m.aktiv AND lower(m.einheit_kuerzel) = {_ZIEL}) = 1;
"""

# Freitexte, die nach der Uebernahme ohne Ziel bleiben (unbekannt oder mehrdeutig). Leere Texte zaehlen nicht.
RESTE = """
        SELECT count(*) FROM domain_inventory.articles
         WHERE preiseinheit_abweichend IS NULL AND einheit_preiseinheit IS NOT NULL
           AND einheit_preiseinheit !~ '^\\s*$';
"""


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_shared.artikel_mengeneinheitengruppen
            ADD CONSTRAINT uq_me_gruppen_id_tenant UNIQUE (id, tenant_id);

        ALTER TABLE domain_inventory.articles ADD COLUMN mengeneinheitengruppe_id text;
        COMMENT ON COLUMN domain_inventory.articles.mengeneinheitengruppe_id IS
            'Mengeneinheitengruppe desselben Mandanten: Bestands-, EK-, VK- und Kalkulationspreiseinheit';
        ALTER TABLE domain_inventory.articles
            ADD CONSTRAINT fk_articles_me_gruppe_tenant FOREIGN KEY (mengeneinheitengruppe_id, tenant_id)
            REFERENCES domain_shared.artikel_mengeneinheitengruppen (id, tenant_id) ON DELETE RESTRICT;
        CREATE INDEX ix_articles_me_gruppe_id ON domain_inventory.articles (tenant_id, mengeneinheitengruppe_id)
            WHERE mengeneinheitengruppe_id IS NOT NULL;

        ALTER TABLE domain_inventory.articles ADD COLUMN preiseinheit_abweichend varchar(10);
        COMMENT ON COLUMN domain_inventory.articles.preiseinheit_abweichend IS
            'Abweichender Kalkulationspreisbezug (Kuerzel des Mengeneinheitenstamms); leer = Preiseinheit der Gruppe';

        ALTER TABLE domain_shared.warengruppen ADD COLUMN mengeneinheitengruppe_id text;
        COMMENT ON COLUMN domain_shared.warengruppen.mengeneinheitengruppe_id IS
            'Vorschlag der Mengeneinheitengruppe fuer neue Artikel dieser Warengruppe';
        ALTER TABLE domain_shared.warengruppen
            ADD CONSTRAINT fk_warengruppen_me_gruppe_tenant FOREIGN KEY (mengeneinheitengruppe_id, tenant_id)
            REFERENCES domain_shared.artikel_mengeneinheitengruppen (id, tenant_id) ON DELETE SET NULL (mengeneinheitengruppe_id);
    """)
    # Nur Daten (kein DDL): eindeutige Uebernahme des Freitexts, danach faellt er weg.
    from sqlalchemy import text

    bind = op.get_bind()
    bind.execute(text(UEBERNEHMEN))
    reste = bind.execute(text(RESTE)).scalar()
    if reste:
        raise RuntimeError(
            f"{reste} Artikel haben eine Preiseinheit als Freitext, die keiner aktiven Mengeneinheit eindeutig "
            "entspricht. Vor dieser Migration zuordnen oder leeren (Vorpruefung: "
            "scripts/sql/preiseinheit_vorpruefung.sql); die Spalte wird sonst ohne Ersatz entfernt.")
    # destruktiv: Freitext einheit_preiseinheit wird durch Gruppe + preiseinheit_abweichend abgeloest; jeder
    # nicht leere Wert ist oben eindeutig uebernommen, sonst bricht die Migration davor ab.
    op.execute("ALTER TABLE domain_inventory.articles DROP COLUMN einheit_preiseinheit")


def downgrade() -> None:
    op.execute("""
        ALTER TABLE domain_inventory.articles ADD COLUMN IF NOT EXISTS einheit_preiseinheit varchar(20);
        UPDATE domain_inventory.articles SET einheit_preiseinheit = preiseinheit_abweichend
         WHERE preiseinheit_abweichend IS NOT NULL;
        ALTER TABLE domain_shared.warengruppen DROP CONSTRAINT IF EXISTS fk_warengruppen_me_gruppe_tenant;
        ALTER TABLE domain_shared.warengruppen DROP COLUMN IF EXISTS mengeneinheitengruppe_id;
        ALTER TABLE domain_inventory.articles DROP COLUMN IF EXISTS preiseinheit_abweichend;
        DROP INDEX IF EXISTS domain_inventory.ix_articles_me_gruppe_id;
        ALTER TABLE domain_inventory.articles DROP CONSTRAINT IF EXISTS fk_articles_me_gruppe_tenant;
        ALTER TABLE domain_inventory.articles DROP COLUMN IF EXISTS mengeneinheitengruppe_id;
        ALTER TABLE domain_shared.artikel_mengeneinheitengruppen DROP CONSTRAINT IF EXISTS uq_me_gruppen_id_tenant;
    """)
