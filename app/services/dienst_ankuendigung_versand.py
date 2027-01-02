"""Dienstankuendigungen per Mail an die Lohnzustaendigen und den Steuerberater eines Mandanten (02.01.2027).

Der Mandant pflegt seine Empfaenger (``domain_shared.dienst_ankuendigung_empfaenger``, RLS). Die Zeitplaner-Aufgabe
``dienst-ankuendigungen-versand`` schickt jedem aktiven Empfaenger eine Sammelmail mit den Ankuendigungen, die er
noch nicht erhalten hat: alle seit seiner Anlage und zusaetzlich die, die der Mandant noch nicht zur Kenntnis
genommen hat (ein neu eingetragener Lohnbuchhalter erfaehrt so, was offen ist).

Jeder Versuch ist ein Nachweis (``dienst_ankuendigung_versand``): versendet mit Message-ID - erst nachdem der
Mailserver angenommen hat - oder fehlgeschlagen mit Grund. Nach ``MAX_VERSUCHE`` Fehlschlaegen bleibt eine
Ankuendigung fuer diesen Empfaenger liegen; das Protokoll zeigt es.

Gesendet wird ueber ``sende_mail`` mit der Verwendung ``allgemein`` als Systemabsender ohne Rollen: nur aus einem
Postfach ohne Freigabebeschraenkung oder dem Plattformkonto.
"""
from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

MAX_VERSUCHE = 5
FUNKTIONEN = ("lohn", "steuerberater")
SYSTEM_ABSENDER = {"sub": "system:dienst-ankuendigungen", "roles": []}

_EMPFAENGER = """
    SELECT id::text AS id, email, name, funktion, aktiv, angelegt_von, angelegt_am, beendet_von, beendet_am
      FROM domain_shared.dienst_ankuendigung_empfaenger
     WHERE tenant_id = :t
"""
_EMPFAENGER_LISTE = _EMPFAENGER + " ORDER BY aktiv DESC, funktion, lower(email)"
_EMPFAENGER_AKTIV = _EMPFAENGER + " AND aktiv ORDER BY funktion, lower(email)"
_EMPFAENGER_EINER = _EMPFAENGER + " AND id = CAST(:i AS uuid)"
# Unmittelbar vor dem Versand: noch aktiv? Die Zeilensperre haelt ein gleichzeitiges Beenden an, bis der Versuch
# protokolliert und committet ist - beendet ist beendet, bevor oder nachdem gesendet wurde, nie dazwischen.
_EMPFAENGER_NOCH_AKTIV = _EMPFAENGER + " AND id = CAST(:i AS uuid) AND aktiv FOR UPDATE"

_FAELLIG = """
    SELECT a.id::text AS id, a.titel, a.text, a.rueckwirkend
      FROM domain_shared.dienst_ankuendigungen a
      LEFT JOIN domain_shared.dienst_ankuendigung_kenntnisnahmen k
        ON k.ankuendigung_id = a.id AND k.tenant_id = :t
     WHERE (a.veroeffentlicht_am >= :seit OR k.id IS NULL)
       AND NOT EXISTS (SELECT 1 FROM domain_shared.dienst_ankuendigung_versand v
                        WHERE v.tenant_id = :t AND v.empfaenger_id = CAST(:e AS uuid)
                          AND v.ankuendigung_id = a.id AND v.status = 'versendet')
       AND (SELECT count(*) FROM domain_shared.dienst_ankuendigung_versand v
             WHERE v.tenant_id = :t AND v.empfaenger_id = CAST(:e AS uuid)
               AND v.ankuendigung_id = a.id AND v.status = 'fehlgeschlagen') < :max
     ORDER BY a.veroeffentlicht_am, a.titel
"""

_PROTOKOLL = """
    SELECT v.id::text AS id, v.versucht_am, v.status, v.message_id, v.fehler,
           e.email, e.funktion, a.titel
      FROM domain_shared.dienst_ankuendigung_versand v
      JOIN domain_shared.dienst_ankuendigung_empfaenger e ON e.id = v.empfaenger_id
      JOIN domain_shared.dienst_ankuendigungen a ON a.id = v.ankuendigung_id
     WHERE v.tenant_id = :t
     ORDER BY v.versucht_am DESC, e.email, a.titel
     LIMIT :limit
"""


class EmpfaengerUngueltig(ValueError):
    pass


class EmpfaengerNichtGefunden(LookupError):
    pass


def empfaenger_liste(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute(text(_EMPFAENGER_LISTE), {"t": tenant_id}).mappings()]


def empfaenger_anlegen(db: Session, tenant_id: str, *, email: str, funktion: str, name: str | None,
                       angelegt_von: str) -> dict[str, Any]:
    adresse = (email or "").strip()
    if funktion not in FUNKTIONEN:
        raise EmpfaengerUngueltig(f"Funktion {funktion!r}: erlaubt sind {', '.join(FUNKTIONEN)}")
    if "@" not in adresse or "." not in adresse.rsplit("@", 1)[-1] or any(z.isspace() for z in adresse):
        raise EmpfaengerUngueltig(f"Keine gueltige E-Mail-Adresse: {adresse!r}")
    try:
        with db.begin_nested():
            neu = db.execute(text("""
                INSERT INTO domain_shared.dienst_ankuendigung_empfaenger (tenant_id, email, name, funktion, angelegt_von)
                VALUES (:t, :email, :name, :funktion, :von)
                RETURNING id::text
            """), {"t": tenant_id, "email": adresse, "name": (name or "").strip() or None, "funktion": funktion,
                   "von": angelegt_von}).scalar_one()
    except IntegrityError as fehler:
        raise EmpfaengerUngueltig(f"{adresse} ist bereits als aktiver Empfaenger eingetragen") from fehler
    return dict(db.execute(text(_EMPFAENGER_EINER), {"t": tenant_id, "i": neu}).mappings().one())


def empfaenger_beenden(db: Session, tenant_id: str, empfaenger_id: str, beendet_von: str) -> dict[str, Any]:
    """Beendet einen Empfaenger; er bleibt mit seinen Versandnachweisen erhalten. Zweites Beenden aendert nichts."""
    if db.execute(text(_EMPFAENGER_EINER), {"t": tenant_id, "i": empfaenger_id}).first() is None:
        raise EmpfaengerNichtGefunden(empfaenger_id)
    db.execute(text("""
        UPDATE domain_shared.dienst_ankuendigung_empfaenger
           SET aktiv = false, beendet_von = :von, beendet_am = now()
         WHERE tenant_id = :t AND id = CAST(:i AS uuid) AND aktiv
    """), {"t": tenant_id, "i": empfaenger_id, "von": beendet_von})
    return dict(db.execute(text(_EMPFAENGER_EINER), {"t": tenant_id, "i": empfaenger_id}).mappings().one())


def protokoll(db: Session, tenant_id: str, *, limit: int = 200) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute(text(_PROTOKOLL), {"t": tenant_id, "limit": limit}).mappings()]


def _grund(exc: Exception) -> str:
    """Fehlergrund fuer Nachweis und Protokoll ohne Inhalte der Ausnahme.

    Meldungen von Mailserver und Postfachpruefung koennen Adressen, Serverantworten oder Zugangsdetails enthalten;
    Nachweis und Maske sehen nur die Art des Fehlers (und einen SMTP-Statuscode).
    """
    import smtplib

    from app.services.mail_versand import MailVersandNichtEingerichtet, MailVersandVerweigert

    if isinstance(exc, MailVersandNichtEingerichtet):
        return "Kein Mailkonto eingerichtet (Postfach des Mandanten oder Plattformkonto)"
    if isinstance(exc, MailVersandVerweigert):
        return "Kein Postfach ohne Freigabebeschraenkung fuer den Systemversand"
    ursache = exc.__cause__ or exc
    if isinstance(ursache, smtplib.SMTPResponseException):
        return f"Mailserver hat abgelehnt (SMTP {ursache.smtp_code})"
    if isinstance(ursache, smtplib.SMTPRecipientsRefused):
        return "Mailserver hat den Empfaenger abgelehnt"
    if isinstance(ursache, (OSError, smtplib.SMTPServerDisconnected)):
        return "Mailserver nicht erreichbar"
    return f"Versand gescheitert ({type(exc).__name__})"


def _mail(empfaenger: dict[str, Any], mandant: str, faellig: list[dict[str, Any]]) -> tuple[str, str]:
    anzahl = len(faellig)
    betreff = (f"VALEO {mandant}: {anzahl} geänderte{'r' if anzahl == 1 else ''} Lohnparameter")
    zeilen = [f"Guten Tag{' ' + empfaenger['name'] if empfaenger.get('name') else ''},", "",
              f"für {mandant} gelten folgende Änderungen der Lohn- und Sozialversicherungsparameter:", ""]
    for a in faellig:
        zeilen += [f"- {a['titel']}", f"  {a['text']}", ""]
    if empfaenger["funktion"] == "lohn":
        zeilen.append("Bitte in VALEO unter Personal > Dienstankündigungen zur Kenntnis nehmen. Bis dahin bleibt "
                      "die Übergabe des betroffenen Abrechnungsmonats an den Steuerberater gesperrt.")
    else:
        zeilen.append("Zur Information für die Lohnauswertung. Bei rückwirkenden Änderungen sind die genannten "
                      "Abrechnungsmonate neu zu rechnen.")
    if any(a["rueckwirkend"] for a in faellig):
        zeilen += ["", "Mindestens eine Änderung wirkt rückwirkend."]
    zeilen += ["", "Diese Nachricht wurde von VALEO automatisch versandt."]
    return betreff, "\n".join(zeilen)


def _protokollieren(db: Session, tenant_id: str, empfaenger_id: str, faellig: list[dict[str, Any]], *,
                    message_id: str | None, fehler: str | None) -> None:
    for a in faellig:
        db.execute(text("""
            INSERT INTO domain_shared.dienst_ankuendigung_versand
                (tenant_id, empfaenger_id, ankuendigung_id, status, message_id, fehler)
            VALUES (:t, CAST(:e AS uuid), CAST(:a AS uuid), :status, :mid, :fehler)
        """), {"t": tenant_id, "e": empfaenger_id, "a": a["id"],
               "status": "versendet" if message_id else "fehlgeschlagen", "mid": message_id,
               "fehler": None if message_id else (fehler or "Versand gescheitert")[:500]})


def versende_mandant(db: Session, tenant_id: str) -> dict[str, int]:
    """Eine Sammelmail je aktivem Empfaenger mit faelligen Ankuendigungen; jeder Empfaenger wird einzeln committet."""
    from app.services.mail_versand import sende_mail

    mandant = db.execute(text("SELECT coalesce(name, id) FROM domain_shared.tenants WHERE id = :t"),
                         {"t": tenant_id}).scalar() or tenant_id
    ergebnis = {"versendet": 0, "fehlgeschlagen": 0}
    # Nur die Kennungen vorab; ob ein Empfaenger noch aktiv ist, entscheidet die gesperrte Zeile direkt vor dem Versand.
    kennungen = [r["id"] for r in db.execute(text(_EMPFAENGER_AKTIV), {"t": tenant_id}).mappings()]
    for kennung in kennungen:
        zeile = db.execute(text(_EMPFAENGER_NOCH_AKTIV), {"t": tenant_id, "i": kennung}).mappings().first()
        if zeile is None:
            db.rollback()  # inzwischen beendet: nichts senden, Sperre loesen
            continue
        empfaenger = dict(zeile)
        faellig = [dict(r) for r in db.execute(text(_FAELLIG), {
            "t": tenant_id, "e": empfaenger["id"], "seit": empfaenger["angelegt_am"], "max": MAX_VERSUCHE,
        }).mappings()]
        if not faellig:
            db.rollback()
            continue
        betreff, inhalt = _mail(empfaenger, str(mandant), faellig)
        try:
            message_id = sende_mail(empfaenger["email"], betreff, inhalt, db=db, tenant_id=tenant_id,
                                    verwendung="allgemein", nutzer=SYSTEM_ABSENDER)
            fehler = None
        except Exception as exc:  # jeder Versandfehler wird Nachweis; der naechste Empfaenger kommt trotzdem dran
            message_id, fehler = None, _grund(exc)
            logger.warning("Dienstankuendigung an Empfaenger %s (Mandant %s) nicht zugestellt: %s",
                           empfaenger["id"], tenant_id, fehler)
        # Mindestens einmal: scheitert das Protokollieren nach angenommener Mail, gilt die Ankuendigung als nicht
        # zugestellt und geht im naechsten Lauf erneut hinaus. Eine doppelte Mitteilung wiegt leichter als eine
        # fehlende Pflichtinformation an Lohnbuchhaltung oder Steuerberater.
        _protokollieren(db, tenant_id, empfaenger["id"], faellig, message_id=message_id, fehler=fehler)
        db.commit()
        ergebnis["versendet" if message_id else "fehlgeschlagen"] += 1
    return ergebnis


def execute_dienst_ankuendigungen_versand() -> dict[str, Any]:
    """Zeitplaner-Aufgabe: je aktivem Mandant in seinem ``tenant_scope``."""
    from app.core.database import SessionLocal
    from app.core.tenant_context import tenant_scope
    from app.core.tenant_registry import active_tenant_ids

    db = SessionLocal()
    summe = {"versendet": 0, "fehlgeschlagen": 0, "mandanten_fehler": 0}
    try:
        for tenant_id in active_tenant_ids(db):
            with tenant_scope(tenant_id, "dienst-ankuendigungen-versand"):
                try:
                    teil = versende_mandant(db, tenant_id)
                except Exception as exc:  # ein Mandant darf die anderen nicht aufhalten
                    db.rollback()
                    summe["mandanten_fehler"] += 1
                    logger.error("Dienstankuendigungen-Versand Mandant %s: %s", tenant_id, exc)
                    continue
                summe["versendet"] += teil["versendet"]
                summe["fehlgeschlagen"] += teil["fehlgeschlagen"]
        return {"success": summe["mandanten_fehler"] == 0, **summe}
    finally:
        db.close()
