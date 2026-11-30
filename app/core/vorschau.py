"""Vorschau ohne Wirkung - zentrale Garantie fuer alle schreibenden Wege (ADR-088).

Maske, CLI und Agenten fragen eine Aktion vorab mit ``_mode`` (``dryRun``, ``validate``, ``propose``) an. Bis
30.11.2026 kannte nur ein Teil der Wege diesen Modus; die uebrigen ignorierten das Feld und fuehrten aus - eine Vorschau
haette gebucht, geloescht oder beschlossen (Befund ADR-087 Schnitt 8: 128 von 342 Maskenaktionen). Statt jeden Weg
einzeln zu pruefen, gilt hier zweierlei fuer jede Anfrage mit ``_mode`` ungleich ``execute``:

1. **Schranke vor dem Fachweg** (``VorschauSchranke``): Die Anfrage erreicht nur Wege mit Vorschauvertrag - Antwort
   ``MaskActionResult`` (gemeinsame Maskenlaufzeit) oder ausdruecklich ``@vorschaufaehig``. Jeder andere Weg antwortet
   409 ``vorschau_nicht_unterstuetzt``, ohne dass sein Code laeuft; auch externe Aufrufe finden so nicht statt.
2. **Nur lesende Transaktionen** (``installiere_nur_lesen``): Jede Transaktion waehrend einer Vorschau laeuft mit
   ``transaction_read_only = on``. Auch ein Vertragsweg, der in der Vorschau doch schreibt (Fachdaten, Audit,
   Outbox), scheitert dann an der Datenbank, statt etwas zu hinterlassen. Zeilensperren (``FOR UPDATE``,
   ``FOR SHARE`` ...) verbietet PostgreSQL dort; sie entfallen in der Vorschau, denn es wird nichts geschrieben, und
   die Ausfuehrung sperrt und prueft erneut. Ein ``SKIP LOCKED`` liest in der Vorschau also auch gesperrte Zeilen.

Ausgefuehrt wird nur mit ``_mode`` ``execute`` oder ohne ``_mode``; Rechte, Zustand und Wiederholschutz prueft dann
der Fachweg erneut.
"""
from __future__ import annotations

import json
import re
from contextvars import ContextVar
from typing import Any, Callable

from sqlalchemy import event
from sqlalchemy.engine import Engine
from starlette.routing import Match

#: Der Vorschaumodus der laufenden Anfrage (``None`` = Ausfuehrung).
VORSCHAU: ContextVar[str | None] = ContextVar("valeo_vorschau", default=None)
CODE = "vorschau_nicht_unterstuetzt"
_SCHREIBEND = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_NUR_LESEN = "vorschau_nur_lesen"


def vorschau_aktiv() -> str | None:
    return VORSCHAU.get()


def vorschaufaehig(endpoint: Callable[..., Any]) -> Callable[..., Any]:
    """Markiert einen Weg, der ``_mode`` selbst auswertet und in der Vorschau nichts schreibt (Vertragstest)."""
    endpoint.__valeo_vorschaufaehig__ = True  # type: ignore[attr-defined]
    return endpoint


def hat_vorschauvertrag(route: Any) -> bool:
    from app.services.mask_action_runtime_service import MaskActionResult

    if getattr(route, "response_model", None) is MaskActionResult:
        return True
    return bool(getattr(getattr(route, "endpoint", None), "__valeo_vorschaufaehig__", False))


def _modus(body: bytes) -> str | None:
    """``_mode`` aus einem JSON-Objekt; alles andere ist keine Vorschau (der Fachweg validiert seinen Rumpf)."""
    try:
        daten = json.loads(body) if body else None
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(daten, dict) or "_mode" not in daten:
        return None
    modus = daten["_mode"]
    return None if modus == "execute" else str(modus)


class VorschauSchranke:
    """Reine ASGI-Middleware: liest den Rumpf schreibender JSON-Anfragen einmal und reicht ihn unveraendert weiter."""

    def __init__(self, app: Any, *, routen: Callable[[], list[Any]]) -> None:
        self.app = app
        self._routen = routen

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] != "http" or scope["method"] not in _SCHREIBEND:
            await self.app(scope, receive, send)
            return
        kopf = dict(scope.get("headers") or [])
        if b"json" not in kopf.get(b"content-type", b""):
            await self.app(scope, receive, send)
            return
        teile, mehr = [], True
        while mehr:
            nachricht = await receive()
            if nachricht["type"] != "http.request":  # Verbindung weg: unveraendert weiterreichen
                await self.app(scope, _wiedergabe([nachricht]), send)
                return
            teile.append(nachricht.get("body", b""))
            mehr = nachricht.get("more_body", False)
        rumpf = b"".join(teile)
        empfang = _wiedergabe([{"type": "http.request", "body": rumpf, "more_body": False}], receive)
        modus = _modus(rumpf)
        if modus is None:
            await self.app(scope, empfang, send)
            return
        route = next((r for r in self._routen() if r.matches(scope)[0] == Match.FULL), None)
        if route is None or not hat_vorschauvertrag(route):
            await _ablehnen(send, modus)
            return
        marke = VORSCHAU.set(modus)
        try:
            await self.app(scope, empfang, send)
        finally:
            VORSCHAU.reset(marke)


def _wiedergabe(nachrichten: list[dict], danach: Callable | None = None) -> Callable:
    offen = list(nachrichten)

    async def empfang() -> dict:
        if offen:
            return offen.pop(0)
        if danach is not None:
            return await danach()
        return {"type": "http.disconnect"}

    return empfang


async def _ablehnen(send: Callable, modus: str) -> None:
    inhalt = json.dumps({
        "detail": "Fuer diesen Weg gibt es keine Vorschau - nichts wurde ausgefuehrt.",
        "code": CODE, "mode": modus, "success": False,
    }).encode("utf-8")
    await send({"type": "http.response.start", "status": 409,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(inhalt)).encode())]})
    await send({"type": "http.response.body", "body": inhalt})


def installiere_schranke(app: Any) -> None:
    """Innerste Middleware - direkt nach dem Anlegen der App aufrufen (Rechtepruefung und Logging liegen aussen)."""
    app.add_middleware(VorschauSchranke, routen=lambda: app.router.routes)


# --- Datenbank: nur lesen, solange eine Vorschau laeuft ----------------------------------------------------------

_TX_CONTROL = ("SAVEPOINT", "RELEASE", "ROLLBACK", "COMMIT", "BEGIN")
_ZEILENSPERRE = re.compile(
    r"\s+FOR\s+(?:NO\s+KEY\s+UPDATE|UPDATE|KEY\s+SHARE|SHARE)"
    r"(?:\s+OF\s+[\w\".]+(?:\s*,\s*[\w\".]+)*)?(?:\s+(?:NOWAIT|SKIP\s+LOCKED))?(?=\s*(?:;|\)|$|FOR\b|LIMIT\b|OFFSET\b))",
    re.IGNORECASE)


def ohne_zeilensperre(statement: str) -> str:
    """Die Abfrage ohne ``FOR UPDATE``/``FOR SHARE``-Klauseln (in einer Nur-Lese-Transaktion verboten)."""
    if "FOR" not in statement.upper() or statement.lstrip()[:4].upper() not in ("SELE", "WITH", "(SEL"):
        return statement
    return _ZEILENSPERRE.sub("", statement)


def _nur_lesen(conn, cursor, statement, parameters, context, executemany):
    if not VORSCHAU.get():
        return statement, parameters
    if statement.lstrip()[:9].upper().startswith(_TX_CONTROL):
        return statement, parameters
    if not conn.info.get(_NUR_LESEN):
        # Einschalten geht in PostgreSQL jederzeit in der Transaktion, auch nach der Mandantenbindung.
        cursor.execute("SET transaction_read_only = on")
        conn.info[_NUR_LESEN] = True
    return ohne_zeilensperre(statement), parameters


def _vergessen(conn, *args):
    conn.info.pop(_NUR_LESEN, None)


def _vergessen_nach_savepoint(conn, cursor, statement, parameters, context, executemany):
    # Ein ROLLBACK TO SAVEPOINT setzt die Einstellung zurueck, wenn sie im Savepoint kam.
    if statement.lstrip()[:21].upper().startswith("ROLLBACK TO SAVEPOINT"):
        conn.info.pop(_NUR_LESEN, None)


def _vergessen_beim_ausleihen(dbapi_connection, connection_record, connection_proxy):
    connection_record.info.pop(_NUR_LESEN, None)


def installiere_nur_lesen(engine: Engine) -> Engine:
    if event.contains(engine, "before_cursor_execute", _nur_lesen):
        return engine
    event.listen(engine, "before_cursor_execute", _nur_lesen, retval=True)
    event.listen(engine, "after_cursor_execute", _vergessen_nach_savepoint)
    for name in ("commit", "rollback", "rollback_savepoint"):
        event.listen(engine, name, _vergessen)
    event.listen(engine, "checkout", _vergessen_beim_ausleihen)
    return engine
