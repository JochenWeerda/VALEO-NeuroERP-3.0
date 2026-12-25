"""Eine Rezeptur ist erst produzierbar, wenn ihre Anteile ein Ganzes ergeben (Abnahme PM-01/PM-04, 25.12.2026).

Die Produktion bucht je Komponente ``Menge x Anteil`` ab (``produktion_mischfutter.create_produktionsauftrag``).
Ergeben die Anteile nicht 1, wird mehr oder weniger Rohstoff verbraucht als Mischfutter entsteht. L3 zeigt dazu
die Summe der Rezeptur und die Differenzmenge; hier sperren Speichern und Auftrag.
"""
from __future__ import annotations

from datetime import date
from typing import Iterable, Optional

from app.core.business_time import business_today

#: Zulaessige Abweichung der Anteilsumme von 1 (0,1 Prozentpunkte - Rundung bei Prozentangaben mit drei Stellen).
TOLERANZ = 0.001


def anteilsumme(anteile: Iterable[float]) -> float:
    return round(sum(float(a) for a in anteile), 6)


def summenfehler(anteile: Iterable[float]) -> Optional[str]:
    """Meldung, wenn die Anteile nicht 1 ergeben; leer (None), wenn keine Komponenten da sind oder die Summe passt."""
    liste = [float(a) for a in anteile]
    if not liste:
        return None
    summe = anteilsumme(liste)
    if abs(summe - 1.0) > TOLERANZ + 1e-9:
        return (
            f"Summe der Rezepturanteile ist {summe * 100:.3f} % statt 100 % "
            f"(Differenz {(summe - 1.0) * 100:+.3f} Prozentpunkte)"
        )
    return None


def hinderungsgruende(rezept, stichtag: Optional[date] = None) -> list[str]:
    """Gruende, aus denen ein gespeichertes Rezept nicht produziert werden darf (leer = produzierbar)."""
    stichtag = stichtag or business_today()
    gruende: list[str] = []
    if rezept.aktiv is False:
        gruende.append("Rezept ist nicht aktiv")
    if rezept.gueltig_ab and stichtag < rezept.gueltig_ab:
        gruende.append(f"Rezept gilt erst ab {rezept.gueltig_ab.isoformat()}")
    if rezept.gueltig_bis and stichtag > rezept.gueltig_bis:
        gruende.append(f"Rezept galt nur bis {rezept.gueltig_bis.isoformat()}")
    komponenten = list(rezept.komponenten or [])
    if not komponenten:
        gruende.append("Rezept hat keine Komponenten")
    fehler = summenfehler(k.anteil for k in komponenten)
    if fehler:
        gruende.append(fehler)
    return gruende
