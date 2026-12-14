"""Saatgutberatung: Abnahmetest 9 und Rechenwege (Spec preisbezug-saatguteinheiten-20261210, PR 5).

Gegen den Pruefstand, zurueckgerollt (Fixture aus test_saatgut_eh_e2e). Test 9: 200 keimfaehige Koerner/m2 sind
2.000.000 je ha. Artikel A deklariert 900.000 keimfaehige Koerner je EH zu 120 EUR/EH: 2,2222 EH/ha, 266,67 EUR/ha.
Artikel B deklariert 500.000 physische Koerner je EH zu 70 EUR/EH, Partie 95 % keimfaehig: 475.000 keimfaehige je EH,
4,2105 EH/ha, 294,74 EUR/ha - dieselbe Aussaat kostet je nach EH-Definition verschieden viel.
"""
from __future__ import annotations

import uuid
from decimal import Decimal as D

import pytest
import sqlalchemy as sa

from test_saatgut_eh_e2e import _artikel, _partie, s  # noqa: F401 - Fixture und Stammhelfer

pytestmark = pytest.mark.integration


def test_9_saatgutkosten_je_hektar_bei_verschiedenen_eh_definitionen(s):  # noqa: F811 - Fixture
    from app.services.saatgutberatung import berate

    _artikel(s, "HYB-A", "EH-EH", 900_000, "keimfaehig", vk=120)
    b_id = _artikel(s, "HYB-B", "EH-EH", 500_000, "physisch", vk=70)
    _partie(s, b_id, "B-95", tkg=D(45), kf=D(95))
    a = berate(s["db"], s["t"], "HYB-A", flaeche_ha=D(10), koerner_je_m2=D(200)).abbild()
    b = berate(s["db"], s["t"], "HYB-B", flaeche_ha=D(10), koerner_je_m2=D(200), charge="B-95").abbild()
    assert (a["eh_je_ha"], a["kosten_je_ha"]) == ("2.2222", "266.67")
    assert (b["eh_je_ha"], b["kosten_je_ha"]) == ("4.2105", "294.74")
    assert a["bedarf"] == "22.2222" and a["verkaufseinheiten"][0] == {"einheit": "eh", "faktor": "1", "anzahl": "23",
                                                                       "menge": "23"}
    assert b["gewicht_kg_je_ha"] == "94.74"  # 4,2105 EH x 22,5 kg (500.000 x 45 g)
    assert a["gewicht_kg_je_ha"] is None and any("Gewicht/ha offen" in h for h in a["hinweise"])


def test_rundung_auf_big_bag_des_artikels(s):  # noqa: F811 - Fixture
    from app.services.saatgutberatung import berate

    aid = _artikel(s, "MAIS-R", "EH-EH", 50_000, "keimfaehig", vk=90)
    s["db"].execute(sa.text(
        "INSERT INTO domain_shared.artikel_gebindefaktoren (id, tenant_id, einheit_kuerzel, stufe, artikel_id, faktor1) "
        "VALUES (:id, :t, 'BBEH', 3, :a, 11)"), {"id": str(uuid.uuid4()), "t": s["t"], "a": aid})
    b = berate(s["db"], s["t"], "MAIS-R", flaeche_ha=D(25), koerner_je_m2=D(9)).abbild()
    assert b["eh_je_ha"] == "1.8000" and b["bedarf"] == "45.0000"  # 90.000 Koerner/ha / 50.000
    assert [(v["einheit"], v["anzahl"], v["menge"]) for v in b["verkaufseinheiten"]] == [
        ("eh", "45", "45"), ("BBEH", "5", "55")]


def test_z_liniengetreide_kg_je_ha_aus_koernern_und_saecken(s):  # noqa: F811 - Fixture
    from app.services.saatgutberatung import berate

    aid = _artikel(s, "WW-L", "KG-DT", vk=45)  # 45 EUR/dt
    _partie(s, aid, "L-1", tkg=D(48), kf=D(96))
    b = berate(s["db"], s["t"], "WW-L", flaeche_ha=D(2), koerner_je_m2=D(320), charge="L-1").abbild()
    assert b["kg_je_ha"] == "160.00" and b["eh_je_ha"] is None  # 320 x 48 / 96
    assert b["kosten_je_ha"] == "72.00"  # 1,6 dt x 45 EUR
    assert ("SA25", "13", "325") in [(v["einheit"], v["anzahl"], v["menge"]) for v in b["verkaufseinheiten"]]


def test_aussaatstaerke_der_sorte_und_hinweise(s):  # noqa: F811 - Fixture
    from app.services.saatgutberatung import berate

    _artikel(s, "WW-S", "KG-DT", vk=40)
    ohne = berate(s["db"], s["t"], "WW-S").abbild()
    assert ohne["kosten_je_ha"] is None and "Aussaatstaerke fehlt" in ohne["hinweise"][0]
    s["db"].execute(sa.text(
        "INSERT INTO domain_agrar.agrar_saatgut (id, tenant_id, artikelnummer, name, sorte, art, ist_aktiv, "
        "aussaatstaerke) VALUES (:id, :t, 'WW-S', 'Winterweizen', 'Probesorte', 'Weizen', true, 180)"),
        {"id": str(uuid.uuid4()), "t": s["t"]})
    mit = berate(s["db"], s["t"], "WW-S").abbild()
    assert (mit["grundlage"], mit["kg_je_ha"], mit["kosten_je_ha"]) == ("180 kg/ha", "180.00", "72.00")


def test_register_der_artikelmaske(s):  # noqa: F811 - Fixture
    from app.api.v1.endpoints.saatgutberatung import beratungszeilen

    _artikel(s, "HYB-Z", "EH-EH", 900_000, "keimfaehig", vk=120)
    leer = {"flaeche_ha": D(1), "koerner_je_m2": None, "kg_je_ha": None, "charge": None}
    zeilen = beratungszeilen("HYB-Z", parameter={**leer, "koerner_je_m2": D(200)}, _user={"sub": "x"},
                             tenant_id=s["t"], db=s["db"])["items"]
    assert ("EH je ha", "2.2222") in [(z["kennzahl"], z["wert"]) for z in zeilen]
    assert ("Saatgutkosten je ha", "266.67") in [(z["kennzahl"], z["wert"]) for z in zeilen]
    kein = beratungszeilen("GIBT-ES-NICHT", parameter=leer, _user={"sub": "x"}, tenant_id=s["t"], db=s["db"])
    assert kein["items"][0]["kennzahl"] == "Hinweis"


def test_ohne_partie_wird_die_juengste_charge_mit_partiewerten_vorbelegt(s):  # noqa: F811 - Fixture
    """Register der Artikelmaske ruft ohne Parameter: Verbundene Daten werden vorbelegt und genannt."""
    from app.services.saatgutberatung import berate, beratungszeilen

    aid = _artikel(s, "HYB-V", "EH-EH", 900_000, "keimfaehig", vk=120)
    s["db"].execute(sa.text(
        "INSERT INTO domain_agrar.agrar_saatgut (id, tenant_id, artikelnummer, name, sorte, art, ist_aktiv, "
        "aussaatstaerke) VALUES (:id, :t, 'HYB-V', 'Hybridgerste', 'Probesorte', 'Gerste', true, 150)"),
        {"id": str(uuid.uuid4()), "t": s["t"]})
    _partie(s, aid, "OHNE-WERTE")  # Charge ohne TKG/Netto taugt nicht als Vorbelegung
    _partie(s, aid, "P-42", tkg=D(42), kf=D(95))
    b = berate(s["db"], s["t"], "HYB-V")
    a = b.abbild()
    assert a["partie"] == "P-42" and any("Partie P-42 vorbelegt" in h for h in a["hinweise"])
    assert a["eh_je_ha"] == "3.7698"  # 150 kg/ha / 39,79 kg je EH
    assert ("Partie", "P-42") in [(z["kennzahl"], z["wert"]) for z in beratungszeilen(b)]
    # Eine genannte Partie gilt, ohne Vorbelegungshinweis.
    genannt = berate(s["db"], s["t"], "HYB-V", charge="P-42").abbild()
    assert genannt["partie"] == "P-42" and not any("vorbelegt" in h for h in genannt["hinweise"])
