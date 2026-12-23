"""E-Beleg der Kasse nur mit Zustimmung (ADR-FIN-CASH-001 BON-02; Paragraf 6 Satz 2 KassenSichV)."""
from __future__ import annotations

import pytest
from sqlalchemy.exc import DBAPIError
from test_pos_verkauf import _bar, _beginnen, k  # noqa: F401 - k ist die Fixture

from app.core.exceptions import ConflictError, ValidationFailedError
from app.services import pos_ebeleg
from app.services.mail_versand import MailVersandFehler


@pytest.fixture
def post(monkeypatch):
    """Ersatz am einen Mailweg: haelt fest, was hinausginge, und liefert eine Message-ID."""
    gesendet: list[dict] = []

    def senden(an, betreff, text, **kw):
        if an == "abgelehnt@example.invalid":
            raise MailVersandFehler("Empfaenger abgewiesen")
        gesendet.append({"an": an, "betreff": betreff, "text": text, **kw})
        return f"<{len(gesendet)}@probe>"

    monkeypatch.setattr(pos_ebeleg, "sende_mail", senden)
    return gesendet


def _bezahlt(k):  # noqa: F811
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    k["kasse"].abschliessen(bon["id"], _bar("9.98"))
    return bon


def _stand(k):  # noqa: F811
    return tuple(k["sql"](f"SELECT count(*) FROM {t} WHERE tenant_id = :t").scalar_one()  # nosec B608
                 for t in ("domain_erp.journal_entries", "domain_docflow.pos_fiscal_transactions"))


def test_ohne_zustimmung_geht_nichts_hinaus(k, post):  # noqa: F811
    bon = _bezahlt(k)
    with pytest.raises(ValidationFailedError, match="Zustimmung"):
        pos_ebeleg.ebeleg_senden(k["kasse"], bon["id"], "kunde@example.invalid", zustimmung=False)
    assert post == [] and pos_ebeleg.ebelege(k["kasse"], bon["id"]) == []


def test_mit_zustimmung_versandt_festgehalten_und_nichts_gebucht(k, post):  # noqa: F811
    bon = _bezahlt(k)
    vorher = _stand(k)
    ergebnis = pos_ebeleg.ebeleg_senden(k["kasse"], bon["id"], " kunde@example.invalid ", zustimmung=True,
                                        nutzer={"sub": "anna"})
    assert _stand(k) == vorher  # wie ein Nachdruck: keine Buchung, keine neue Signatur
    (mail,) = post
    assert (mail["an"], mail["verwendung"], mail["nutzer"]) == ("kunde@example.invalid", "verkauf", {"sub": "anna"})
    assert bon["nummer"] in mail["betreff"] and "Signatur" in mail["text"] and "9,98 EUR" in mail["text"]
    (eintrag,) = ergebnis["versendet"]
    assert (eintrag["empfaenger"], eintrag["zustimmung_erfasst_von"]) == ("kunde@example.invalid", "anna")


def test_testbetrieb_steht_im_e_beleg(k, post):  # noqa: F811
    bon = _bezahlt(k)  # die Fixture kassiert mit simulierter TSE
    pos_ebeleg.ebeleg_senden(k["kasse"], bon["id"], "kunde@example.invalid", zustimmung=True)
    assert post[0]["text"].startswith("TESTBELEG")


def test_gescheiterter_versand_behauptet_nichts(k, post):  # noqa: F811
    bon = _bezahlt(k)
    with pytest.raises(MailVersandFehler):
        pos_ebeleg.ebeleg_senden(k["kasse"], bon["id"], "abgelehnt@example.invalid", zustimmung=True)
    assert pos_ebeleg.ebelege(k["kasse"], bon["id"]) == []


@pytest.mark.parametrize("adresse", ["", "ohne-at", "@example.invalid", "zwei worte@example.invalid"])
def test_ungueltige_adresse(k, post, adresse):  # noqa: F811
    bon = _bezahlt(k)
    with pytest.raises(ValidationFailedError, match="E-Mail"):
        pos_ebeleg.ebeleg_senden(k["kasse"], bon["id"], adresse, zustimmung=True)


def test_nur_bezahlte_bons_und_der_versand_ist_unveraenderlich(k, post):  # noqa: F811
    offen = _beginnen(k, ("SYN-ZANGE", 1))
    with pytest.raises(ConflictError):
        pos_ebeleg.ebeleg_senden(k["kasse"], offen["id"], "kunde@example.invalid", zustimmung=True)
    bon = _bezahlt(k)
    pos_ebeleg.ebeleg_senden(k["kasse"], bon["id"], "kunde@example.invalid", zustimmung=True)
    with pytest.raises(DBAPIError, match="fortgeschrieben"):
        with k["db"].begin_nested():
            k["sql"]("UPDATE domain_pos.pos_ebelege SET empfaenger = 'x@y.z' WHERE tenant_id = :t")
