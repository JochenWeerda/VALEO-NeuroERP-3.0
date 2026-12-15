"""Beschlussverwaltung gegen die echte Datenbank - Abnahmetests aus der Vorgabe zu ADR-089 (01.12.2026).

Referenz: Vorstand mit 3, Aufsichtsrat mit 9 Mitgliedern; Rückvergütung in gemeinsamer Sitzung mit getrennter
Abstimmung (§ 23 Abs. 1 j, 5-7 der Referenzsatzung). Alles laeuft in **einer** Transaktion, die am Ende
zurueckgerollt wird: Die Governance-Tabellen lassen kein Loeschen zu, also hinterlaesst der Test nichts.
"""
from __future__ import annotations

import copy
import json
import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.database import SessionLocal
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.finance.satzungsprofil import referenzprofil_daten
from app.services import governance_beschluss_service as g

pytestmark = pytest.mark.integration
TAG = date(2026, 8, 20)
INHALT = {"rueckverguetung": D("357.00"), "satz": D("0.02"), "sparten": []}
PROZESS = "geno_ergebnisverwendung:2025"
PROTOKOLL = b"%PDF-1.4\n% Protokoll der gemeinsamen Sitzung\n"


class Organe:
    def __init__(self, db, t: str):
        self.db, self.t = db, t
        self.profil = self.satzung(referenzprofil_daten(), date(2025, 7, 1), 1)
        self.vorstand = g.lege_gremium_an(db, t, organ="BOARD", bezeichnung="Vorstand", gueltig_ab=date(2020, 1, 1),
                                          akteur="sekretariat")
        self.ar = g.lege_gremium_an(db, t, organ="SUPERVISORY_BOARD", bezeichnung="Aufsichtsrat",
                                    gueltig_ab=date(2020, 1, 1), akteur="sekretariat")
        self.gv = g.lege_gremium_an(db, t, organ="GENERAL_ASSEMBLY", bezeichnung="Generalversammlung",
                                    gueltig_ab=date(2020, 1, 1), akteur="sekretariat")
        self.v = [self.mandat(self.vorstand, "Vorstand 1", "CHAIR", "vorstand-vors")] + [
            self.mandat(self.vorstand, f"Vorstand {i}", "MEMBER") for i in (2, 3)]
        self.a = [self.mandat(self.ar, "AR 1", "CHAIR", "ar-vors"), self.mandat(self.ar, "AR 2", "DEPUTY_CHAIR")] + [
            self.mandat(self.ar, f"AR {i}", "MEMBER") for i in range(3, 10)]
        self.abgelaufen = self.mandat(self.ar, "AR alt", "MEMBER", amtsende=date(2025, 6, 30))

    def satzung(self, daten: dict, ab: date, version: int) -> str:
        kennung = f"{self.t}-s{version}"
        self.db.execute(text(
            "INSERT INTO domain_shared.geno_satzungsprofile (id, tenant_id, version, gueltig_ab, profil, quelle, "
            "erfasst_von) VALUES (:id, :t, :v, :ab, CAST(:p AS jsonb), 'Satzung', 'test')"),
            {"id": kennung, "t": self.t, "v": version, "ab": ab, "p": json.dumps(daten)})
        return kennung

    def mandat(self, gremium: str, name: str, funktion: str, sub: str | None = None,
               amtsende: date | None = None) -> str:
        return g.bestelle(self.db, self.t, gremium_id=gremium, person_name=name, funktion=funktion,
                          amtsbeginn=date(2022, 6, 1), amtsende=amtsende, identitaet=sub,
                          bestellungsnachweis="Wahl GV 2022", akteur="sekretariat")

    def rv(self, *, vorstand=(3, 0, 0), ar=(7, 2, 0), v_mit=None, a_mit=None, verfahren="JOINT_SESSION_SEPARATE_VOTES",
           art="JOINT_SESSION", tag=TAG, **sitzung) -> str:
        b = g.entwerfe(self.db, self.t, gegenstand="MEMBER_REBATE", geschaeftsjahr=2025, beschluss_datum=tag,
                       verfahren=verfahren, inhalt=INHALT, prozess_referenz=PROZESS, akteur="sekretariat")
        g.schlage_vor(self.db, self.t, b, akteur="sekretariat")
        s = g.erfasse_sitzung(self.db, self.t, art=art, datum=tag, gremien=[self.vorstand, self.ar],
                              akteur="sekretariat", **sitzung)
        g.stimme_ab(self.db, self.t, b, akteur="sekretariat", abstimmungen=[
            {"organ": "BOARD", "sitzung_id": s, "mitwirkende_mandate": v_mit or self.v[:sum(vorstand)],
             "ja": vorstand[0], "nein": vorstand[1], "enthaltung": vorstand[2]},
            {"organ": "SUPERVISORY_BOARD", "sitzung_id": s, "mitwirkende_mandate": a_mit or self.a[:sum(ar)],
             "ja": ar[0], "nein": ar[1], "enthaltung": ar[2]}])
        self.sitzung = s
        return b

    def protokoll(self, sitzung: str | None = None) -> None:
        g.hinterlege_protokoll(self.db, self.t, sitzung or self.sitzung, nummer=f"P-{uuid.uuid4().hex[:6]}",
                               inhalt=PROTOKOLL, dateiname="protokoll.pdf", akteur="sekretariat")

    def status(self, b: str) -> str:
        return g.lies(self.db, self.t, b)["status"]


@pytest.fixture
def db():
    with SessionLocal() as sitzung:
        try:
            yield sitzung
        finally:
            sitzung.rollback()


def _mandant(db) -> str:
    kennung = f"gov-{uuid.uuid4().hex[:6]}"
    db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"), {"id": kennung})
    return kennung


@pytest.fixture
def o(db) -> Organe:
    return Organe(db, _mandant(db))


def test_beide_organe_stimmen_zu_wird_wirksam_und_einmal_ausgefuehrt(o):
    b = o.rv()
    assert o.status(b) == "VOTED"  # gefasst ...
    with pytest.raises(ConflictError, match="gefasst, aber nicht wirksam"):  # ... nicht wirksam
        g.pruefe_ausfuehrbar(o.db, o.t, b, gegenstand="MEMBER_REBATE", geschaeftsjahr=2025, prozess_referenz=PROZESS,
                             inhalt=INHALT)
    o.protokoll()
    g.bestaetige(o.db, o.t, b, akteur="ar-vors")
    assert o.status(b) == "EFFECTIVE"
    erst = g.fuehre_aus(o.db, o.t, b, gegenstand="MEMBER_REBATE", geschaeftsjahr=2025, prozess_referenz=PROZESS,
                        inhalt=INHALT, buchungen=["J-1"], akteur="buchhaltung")
    zweit = g.fuehre_aus(o.db, o.t, b, gegenstand="MEMBER_REBATE", geschaeftsjahr=2025, prozess_referenz=PROZESS,
                         inhalt=INHALT, buchungen=["J-2"], akteur="buchhaltung")
    assert (erst["wiederholt"], zweit["wiederholt"]) == (False, True)
    gelesen = g.lies(o.db, o.t, b)
    assert gelesen["status"] == "EXECUTED" and gelesen["ausfuehrung"]["buchungen"] == ["J-1"]
    assert [(a["organ"], a["ja"], a["nein"], a["mitglieder"]) for a in gelesen["abstimmungen"]] == [
        ("BOARD", 3, 0, 3), ("SUPERVISORY_BOARD", 7, 2, 9)]  # getrennt erfasst, Sollzahl ohne abgelaufenes Mandat
    assert [e["nach"] for e in gelesen["ereignisse"]] == ["DRAFT", "PROPOSED", "VOTED", "EFFECTIVE", "EXECUTED"]


@pytest.mark.parametrize(("vorstand", "ar", "grund"), [
    ((3, 0, 0), (2, 7, 0), "SUPERVISORY_BOARD: abgelehnt 2:7"),
    ((3, 0, 0), (4, 0, 0), "SUPERVISORY_BOARD: nicht beschlussfaehig: 4 von 9"),
    ((1, 0, 0), (7, 2, 0), "BOARD: nicht beschlussfaehig: 1 von 3"),
    ((1, 1, 1), (7, 2, 0), "BOARD: abgelehnt bei Stimmengleichheit 1:1"),
])
def test_ablehnung_beschlussunfaehigkeit_stimmengleichheit(o, vorstand, ar, grund):
    b = o.rv(vorstand=vorstand, ar=ar)
    gelesen = g.lies(o.db, o.t, b)
    assert gelesen["status"] == "REJECTED" and grund in gelesen["ergebnis"]
    o.protokoll()
    with pytest.raises(ConflictError, match="steht auf REJECTED"):
        g.bestaetige(o.db, o.t, b, akteur="ar-vors")


def test_umlaufverfahren_nur_vom_ar_vorsitz_veranlasst_und_ohne_widerspruch(o):
    for veranlasser, widerspruch, meldung in ((o.a[0], True, "widersprochen"),
                                              (o.v[0], False, "Vorsitzende des Aufsichtsrats")):
        with pytest.raises(ValidationFailedError, match=meldung):
            o.rv(verfahren="CIRCULAR_RESOLUTION", art="CIRCULAR", veranlasst_von_mandat=veranlasser,
                 widerspruch=widerspruch)
    assert o.status(o.rv(verfahren="CIRCULAR_RESOLUTION", art="CIRCULAR", veranlasst_von_mandat=o.a[1])) == "VOTED"


def test_getrennte_sitzungen_nur_wenn_die_satzung_sie_zulaesst(o):
    with pytest.raises(ValidationFailedError, match="nicht zulaessig"):
        o.rv(verfahren="SEPARATE_ORGAN_RESOLUTIONS", art="SESSION")


def test_abgelaufenes_mandat_wirkt_nicht_mit(o):
    with pytest.raises(ValidationFailedError, match="Mandat ohne Stimmrecht"):
        o.rv(a_mit=o.a[:6] + [o.abgelaufen])


def test_satzungswechsel_bestimmt_das_organ_am_beschlusstag(o):
    neu = copy.deepcopy(referenzprofil_daten())
    neu["member_rebate"]["approval"] = "GENERAL_ASSEMBLY"
    o.satzung(neu, date(2026, 9, 1), 2)
    assert o.status(o.rv(tag=TAG)) == "VOTED"  # 20.08.2026: noch Vorstand und Aufsichtsrat
    with pytest.raises(ValidationFailedError, match="nicht zulaessig"):  # 10.09.2026: die Generalversammlung
        o.rv(tag=date(2026, 9, 10))
    alt = g.lies(o.db, o.t, o.rv(tag=TAG))
    assert alt["satzungsprofil_id"] == o.profil


def _gv_beschluss(o, gegenstand="PROFIT_APPROPRIATION", organ="GENERAL_ASSEMBLY", gremium=None,
                  abschluss_hash="a" * 64, inhalt=None) -> str:
    b = g.entwerfe(o.db, o.t, gegenstand=gegenstand, geschaeftsjahr=2025, beschluss_datum=date(2026, 12, 10),
                   verfahren="SINGLE_ORGAN_RESOLUTION", inhalt=inhalt or {"dividende": D("800")},
                   prozess_referenz=PROZESS, akteur="sekretariat", abschluss_hash=abschluss_hash)
    g.schlage_vor(o.db, o.t, b, akteur="sekretariat")
    s = g.erfasse_sitzung(o.db, o.t, art="ASSEMBLY", datum=date(2026, 12, 10), gremien=[gremium or o.gv],
                          akteur="sekretariat")
    o.sitzung = s
    g.stimme_ab(o.db, o.t, b, akteur="sekretariat",
                abstimmungen=[{"organ": organ, "sitzung_id": s, "mitwirkende": 80, "ja": 70, "nein": 6,
                               "enthaltung": 4}])
    return b


def test_unzustaendiges_organ(o):
    with pytest.raises(ValidationFailedError, match="Unzustaendiges Organ: BOARD"):
        _gv_beschluss(o, organ="BOARD", gremium=o.vorstand)


def test_generalversammlung_statt_vertreterversammlung(db):
    t = _mandant(db)
    vv = copy.deepcopy(referenzprofil_daten())
    vv["governance"]["member_body"] = "REPRESENTATIVE_ASSEMBLY"
    vv["governance"]["bodies"]["REPRESENTATIVE_ASSEMBLY"] = {"quorum": "NONE", "majority": "SIMPLE",
                                                             "circular": "NOT_ALLOWED"}
    o = Organe.__new__(Organe)
    o.db, o.t = db, t
    o.profil = o.satzung(vv, date(2025, 7, 1), 1)
    o.gv = g.lege_gremium_an(db, t, organ="GENERAL_ASSEMBLY", bezeichnung="GV", gueltig_ab=date(2020, 1, 1),
                             akteur="sekretariat")
    with pytest.raises(ValidationFailedError, match="Unzustaendiges Organ: GENERAL_ASSEMBLY"):
        _gv_beschluss(o)


def test_ohne_protokoll_und_mit_selbstfreigabe_nicht_wirksam(o):
    b = o.rv()
    with pytest.raises(ConflictError, match="Protokollnachweis fehlt"):
        g.bestaetige(o.db, o.t, b, akteur="ar-vors")
    o.protokoll()
    with pytest.raises(ConflictError, match="Vier Augen"):
        g.bestaetige(o.db, o.t, b, akteur="sekretariat")
    with pytest.raises(ConflictError, match="Vorsitz oder Stellvertretung"):
        g.bestaetige(o.db, o.t, b, akteur="buchhaltung")
    g.bestaetige(o.db, o.t, b, akteur="vorstand-vors")
    with pytest.raises(ConflictError, match="Funktionstrennung"):
        g.fuehre_aus(o.db, o.t, b, gegenstand="MEMBER_REBATE", geschaeftsjahr=2025, prozess_referenz=PROZESS,
                     inhalt=INHALT, buchungen=[], akteur="sekretariat")


def test_geaenderter_betrag_sperrt_die_ausfuehrung(o):
    b = o.rv()
    o.protokoll()
    g.bestaetige(o.db, o.t, b, akteur="ar-vors")
    with pytest.raises(ConflictError, match="neuer Organbeschluss"):
        g.fuehre_aus(o.db, o.t, b, gegenstand="MEMBER_REBATE", geschaeftsjahr=2025, prozess_referenz=PROZESS,
                     inhalt={**INHALT, "rueckverguetung": D("357.01")}, buchungen=[], akteur="buchhaltung")
    with pytest.raises(ConflictError, match="nicht MEMBER_REBATE 2026"):
        g.pruefe_ausfuehrbar(o.db, o.t, b, gegenstand="MEMBER_REBATE", geschaeftsjahr=2026, prozess_referenz=PROZESS,
                             inhalt=INHALT)


def test_geaenderter_gepruefter_abschluss_wirkt_erst_nach_nachtragspruefung(o):
    """§ 48 Abs. 2 GenG: Pruefungsbericht ueber Abschluss A, festgestellt wird Abschluss B."""
    g.weise_nach(o.db, o.t, art="AUDIT_REPORT", geschaeftsjahr=2025, abschluss_hash="a" * 64,
                 rolle="AUDIT_ASSOCIATION", aussteller="Genossenschaftsverband", inhalt=b"%PDF-1.4 Bericht",
                 dateiname="bericht.pdf", akteur="pruefer")
    b = _gv_beschluss(o, abschluss_hash="b" * 64)
    o.protokoll()
    g.bestaetige(o.db, o.t, b, akteur="ar-vors")
    assert o.status(b) == "PENDING_EFFECTIVENESS"
    with pytest.raises(ConflictError, match="gefasst, aber nicht wirksam"):
        g.pruefe_ausfuehrbar(o.db, o.t, b, gegenstand="PROFIT_APPROPRIATION", geschaeftsjahr=2025,
                             prozess_referenz=PROZESS, inhalt={"dividende": D("800")})
    with pytest.raises(ValidationFailedError, match="keine externe Pruefrolle"):
        g.weise_nach(o.db, o.t, art="SUPPLEMENTARY_AUDIT", geschaeftsjahr=2025, abschluss_hash="b" * 64,
                     rolle="TREASURY", aussteller="Treasury", inhalt=b"x", dateiname="x.pdf", akteur="treasury")
    g.weise_nach(o.db, o.t, art="SUPPLEMENTARY_AUDIT", geschaeftsjahr=2025, abschluss_hash="b" * 64,
                 rolle="AUDIT_ASSOCIATION", aussteller="Genossenschaftsverband", inhalt=b"%PDF-1.4 Nachtrag",
                 dateiname="nachtrag.pdf", akteur="pruefer")
    assert o.status(b) == "EFFECTIVE"


def test_gepruefter_unveraenderter_abschluss_wirkt_sofort(o):
    g.weise_nach(o.db, o.t, art="AUDIT_REPORT", geschaeftsjahr=2025, abschluss_hash="a" * 64,
                 rolle="AUDIT_ASSOCIATION", aussteller="Genossenschaftsverband", inhalt=b"%PDF-1.4 Bericht",
                 dateiname="bericht.pdf", akteur="pruefer")
    b = _gv_beschluss(o, abschluss_hash="a" * 64)
    o.protokoll()
    g.bestaetige(o.db, o.t, b, akteur="ar-vors")
    assert o.status(b) == "EFFECTIVE"


def test_folgebeschluss_ersetzt_den_wirksamen(o):
    alt = o.rv()
    o.protokoll()
    g.bestaetige(o.db, o.t, alt, akteur="ar-vors")
    neu = g.entwerfe(o.db, o.t, gegenstand="MEMBER_REBATE", geschaeftsjahr=2025, beschluss_datum=TAG,
                     verfahren="JOINT_SESSION_SEPARATE_VOTES", inhalt={**INHALT, "rueckverguetung": D("300.00")},
                     prozess_referenz=PROZESS, akteur="sekretariat", ersetzt_beschluss=alt, ersetzungsart="SUPERSEDE")
    g.schlage_vor(o.db, o.t, neu, akteur="sekretariat")
    s = g.erfasse_sitzung(o.db, o.t, art="JOINT_SESSION", datum=TAG, gremien=[o.vorstand, o.ar], akteur="sekretariat")
    g.stimme_ab(o.db, o.t, neu, akteur="sekretariat", abstimmungen=[
        {"organ": "BOARD", "sitzung_id": s, "mitwirkende_mandate": o.v, "ja": 3, "nein": 0},
        {"organ": "SUPERVISORY_BOARD", "sitzung_id": s, "mitwirkende_mandate": o.a, "ja": 9, "nein": 0}])
    assert o.status(alt) == "EFFECTIVE"  # bis der neue wirksam ist, gilt der alte
    o.protokoll(s)
    g.bestaetige(o.db, o.t, neu, akteur="ar-vors")
    assert (o.status(alt), o.status(neu)) == ("SUPERSEDED", "EFFECTIVE")


def test_beschluss_ist_unveraenderlich_und_unloeschbar(o):
    b = o.rv()
    for sql in ("UPDATE domain_shared.governance_beschluesse SET inhalt = '{\"rueckverguetung\": 1}' WHERE id = :id",
                "UPDATE domain_shared.governance_beschluesse SET status = 'EXECUTED' WHERE id = :id",
                "DELETE FROM domain_shared.governance_beschluesse WHERE id = :id",
                "DELETE FROM domain_shared.governance_abstimmungen WHERE beschluss_id = :id",
                "UPDATE domain_shared.governance_beschluss_ereignisse SET akteur = 'x' WHERE beschluss_id = :id"):
        punkt = o.db.begin_nested()
        with pytest.raises(DBAPIError):
            o.db.execute(text(sql), {"id": b})
        punkt.rollback()
    assert o.status(b) == "VOTED"


def test_mandantenfremder_zugriff(o):
    b = o.rv()
    fremd = _mandant(o.db)
    with pytest.raises(EntityNotFoundError):
        g.lies(o.db, fremd, b)
    with pytest.raises(EntityNotFoundError):
        g.fuehre_aus(o.db, fremd, b, gegenstand="MEMBER_REBATE", geschaeftsjahr=2025, prozess_referenz=PROZESS,
                     inhalt=INHALT, buchungen=[], akteur="buchhaltung")
    with pytest.raises(EntityNotFoundError):  # Abstimmen ueber den Beschluss des anderen Mandanten
        g.stimme_ab(o.db, fremd, b, akteur="x", abstimmungen=[])
    with pytest.raises(ConflictError, match="keine Satzungsversion"):  # fremde Satzung gilt nicht
        g.entwerfe(o.db, fremd, gegenstand="MEMBER_REBATE", geschaeftsjahr=2025, beschluss_datum=TAG,
                   verfahren="JOINT_SESSION_SEPARATE_VOTES", inhalt=INHALT, prozess_referenz=PROZESS, akteur="x")


def test_ohne_beschlussordnung_kein_entwurf(db):
    t = _mandant(db)
    ohne = copy.deepcopy(referenzprofil_daten())
    del ohne["governance"]
    o = Organe.__new__(Organe)
    o.db, o.t = db, t
    o.satzung(ohne, date(2025, 7, 1), 1)
    with pytest.raises(ValidationFailedError, match="ohne Beschlussordnung"):
        g.entwerfe(db, t, gegenstand="MEMBER_REBATE", geschaeftsjahr=2025, beschluss_datum=TAG,
                   verfahren="JOINT_SESSION_SEPARATE_VOTES", inhalt=INHALT, prozess_referenz=PROZESS, akteur="x")
