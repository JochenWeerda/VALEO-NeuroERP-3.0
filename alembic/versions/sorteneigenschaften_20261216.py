"""Sorteneigenschaften als Katalogeintraege (ADR artikelvarianten-katalogquellen-20261215, Punkte 24, 27; K4c).

Neuer Eintragstyp ``sorteneigenschaft`` fuer Katalogeintraege und Katalogdateien: agronomische Noten und
Empfehlungen je Sorte (Beschreibende Sortenliste des Bundessortenamts, Landessortenversuche). Die Quellen
``bsa_sorten`` und ``lwk_sortenempfehlung`` bekommen die Fundstellen der PDF-Downloads; ihr Rechtestatus bleibt, wie
er ist - freigeschaltet wird erst nach dokumentierter Rechteklaerung.

Revision ID: sorteneigenschaften_20261216
Revises: sorte_referenz_20261216
"""
from __future__ import annotations

from alembic import op

revision = "sorteneigenschaften_20261216"
down_revision = "sorte_referenz_20261216"
branch_labels = None
depends_on = None

_ALT = "('psm_mittel', 'sorte', 'produkt', 'preis')"
_NEU = "('psm_mittel', 'sorte', 'produkt', 'preis', 'sorteneigenschaft')"


def _typen(werte: str) -> str:
    return f"""
        ALTER TABLE domain_shared.katalog_eintraege DROP CONSTRAINT ck_katalog_eintraege_typ,
            ADD CONSTRAINT ck_katalog_eintraege_typ CHECK (eintragstyp IN {werte});
        ALTER TABLE domain_shared.katalog_dateiquellen DROP CONSTRAINT ck_dateiquellen_typ,
            ADD CONSTRAINT ck_dateiquellen_typ CHECK (eintragstyp IN {werte});
    """


def upgrade() -> None:
    op.execute(_typen(_NEU) + """
        UPDATE domain_shared.katalog_quellen SET zugriffsart = 'datei',
            fundstelle = 'https://www.bundessortenamt.de/bsa/sorten/beschreibende-sortenlisten/download-bsl-im-pdf-format'
        WHERE schluessel = 'bsa_sorten';
        UPDATE domain_shared.katalog_quellen SET zugriffsart = 'datei',
            fundstelle = 'https://www.lwk-niedersachsen.de/lwk/thema/1051_Landessortenversuche'
        WHERE schluessel = 'lwk_sortenempfehlung';
    """)


def downgrade() -> None:
    # destruktiv: Sorteneigenschaften entfallen.
    op.execute("""
        DELETE FROM domain_shared.katalog_eintraege WHERE eintragstyp = 'sorteneigenschaft';
        DELETE FROM domain_shared.katalog_dateiquellen WHERE eintragstyp = 'sorteneigenschaft';
        UPDATE domain_shared.katalog_quellen SET
            fundstelle = 'https://www.bundessortenamt.de/bsa/sorten/beschreibende-sortenlisten'
        WHERE schluessel = 'bsa_sorten';
        UPDATE domain_shared.katalog_quellen SET zugriffsart = 'web', fundstelle = 'https://www.landwirtschaftskammer.de/lsv/'
        WHERE schluessel = 'lwk_sortenempfehlung';
    """ + _typen(_ALT))
