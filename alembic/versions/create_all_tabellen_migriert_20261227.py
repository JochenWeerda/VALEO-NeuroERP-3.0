"""Zehn Modelltabellen, die bisher nur ``create_all`` anlegte, bekommen ihre Migration (27.12.2026).

Revision ID: create_all_tabellen_migriert_20261227
Revises: periodische_buchungen_ein_weg_20261227

``scripts/init_db.py`` legt nach den Migrationen per ``Base.metadata.create_all`` an, was keine Migration kennt. Eine
Installation nur mit ``alembic upgrade head`` (Pruefstand valeo_probe, jede Neuinstallation ohne init_db) hatte diese
Tabellen nicht: Kontakte (DSGVO-Auskunft und -Loeschung lesen sie), Artikel-Analysen und -Druckeinstellungen,
NaWaRo-Flaechen-/Kontraktblattzeilen, Raps-Bilanzen und -Zertifikate, Read-Model-Snapshots und die
systemweiten UI-Uebersetzungen (Router /api/translations, ohne Mandant). Der Tabellenkatalog
verlor sie bei jedem Lauf auf dem Pruefstand.

Das DDL ist aus den Modellen erzeugt und als Literal festgeschrieben, ``IF NOT EXISTS`` fuer Datenbanken, in denen
create_all sie schon angelegt hat. Tabellen mit ``tenant_id`` bekommen die getrennten Mandantenrichtlinien (Lesen nur im eigenen Mandanten).
Kontakte und die beiden Artikeltabellen haben keine Mandantenspalte - sie gehoeren ueber Kunde bzw. Artikel zum
Mandanten (offen im Lueckenregister).

Rueckweg: keiner - die Tabellen bestanden in gewachsenen Datenbanken schon vorher; ein Downgrade loescht nichts.
"""
from __future__ import annotations

from alembic import op

revision = "create_all_tabellen_migriert_20261227"
down_revision = "periodische_buchungen_ein_weg_20261227"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(r"""
CREATE TABLE IF NOT EXISTS public.read_model_snapshots (
    snapshot_id VARCHAR(36) NOT NULL,
    model_name VARCHAR(120) NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    payload_json TEXT NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    cursor VARCHAR(32) NOT NULL,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    schema_version INTEGER NOT NULL,
    PRIMARY KEY (snapshot_id)
);
CREATE INDEX IF NOT EXISTS ix_read_model_snapshots_cursor ON public.read_model_snapshots (cursor);
CREATE INDEX IF NOT EXISTS ix_read_model_snapshots_tenant_id ON public.read_model_snapshots (tenant_id);
CREATE INDEX IF NOT EXISTS ix_read_model_snapshots_created_at ON public.read_model_snapshots (created_at);
CREATE INDEX IF NOT EXISTS ix_read_model_snapshots_model_name ON public.read_model_snapshots (model_name);

CREATE TABLE IF NOT EXISTS public.translations (
    id UUID NOT NULL,
    translation_key VARCHAR(255) NOT NULL,
    context VARCHAR(100),
    description TEXT,
    created_at TIMESTAMP WITHOUT TIME ZONE,
    updated_at TIMESTAMP WITHOUT TIME ZONE,
    PRIMARY KEY (id)
);
CREATE INDEX IF NOT EXISTS ix_translations_context ON public.translations (context);
CREATE UNIQUE INDEX IF NOT EXISTS ix_translations_translation_key ON public.translations (translation_key);

CREATE TABLE IF NOT EXISTS public.translation_values (
    id UUID NOT NULL,
    translation_id UUID NOT NULL,
    language_code VARCHAR(5) NOT NULL,
    value TEXT NOT NULL,
    is_approved BOOLEAN,
    translated_by VARCHAR(100),
    created_at TIMESTAMP WITHOUT TIME ZONE,
    updated_at TIMESTAMP WITHOUT TIME ZONE,
    PRIMARY KEY (id),
    FOREIGN KEY(translation_id) REFERENCES public.translations (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_translation_values_language_code ON public.translation_values (language_code);
CREATE UNIQUE INDEX IF NOT EXISTS idx_translation_lang ON public.translation_values (translation_id, language_code);

CREATE TABLE IF NOT EXISTS domain_inventory.nawaro_area_sheet_rows (
    id VARCHAR NOT NULL,
    sheet_id VARCHAR NOT NULL,
    customer_name VARCHAR(255),
    name_1 VARCHAR(255),
    name_2 VARCHAR(255),
    postal_code VARCHAR(20),
    city VARCHAR(120),
    phone VARCHAR(80),
    fax VARCHAR(80),
    area_2022 DECIMAL(12, 3),
    area_2023 DECIMAL(12, 3),
    area_2024 DECIMAL(12, 3),
    area_2025 DECIMAL(12, 3),
    area_2026 DECIMAL(12, 3),
    row_order INTEGER NOT NULL,
    tenant_id VARCHAR NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    FOREIGN KEY(sheet_id) REFERENCES domain_inventory.nawaro_area_sheets (id) ON DELETE CASCADE,
    FOREIGN KEY(tenant_id) REFERENCES domain_shared.tenants (id)
);

CREATE TABLE IF NOT EXISTS domain_inventory.nawaro_contract_sheet_rows (
    id VARCHAR NOT NULL,
    sheet_id VARCHAR NOT NULL,
    contract_number VARCHAR(80),
    customer_name VARCHAR(255),
    name_1 VARCHAR(255),
    total_area DECIMAL(12, 3),
    standard_quantity DECIMAL(12, 3),
    delivery_count INTEGER,
    delivery_resource VARCHAR(120),
    quantity_b DECIMAL(12, 3),
    harvest_declaration VARCHAR(255),
    row_order INTEGER NOT NULL,
    tenant_id VARCHAR NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    FOREIGN KEY(sheet_id) REFERENCES domain_inventory.nawaro_contract_sheets (id) ON DELETE CASCADE,
    FOREIGN KEY(tenant_id) REFERENCES domain_shared.tenants (id)
);

CREATE TABLE IF NOT EXISTS domain_crm.contacts (
    id VARCHAR NOT NULL,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) NOT NULL,
    phone VARCHAR(20),
    position VARCHAR(50),
    department VARCHAR(50),
    customer_id VARCHAR NOT NULL,
    is_active BOOLEAN,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    updated_at TIMESTAMP WITH TIME ZONE,
    deleted_at TIMESTAMP WITH TIME ZONE,
    PRIMARY KEY (id),
    FOREIGN KEY(customer_id) REFERENCES domain_crm.customers (id)
);

CREATE TABLE IF NOT EXISTS domain_inventory.article_analyses (
    id VARCHAR NOT NULL,
    article_id VARCHAR NOT NULL,
    analyse_typ VARCHAR(50) NOT NULL,
    bezeichnung VARCHAR(100),
    analyse_text TEXT,
    bild_datei VARCHAR(255),
    bild_vorschau VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    updated_at TIMESTAMP WITH TIME ZONE,
    PRIMARY KEY (id),
    FOREIGN KEY(article_id) REFERENCES domain_inventory.articles (id)
);
CREATE INDEX IF NOT EXISTS ix_domain_inventory_article_analyses_article_id ON domain_inventory.article_analyses (article_id);

CREATE TABLE IF NOT EXISTS domain_inventory.article_print_settings (
    id VARCHAR NOT NULL,
    article_id VARCHAR NOT NULL,
    belegart VARCHAR(50) NOT NULL,
    drucken BOOLEAN,
    druck_statt_artikel BOOLEAN,
    druck_zusaetzlich BOOLEAN,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    updated_at TIMESTAMP WITH TIME ZONE,
    PRIMARY KEY (id),
    FOREIGN KEY(article_id) REFERENCES domain_inventory.articles (id)
);
CREATE INDEX IF NOT EXISTS ix_domain_inventory_article_print_settings_article_id ON domain_inventory.article_print_settings (article_id);

CREATE TABLE IF NOT EXISTS domain_inventory.nawaro_raps_balances (
    id VARCHAR NOT NULL,
    profile_id VARCHAR NOT NULL,
    booking_period VARCHAR(20),
    input_seed_tons DECIMAL(12, 3) NOT NULL,
    output_oil_tons DECIMAL(12, 3) NOT NULL,
    output_meal_tons DECIMAL(12, 3) NOT NULL,
    output_other_tons DECIMAL(12, 3) NOT NULL,
    allocation_oil_pct DECIMAL(5, 2),
    allocation_meal_pct DECIMAL(5, 2),
    heap_location VARCHAR(255),
    logistics_note TEXT,
    tenant_id VARCHAR NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    FOREIGN KEY(profile_id) REFERENCES domain_inventory.nawaro_raps_profiles (id) ON DELETE CASCADE,
    FOREIGN KEY(tenant_id) REFERENCES domain_shared.tenants (id)
);

CREATE TABLE IF NOT EXISTS domain_inventory.nawaro_raps_certificates (
    id VARCHAR NOT NULL,
    profile_id VARCHAR NOT NULL,
    scheme VARCHAR(80) NOT NULL,
    certificate_number VARCHAR(120) NOT NULL,
    chain_stage VARCHAR(80),
    valid_from DATE,
    valid_until DATE,
    issuer VARCHAR(120),
    status VARCHAR(40) NOT NULL,
    tenant_id VARCHAR NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    FOREIGN KEY(profile_id) REFERENCES domain_inventory.nawaro_raps_profiles (id) ON DELETE CASCADE,
    FOREIGN KEY(tenant_id) REFERENCES domain_shared.tenants (id)
);

ALTER TABLE public.read_model_snapshots ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_select ON public.read_model_snapshots;
DROP POLICY IF EXISTS tenant_isolation_insert ON public.read_model_snapshots;
DROP POLICY IF EXISTS tenant_isolation_update ON public.read_model_snapshots;
DROP POLICY IF EXISTS tenant_isolation_delete ON public.read_model_snapshots;
CREATE POLICY tenant_isolation_select ON public.read_model_snapshots FOR SELECT
    USING (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_insert ON public.read_model_snapshots FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_update ON public.read_model_snapshots FOR UPDATE
    USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_delete ON public.read_model_snapshots FOR DELETE USING (tenant_id = public.rls_current_tenant());

ALTER TABLE domain_inventory.nawaro_area_sheet_rows ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_select ON domain_inventory.nawaro_area_sheet_rows;
DROP POLICY IF EXISTS tenant_isolation_insert ON domain_inventory.nawaro_area_sheet_rows;
DROP POLICY IF EXISTS tenant_isolation_update ON domain_inventory.nawaro_area_sheet_rows;
DROP POLICY IF EXISTS tenant_isolation_delete ON domain_inventory.nawaro_area_sheet_rows;
CREATE POLICY tenant_isolation_select ON domain_inventory.nawaro_area_sheet_rows FOR SELECT
    USING (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_insert ON domain_inventory.nawaro_area_sheet_rows FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_update ON domain_inventory.nawaro_area_sheet_rows FOR UPDATE
    USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_delete ON domain_inventory.nawaro_area_sheet_rows FOR DELETE USING (tenant_id = public.rls_current_tenant());

ALTER TABLE domain_inventory.nawaro_contract_sheet_rows ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_select ON domain_inventory.nawaro_contract_sheet_rows;
DROP POLICY IF EXISTS tenant_isolation_insert ON domain_inventory.nawaro_contract_sheet_rows;
DROP POLICY IF EXISTS tenant_isolation_update ON domain_inventory.nawaro_contract_sheet_rows;
DROP POLICY IF EXISTS tenant_isolation_delete ON domain_inventory.nawaro_contract_sheet_rows;
CREATE POLICY tenant_isolation_select ON domain_inventory.nawaro_contract_sheet_rows FOR SELECT
    USING (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_insert ON domain_inventory.nawaro_contract_sheet_rows FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_update ON domain_inventory.nawaro_contract_sheet_rows FOR UPDATE
    USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_delete ON domain_inventory.nawaro_contract_sheet_rows FOR DELETE USING (tenant_id = public.rls_current_tenant());

ALTER TABLE domain_inventory.nawaro_raps_balances ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_select ON domain_inventory.nawaro_raps_balances;
DROP POLICY IF EXISTS tenant_isolation_insert ON domain_inventory.nawaro_raps_balances;
DROP POLICY IF EXISTS tenant_isolation_update ON domain_inventory.nawaro_raps_balances;
DROP POLICY IF EXISTS tenant_isolation_delete ON domain_inventory.nawaro_raps_balances;
CREATE POLICY tenant_isolation_select ON domain_inventory.nawaro_raps_balances FOR SELECT
    USING (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_insert ON domain_inventory.nawaro_raps_balances FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_update ON domain_inventory.nawaro_raps_balances FOR UPDATE
    USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_delete ON domain_inventory.nawaro_raps_balances FOR DELETE USING (tenant_id = public.rls_current_tenant());

ALTER TABLE domain_inventory.nawaro_raps_certificates ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_select ON domain_inventory.nawaro_raps_certificates;
DROP POLICY IF EXISTS tenant_isolation_insert ON domain_inventory.nawaro_raps_certificates;
DROP POLICY IF EXISTS tenant_isolation_update ON domain_inventory.nawaro_raps_certificates;
DROP POLICY IF EXISTS tenant_isolation_delete ON domain_inventory.nawaro_raps_certificates;
CREATE POLICY tenant_isolation_select ON domain_inventory.nawaro_raps_certificates FOR SELECT
    USING (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_insert ON domain_inventory.nawaro_raps_certificates FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_update ON domain_inventory.nawaro_raps_certificates FOR UPDATE
    USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_delete ON domain_inventory.nawaro_raps_certificates FOR DELETE USING (tenant_id = public.rls_current_tenant());
""")


def downgrade() -> None:
    """Absichtlich leer: Die Tabellen bestanden vorher (create_all) - ein Downgrade darf ihre Daten nicht loeschen."""
    # irreversibel: Vor dieser Migration legte init_db dieselben Tabellen per create_all an; ein Downgrade, das sie
    # loescht, vernichtete Kontakte und NaWaRo-Daten gewachsener Datenbanken. Zurueck bleibt der Stand mit Tabellen.
