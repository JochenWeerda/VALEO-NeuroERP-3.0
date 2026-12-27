"""Eine Sperre je Lager fuer jede Bestandsbuchung (LG-05, 27.12.2026).

Jeder Weg, der ins Bestandsbuch schreibt, liest vorher den Saldo (Unterdeckung pruefen, Vorher-/Nachher-Bestand).
Ohne gemeinsame Sperre lasen zwei gleichzeitige Buchungen denselben Saldo: zwei Umlagerungen aus demselben
Quelllager, oder eine Umlagerung und ein Lieferschein, bestanden beide die Pruefung und buchten den Bestand negativ.
Die Umlagerung sperrte nur ihren eigenen Beleg.

Gesperrt wird je Mandant und Lager, nicht je Artikel: eine Buchung beruehrt meist ein Lager, mehrere Positionen
desselben Lagers nehmen dieselbe Sperre erneut (in derselben Transaktion ohne Wartezeit), und die Wege, die zwei
Lager beruehren (Umlagerung, Storno eines Wareneingangs), sperren sortiert - so entsteht keine Verklemmung.
Die Sperre gilt bis zum Ende der Transaktion.
"""
from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import text
from sqlalchemy.orm import Session

_SPERRE = text("SELECT pg_advisory_xact_lock(hashtextextended(:schluessel, 0))")


def sperre_lager(db: Session, tenant_id: str, lager: Iterable[object]) -> None:
    """Sperrt die Bestandsbuchung der genannten Lager bis zum Transaktionsende, sortiert."""
    if db.get_bind().dialect.name != "postgresql":
        return  # nur PostgreSQL kennt Beratungssperren; Einheitstests auf SQLite laufen ohne Gleichzeitigkeit
    for lager_id in sorted({str(wert) for wert in lager if wert}):
        db.execute(_SPERRE, {"schluessel": f"bestand:{tenant_id}:{lager_id}"})
