"""Standardrollen umbenennen: gespeicherte Rollen aus #331 auf die Systemfunktionen aus #332 (10.12.2026).

#331 speicherte Rollen mit Bereichspraefix (``ernte.fracht``), #332 fuehrt sie als Systemfunktion (``fracht``). Ohne
Uebernahme faende die Freigabe der Ernteannahme den zugeordneten Artikel nicht mehr. Umbenannt werden nur fachlich
gleiche Rollen; nur die Rolle aendert sich, Nummer, Name und alles andere am Artikel bleiben.

Konflikte: Traegt beim Mandanten schon ein lebender Artikel die neue Rolle, bleibt der alte Artikel unveraendert
(die vorhandene Zuordnung gewinnt, nichts wird ueberschrieben). Rollen ohne Gegenstueck (Pfand, Lohnarbeiten, freie
Positionen, Vorratsschutz, Beizen, Saatgutaufbereitung, Lohnmischung) bleiben stehen; keine Fachlogik liest sie.
"""
from alembic import op

revision = "standardrollen_umbenennen_20261210"
down_revision = "standardartikel_rolle_20261210"
branch_labels = None
depends_on = None

UMBENENNUNG = {
    "ernte.trocknung": "trocknung",
    "ernte.lagergeld": "lagergeld",
    "ernte.fracht": "fracht",
    "ernte.wiegen": "verwiegung",
    "ernte.analyse": "labor",
    "lager.reinigung": "reinigung",
    "lager.umschlag": "umschlag",
}

# Je Paar: nur wenn beim Mandanten kein lebender Artikel die Zielrolle traegt. Geloeschte Artikel (deleted_at)
# zaehlen fuer den eindeutigen Index nicht und werden mit umbenannt, damit ihr Verlauf lesbar bleibt.
_SQL = """
    UPDATE domain_inventory.articles a SET standardrolle = :neu
     WHERE a.standardrolle = :alt
       AND (a.deleted_at IS NOT NULL OR NOT EXISTS (
            SELECT 1 FROM domain_inventory.articles b
             WHERE b.tenant_id = a.tenant_id AND b.standardrolle = :neu AND b.deleted_at IS NULL))
"""


def benenne_um(bind, paare: dict[str, str]) -> int:
    from sqlalchemy import text

    return sum(bind.execute(text(_SQL), {"alt": alt, "neu": neu}).rowcount for alt, neu in paare.items())


def upgrade() -> None:
    benenne_um(op.get_bind(), UMBENENNUNG)


def downgrade() -> None:
    benenne_um(op.get_bind(), {neu: alt for alt, neu in UMBENENNUNG.items()})
