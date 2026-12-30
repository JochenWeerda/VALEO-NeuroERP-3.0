"""Zeilenschutz fuer die Nutzerprofile ``domain_shared.users``: eigene Nutzer plus die technischen System-Konten.

Die Nutzerprofile standen ohne RLS (Ausnahmegrund "referenzdaten"); ``tenant_id`` war in frischen Datenbanken nullbar.
Alle Lesewege filtern bereits nach dem Mandanten (Anmeldung ``/users/me``, ``akteur.bekannter_nutzer``, Admin,
Personal, Export, Erwaehnungen); ohne RLS hing die Trennung allein an diesen Filtern.

Nutzerentscheidung 30.12.2026:

* Die Testkonten ``test-export-user`` und ``test-delete-user`` (Mandant ``'default'``, DSGVO-Export-/Loeschtests vom
  13.05.2026, nie angemeldet, ohne Keycloak-Kennung) werden geloescht, nicht einem Mandanten zugeordnet. Verweist doch
  noch ein Fremdschluessel auf sie, haelt die Migration an.
* Die beiden technischen System-Konten bleiben unter Mandant ``'system'``: ``00000000-…-0001`` (Benutzername
  ``system``, von ``audit_logs`` referenziert) und ``system`` (``system-ohne-benutzerkennung``, angelegt in
  ``verkauf_fehlende_spalten_20260929`` fuer ``created_by`` des Druckpfads). Zusammenlegen wuerde Pruefprotokolle
  umschreiben.

Form ``getrennt_system`` wie beim Kontenplan: SELECT eigene und ``'system'``-Zeilen (damit "erstellt von System"
anzeigbar bleibt), INSERT/UPDATE/DELETE nur eigene. Kein Mandant kann ein System-Konto aendern oder einen Nutzer auf
``'system'`` setzen. Begruendung in docs/admin/rls-exceptions.json -> system_lesbar.

``tenant_id`` wird NOT NULL mit der Vorgabe aus dem Kontext. Ein weiterer Nutzer ohne Mandant oder mit Platzhalter
('', 'default', 'legacy-unassigned') haelt die Migration an.
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "rls_shared_users_20261230"
down_revision = "rls_tour_positionen_20261230"
branch_labels = None
depends_on = None

# destruktiv: DELETE nur der zwei benannten Testkonten (Nutzerentscheidung 30.12.2026), vorher Pruefung aller
# Fremdschluessel auf domain_shared.users - ein Verweis haelt die Migration an. SET NOT NULL auf tenant_id erst, wenn
# kein Nutzer ohne Mandanten mehr da ist. Der Downgrade legt die Testkonten nicht wieder an; sie waren Testreste.

TESTKONTEN = ("test-export-user", "test-delete-user")
TABELLE = "domain_shared.users"


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def _verweise(bind) -> list[str]:
    fks = bind.execute(sa.text(
        "SELECT conrelid::regclass::text, a.attname FROM pg_constraint k "
        "JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = k.conkey[1] "
        "WHERE k.contype = 'f' AND k.confrelid = 'domain_shared.users'::regclass AND array_length(k.conkey, 1) = 1"
    )).all()
    treffer = []
    for tabelle, spalte in fks:
        anzahl = bind.execute(sa.text(
            f'SELECT count(*) FROM {tabelle} WHERE "{spalte}"::text = ANY(:ids)'  # nosec B608  # reviewed-safe: Namen aus pg_catalog
        ), {"ids": list(TESTKONTEN)}).scalar()
        if anzahl:
            treffer.append(f"{tabelle}.{spalte}: {anzahl}")
    return treffer


def upgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, TABELLE):
        return

    op.execute("LOCK TABLE domain_shared.users IN SHARE ROW EXCLUSIVE MODE")
    verweise = _verweise(bind)
    if verweise:
        raise RuntimeError(f"{TABELLE}: Testkonten werden noch referenziert ({', '.join(verweise)}); nicht loeschen")
    bind.execute(sa.text(
        "DELETE FROM domain_shared.users WHERE id = ANY(:ids) AND tenant_id = 'default'"
    ), {"ids": list(TESTKONTEN)})

    offen = bind.execute(sa.text(
        "SELECT count(*) FROM domain_shared.users "
        "WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'legacy-unassigned')"
    )).scalar()
    if offen:
        raise RuntimeError(
            f"{TABELLE}: {offen} Nutzer ohne eindeutigen Mandanten; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )
    op.execute("ALTER TABLE domain_shared.users ALTER COLUMN tenant_id SET NOT NULL")
    op.execute("ALTER TABLE domain_shared.users ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    op.execute("ALTER TABLE domain_shared.users ENABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_shared.users")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_shared.users")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_shared.users")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_shared.users")
    op.execute(
        "CREATE POLICY tenant_isolation_select ON domain_shared.users FOR SELECT "
        "USING (tenant_id = public.rls_current_tenant() "
        "OR (tenant_id = 'system' AND public.rls_current_tenant() IS NOT NULL))"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_insert ON domain_shared.users FOR INSERT "
        "WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_update ON domain_shared.users FOR UPDATE "
        "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_delete ON domain_shared.users FOR DELETE "
        "USING (tenant_id = public.rls_current_tenant())"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, TABELLE):
        return
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_shared.users")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_shared.users")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_shared.users")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_shared.users")
    op.execute("ALTER TABLE domain_shared.users DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE domain_shared.users ALTER COLUMN tenant_id DROP DEFAULT")
    op.execute("ALTER TABLE domain_shared.users ALTER COLUMN tenant_id DROP NOT NULL")
