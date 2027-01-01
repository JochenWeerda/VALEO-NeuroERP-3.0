"""Einheit des durchschnittlichen KV-Zusatzbeitrags: Satz statt EUR/Jahr.

Die Startwerte aus ``lohn_parameter_tabelle_20270101`` leiteten die Einheit aus dem Schluesselnamen ab und erkannten
``kv_additional_rate_avg`` nicht als Satz. In die Rechnung geht die Einheit nicht ein; die Pflegemaske zeigt sie an,
und neue Werte uebernehmen sie vom letzten Wert desselben Schluessels.

Freigegebene Zeilen sind unveraenderlich (Trigger ``lohn_parameter_aenderung``) - die Korrektur aendert sie nicht,
sondern loest sie ab: je betroffener, noch nicht abgeloester Zeile eine Nachfolgerin mit gleichem Wert, gleicher
Gueltigkeit, Herkunft und Fundstelle, Einheit ``Satz`` und ``ersetzt_id`` auf die alte Zeile. Der Rueckbau loescht
nichts (die Tabelle laesst kein Loeschen zu) und ist darum leer.
"""
from __future__ import annotations

from alembic import op

revision = "lohn_parameter_einheit_20270101"
down_revision = "rls_schluessel_ics_token_20270101"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO domain_hr.lohn_parameter
            (schluessel, block, wert, einheit, gueltig_ab, gueltig_bis, anwendbar_ab_periode, veroeffentlicht_am,
             rueckrechnung_grundlage, status, szenario, quelle_fundstelle, quelle_url, quelle_abgerufen_am, ersetzt_id,
             erfasst_von, freigegeben_von, freigegeben_am)
        SELECT p.schluessel, p.block, p.wert, 'Satz', p.gueltig_ab, p.gueltig_bis, p.anwendbar_ab_periode,
               p.veroeffentlicht_am, p.rueckrechnung_grundlage, p.status, p.szenario, p.quelle_fundstelle, p.quelle_url,
               p.quelle_abgerufen_am, p.id,
               'migration lohn_parameter_einheit_20270101',
               'Korrektur der Einheit (Satz statt EUR/Jahr), Wert unveraendert (Stand 01.01.2027)', now()
          FROM domain_hr.lohn_parameter p
         WHERE p.schluessel = 'kv_additional_rate_avg' AND p.einheit <> 'Satz'
           AND p.freigegeben_von IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM domain_hr.lohn_parameter n WHERE n.ersetzt_id = p.id)
    """)


def downgrade() -> None:
    # irreversibel: Lohnparameter werden nie geloescht (Trigger lohn_parameter_aenderung); die Nachfolgerinnen
    # bleiben, Wert und Gueltigkeit sind dieselben wie bei den abgeloesten Zeilen. Ein erneutes upgrade() ist leer.
    pass
