"""Elektronischer Beleg der Kasse (ADR-FIN-CASH-001, BON-02; Paragraf 6 Satz 2 KassenSichV).

Der Beleg geht nur mit Zustimmung des Empfaengers per Mail hinaus. Die Zustimmung erfasst die Kasse ausdruecklich;
ohne sie wird nicht versandt. Inhalt sind dieselben Druckdaten wie auf dem Papierbon (``KassenVerkauf.beleg``), auch
der Vermerk TESTBELEG. Versandt wird ueber den einen Mailweg des Systems (``mail_versand.sende_mail``, Verwendung
``verkauf``); festgehalten wird der Versand erst, wenn der Mailserver die Nachricht angenommen hat. Ein E-Beleg ist
wie ein Nachdruck: er bucht nichts und signiert nicht neu.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import text

from app.core.exceptions import ValidationFailedError
from app.services.mail_versand import sende_mail

_SQL_NEU = text("""
    INSERT INTO domain_pos.pos_ebelege
        (id, tenant_id, bon_id, belegnummer, empfaenger, zustimmung_am, zustimmung_erfasst_von, message_id)
    VALUES (:id, :t, :bon, :nummer, :an, :zustimmung, :von, :mid)
""")
_SQL_LISTE = text("""
    SELECT empfaenger, zustimmung_am, zustimmung_erfasst_von, versendet_am
    FROM domain_pos.pos_ebelege WHERE tenant_id = :t AND bon_id = :bon ORDER BY versendet_am
""")


def _eur(wert: Any) -> str:
    return f"{Decimal(str(wert)):.2f}".replace(".", ",") + " EUR"


def belegtext(b: dict[str, Any]) -> str:
    """Klartext des Bons mit den Pflichtangaben nach Paragraf 6 KassenSichV."""
    v, tse = b["verkaeufer"], b.get("tse") or {}
    zeilen: list[str] = []
    if tse.get("simuliert") or tse.get("umgebung") in ("MOCK", "TEST"):
        zeilen += ["TESTBELEG - kein Kassenbeleg", ""]
    zeilen += [v["name"], " ".join(x for x in (v.get("strasse"),) if x),
               " ".join(x for x in (v.get("plz"), v.get("ort")) if x)]
    if v.get("steuernummer"):
        zeilen.append(f"Steuernummer {v['steuernummer']}")
    if v.get("ust_id"):
        zeilen.append(f"USt-IdNr. {v['ust_id']}")
    zeilen += ["", f"Beleg {b['nummer']}", ""]
    for p in b.get("positionen") or []:
        menge = f"{Decimal(str(p['menge'])).normalize():f}".replace(".", ",")
        art = p.get("bezeichnung") or p.get("artikelnummer")
        zeilen.append(f"{menge} {p.get('einheit') or ''} {art}".replace("  ", " ") + f"  {_eur(p['gesamt_brutto'])}")
    zeilen += ["", f"Summe  {_eur(b['gesamt'])}"]
    for s in b.get("steuern") or []:
        satz = f"{Decimal(str(s['steuersatz'])).normalize():f}".replace(".", ",")
        zeilen.append(f"USt {satz} %: netto {_eur(s['netto'])}, Steuer {_eur(s['steuer'])}")
    for z in b.get("zahlungen") or []:
        zeilen.append(f"{z['art']}: {_eur(z['betrag'])}")
    zeilen.append("")
    if tse.get("ausfall"):
        zeilen.append("TSE ausgefallen - Vorgang ohne Signatur")
    zeilen += [f"TSE-Transaktion {tse.get('transaktionsnummer') or '-'}",
               f"Beginn {tse.get('beginn') or '-'}", f"Ende {tse.get('ende') or '-'}",
               f"Seriennummer TSE {tse.get('seriennummer') or '-'}",
               f"Signaturzaehler {tse.get('signaturzaehler') if tse.get('signaturzaehler') is not None else '-'}",
               f"Signatur {tse.get('signatur') or '-'}"]
    return "\n".join(z.rstrip() for z in zeilen) + "\n"


def ebeleg_senden(kasse: Any, bon_id: str, empfaenger: str, *, zustimmung: bool,
                  nutzer: Optional[dict] = None) -> dict[str, Any]:
    """Bezahlten Bon mit Zustimmung des Empfaengers per Mail senden und den Versand festhalten."""
    if not zustimmung:
        raise ValidationFailedError("Der elektronische Beleg braucht die Zustimmung des Empfängers.")
    an = (empfaenger or "").strip()
    if "@" not in an[1:] or any(c.isspace() for c in an):
        raise ValidationFailedError("Bitte eine gültige E-Mail-Adresse angeben.")
    zustimmung_am = datetime.now(timezone.utc)
    b = kasse.beleg(bon_id)  # nur bezahlte Bons; wirft sonst ConflictError
    message_id = sende_mail(an, f"Ihr Beleg {b['nummer']} - {b['verkaeufer']['name']}", belegtext(b),
                            db=kasse.db, tenant_id=kasse.tenant_id, verwendung="verkauf", nutzer=nutzer)
    kasse.db.execute(_SQL_NEU, {"id": str(uuid4()), "t": kasse.tenant_id, "bon": bon_id, "nummer": b["nummer"],
                                "an": an, "zustimmung": zustimmung_am, "von": kasse.akteur, "mid": message_id})
    kasse.db.commit()
    return {"bon_id": bon_id, "belegnummer": b["nummer"], "empfaenger": an, "zustimmung_am": zustimmung_am,
            "versendet": ebelege(kasse, bon_id)}


def ebelege(kasse: Any, bon_id: str) -> list[dict[str, Any]]:
    """Versandte E-Belege des Bons."""
    return [dict(r) for r in kasse.db.execute(_SQL_LISTE, {"t": kasse.tenant_id, "bon": bon_id}).mappings()]
