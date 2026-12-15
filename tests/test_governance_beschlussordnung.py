"""Beschlussordnung aus der Satzung - Beschlussfaehigkeit, Mehrheit, getrennte Abstimmung (ADR-089), ohne Datenbank."""
from __future__ import annotations

import copy
from decimal import Decimal as D

import pytest

from app.finance.satzungsprofil import referenzprofil_daten
from app.governance import beschlussordnung as o
from app.governance.beschlussordnung import OrdnungsFehler, Stimmen

pytestmark = pytest.mark.unit


@pytest.fixture
def profil() -> dict:
    return referenzprofil_daten()


@pytest.fixture
def regeln(profil):
    return o.lade_beschlussordnung(profil)


def test_referenzsatzung_rueckverguetung_gemeinsame_sitzung_getrennte_abstimmung(regeln, profil):
    """§ 23 Abs. 1 j, § 42a Abs. 1: Vorstand und Aufsichtsrat; § 13: Mitgliederorgan ist die Generalversammlung."""
    assert regeln.zustaendig("MEMBER_REBATE", profil) == ("BOARD", "SUPERVISORY_BOARD")
    assert regeln.verfahren(("BOARD", "SUPERVISORY_BOARD")) == (o.JOINT_SESSION_SEPARATE_VOTES, o.CIRCULAR_RESOLUTION)
    assert regeln.zustaendig("PROFIT_APPROPRIATION", profil) == ("GENERAL_ASSEMBLY",)
    assert regeln.zustaendig("ANNUAL_ACCOUNTS_ADOPTION", profil) == ("GENERAL_ASSEMBLY",)
    assert regeln.verfahren(("GENERAL_ASSEMBLY",)) == (o.SINGLE_ORGAN_RESOLUTION,)


def test_vertreterversammlung_nur_aus_der_satzung(profil):
    profil = copy.deepcopy(profil)
    profil["governance"]["member_body"] = "REPRESENTATIVE_ASSEMBLY"
    with pytest.raises(OrdnungsFehler, match="REPRESENTATIVE_ASSEMBLY"):  # ohne eigene Regeln keine Ordnung
        o.lade_beschlussordnung(profil)
    profil["governance"]["bodies"]["REPRESENTATIVE_ASSEMBLY"] = {"quorum": "NONE", "majority": "SIMPLE",
                                                                 "circular": "NOT_ALLOWED"}
    regeln = o.lade_beschlussordnung(profil)
    assert regeln.zustaendig("LOSS_COVERAGE", profil) == ("REPRESENTATIVE_ASSEMBLY",)


def test_ohne_beschlussordnung_kein_beschluss(profil):
    del profil["governance"]
    with pytest.raises(OrdnungsFehler, match="ohne Beschlussordnung"):
        o.lade_beschlussordnung(profil)


@pytest.mark.parametrize(("mitwirkende", "ja", "nein", "enth", "bf", "an", "grund"), [
    (3, 3, 0, 0, True, True, "angenommen 3:0"),
    (2, 1, 1, 0, True, False, "Stimmengleichheit"),
    (1, 1, 0, 0, False, False, "nicht beschlussfaehig"),  # 1 von 3 ist nicht mehr als die Haelfte
    (2, 1, 0, 1, True, True, "angenommen 1:0"),  # Enthaltungen zaehlen nicht (§ 25 Abs. 2, § 33 Abs. 2)
])
def test_vorstand_beschlussfaehigkeit_und_mehrheit(regeln, mitwirkende, ja, nein, enth, bf, an, grund):
    e = o.werte_aus(Stimmen("BOARD", 3, mitwirkende, ja, nein, enth), regeln.organe["BOARD"])
    assert (e.beschlussfaehig, e.angenommen) == (bf, an) and grund in e.grund


def test_haelfte_genuegt_nicht(regeln):
    """Mehr als die Haelfte: bei 8 Mitgliedern reichen 4 Mitwirkende nicht."""
    assert not o.werte_aus(Stimmen("SUPERVISORY_BOARD", 8, 4, 4, 0), regeln.organe["SUPERVISORY_BOARD"]).beschlussfaehig
    assert o.werte_aus(Stimmen("SUPERVISORY_BOARD", 8, 5, 3, 2), regeln.organe["SUPERVISORY_BOARD"]).angenommen


def test_stimmen_muessen_aufgehen(regeln):
    with pytest.raises(OrdnungsFehler, match="Mitwirkenden"):
        o.werte_aus(Stimmen("BOARD", 3, 3, 1, 1), regeln.organe["BOARD"])


def test_beide_organe_muessen_zustimmen_und_stimmen_werden_nie_addiert(regeln):
    """§ 23 Abs. 6: Vorstand 3:0 und Aufsichtsrat 2:7 - zusammen 5:7, getrennt abgelehnt; 3:0 und 7:2 angenommen."""
    zustaendig = ("BOARD", "SUPERVISORY_BOARD")
    vorstand = o.werte_aus(Stimmen("BOARD", 3, 3, 3, 0), regeln.organe["BOARD"])
    ar_nein = o.werte_aus(Stimmen("SUPERVISORY_BOARD", 9, 9, 2, 7), regeln.organe["SUPERVISORY_BOARD"])
    ar_ja = o.werte_aus(Stimmen("SUPERVISORY_BOARD", 9, 9, 7, 2), regeln.organe["SUPERVISORY_BOARD"])
    assert o.gesamtergebnis([vorstand, ar_ja], zustaendig)[0] is True
    angenommen, grund = o.gesamtergebnis([vorstand, ar_nein], zustaendig)
    assert angenommen is False and "SUPERVISORY_BOARD: abgelehnt 2:7" in grund
    # Vorstand 5:0 und Aufsichtsrat 4:5 haette addiert 9:5 - getrennt bleibt es abgelehnt.
    v5 = o.werte_aus(Stimmen("BOARD", 5, 5, 5, 0), regeln.organe["BOARD"])
    ar45 = o.werte_aus(Stimmen("SUPERVISORY_BOARD", 9, 9, 4, 5), regeln.organe["SUPERVISORY_BOARD"])
    assert o.gesamtergebnis([v5, ar45], zustaendig)[0] is False


def test_fehlendes_und_unzustaendiges_organ(regeln):
    vorstand = o.werte_aus(Stimmen("BOARD", 3, 3, 3, 0), regeln.organe["BOARD"])
    with pytest.raises(OrdnungsFehler, match="Abstimmung fehlt fuer: SUPERVISORY_BOARD"):
        o.gesamtergebnis([vorstand], ("BOARD", "SUPERVISORY_BOARD"))
    with pytest.raises(OrdnungsFehler, match="Unzustaendiges Organ: BOARD"):
        o.gesamtergebnis([vorstand], ("GENERAL_ASSEMBLY",))


def test_generalversammlung_ohne_quorum_einfache_mehrheit(regeln):
    e = o.werte_aus(Stimmen("GENERAL_ASSEMBLY", None, 120, 61, 59), regeln.organe["GENERAL_ASSEMBLY"])
    assert e.angenommen


def test_zustandsuebergaenge():
    o.pruefe_uebergang("VOTED", "EFFECTIVE")
    for von, nach in (("DRAFT", "EFFECTIVE"), ("REJECTED", "VOTED"), ("EXECUTED", "REVOKED"),
                      ("PROPOSED", "EXECUTED")):
        with pytest.raises(OrdnungsFehler):
            o.pruefe_uebergang(von, nach)


def test_inhalt_hash_ist_kanonisch():
    assert o.inhalt_hash({"b": D("100.00"), "a": 1}) == o.inhalt_hash({"a": 1, "b": D("100")})
    assert o.inhalt_hash({"b": D("100.01")}) != o.inhalt_hash({"b": D("100")})
    with pytest.raises(OrdnungsFehler, match="Gleitkommazahl"):
        o.inhalt_hash({"b": 0.1})


def test_klassifikation_trennt_organ_fachrolle_pruefrolle_technik():
    assert o.KLASSIFIKATION["SUPERVISORY_BOARD"] == o.LEGAL_ORGAN
    assert o.KLASSIFIKATION["TREASURY"] == o.BUSINESS_ROLE
    assert o.KLASSIFIKATION["AUDIT_ASSOCIATION"] == o.EXTERNAL_ASSURANCE_ROLE
    assert o.KLASSIFIKATION["AI_AGENT"] == o.TECHNICAL_ROLE
