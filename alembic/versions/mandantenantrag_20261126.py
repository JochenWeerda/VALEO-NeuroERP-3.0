"""Mandantenantrag - Selbstanlage mit Freigabe durch eine Person (M8, 26.11.2026).

Revision ID: mandantenantrag_20261126
Revises: self_billing_m3_konsolidierung_20261127

Ein Interessent beantragt seinen Mandanten selbst; angelegt wird er erst, wenn eine Person mit Plattformrecht
freigibt - nie der Antragsteller, nie ein technisches Konto. Die Tabelle ist global (Klasse D): der Mandant existiert
zum Zeitpunkt des Antrags noch nicht. Gespeichert wird nur, was die Anlage braucht (Datenminimierung, Art. 5 DSGVO).
Prueflogik: ``app/services/mandantenantrag.py``; die Datenbank sichert die Funktionstrennung zusaetzlich.
"""
from __future__ import annotations

from alembic import op

revision = "mandantenantrag_20261126"
down_revision = "self_billing_m3_konsolidierung_20261127"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_shared.mandantenantraege (
            id text PRIMARY KEY,
            firmenname text NOT NULL CHECK (length(btrim(firmenname)) >= 2),
            domain text NOT NULL CHECK (domain ~ '^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*$'),
            kontakt_email text NOT NULL CHECK (position('@' IN kontakt_email) > 1),
            status text NOT NULL DEFAULT 'beantragt' CHECK (status IN ('beantragt', 'angelegt', 'abgelehnt')),
            beantragt_von text NOT NULL,
            beantragt_am timestamptz NOT NULL DEFAULT now(),
            entschieden_von text,
            entschieden_am timestamptz,
            grund text,
            angelegter_mandant text REFERENCES domain_shared.tenants (id),
            CONSTRAINT ck_mandantenantrag_vier_augen CHECK (entschieden_von IS NULL OR entschieden_von <> beantragt_von)
        )
    """)
    op.execute("CREATE UNIQUE INDEX ux_mandantenantraege_offene_domain ON domain_shared.mandantenantraege (domain) "
               "WHERE status = 'beantragt'")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_shared.mandantenantraege")
