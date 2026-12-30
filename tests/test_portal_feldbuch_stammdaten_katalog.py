"""Portal-Feldbuch Betriebsmittel-Stammdaten: ein Fehler in einem Katalog leert die anderen nicht.

Bis 29.12.2026 fing ``_safe_query`` Fehler ohne Sicherungspunkt ab; die Transaktion war danach abgebrochen,
PSM und Saatgut kamen still leer zurueck. Jetzt laeuft jeder Katalog in ``begin_nested``.
"""
from __future__ import annotations

import asyncio
import contextlib
from types import SimpleNamespace

from app.api.v1.endpoints import portal_feldbuch
from app.infrastructure.models.agrar_models import PSM, Duenger, Saatgut


class _Abfrage:
    def __init__(self, zeilen):
        self._zeilen = zeilen

    def filter(self, *_bedingungen):
        return self

    def order_by(self, *_spalten):
        return self

    def limit(self, _anzahl):
        return self

    def all(self):
        return list(self._zeilen)


class _Db:
    def __init__(self, fehler_bei=()):
        self.sicherungspunkte = 0
        self._fehler_bei = fehler_bei

    @contextlib.contextmanager
    def begin_nested(self):
        self.sicherungspunkte += 1
        yield

    def query(self, model):
        if model in self._fehler_bei:
            raise RuntimeError("Katalog nicht lesbar")
        if model is PSM:
            return _Abfrage([SimpleNamespace(id="p1", name="Fungizid", mittel_typ="F", wartezeit=14, vk_preis=9.5)])
        if model is Saatgut:
            return _Abfrage([SimpleNamespace(id="s1", name="Weizen A", sorte="Sorte X", art="Winterweizen",
                                             vk_preis=None)])
        if model is Duenger:
            return _Abfrage([SimpleNamespace(id="d1", name="KAS", n_gehalt=27, p_gehalt=None, k_gehalt=None,
                                             typ="N", vk_preis=30)])
        return _Abfrage([SimpleNamespace(kultur="Raps")])  # Feldbuch-Schlaege


def _stammdaten(db):
    return asyncio.run(portal_feldbuch.portal_stammdaten(db=db, tenant_id="t-a", customer_id="k-1"))


def test_fehler_beim_duenger_leert_psm_und_saatgut_nicht():
    db = _Db(fehler_bei=(Duenger,))
    antwort = _stammdaten(db)
    assert antwort["duenger"] == []
    assert [p["id"] for p in antwort["psm"]] == ["p1"]
    assert antwort["saatgut"] == [{"id": "s1", "name": "Weizen A", "sorte": "Sorte X", "art": "Winterweizen",
                                   "vk_preis": None}]
    assert antwort["kulturen"] == ["Raps", "Winterweizen"]
    assert db.sicherungspunkte == 4  # Duenger, PSM, Saatgut und Saatgut fuer die Kulturen


def test_alle_kataloge_lesbar():
    antwort = _stammdaten(_Db())
    assert antwort["duenger"][0] == {"id": "d1", "name": "KAS", "n_gehalt": 27.0, "p_gehalt": None,
                                     "k_gehalt": None, "typ": "N", "vk_preis": 30.0}
    assert antwort["psm"][0]["wartezeit"] == 14
