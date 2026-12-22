"""Pflanzenschutz fuer die Abnahme auf valeo_probe: synthetischer BVL-Stand, drei Artikel mit Kennnummer.

Setzt ``seed.py`` voraus, wiederholbar. Alle Daten sind erfunden (SYN...), der Datenstand ist ``synthetisch``; die
Masken zeigen ihn nur ueber den Abnahme-Server. Aufruf aus der Wurzel des Arbeitsbaums.
"""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "tests"))

import sqlalchemy as sa  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

T = os.environ.get("ABNAHME_MANDANT", "abnahme")
url = sa.engine.make_url(os.environ["DATABASE_URL"])
if url.database != "valeo_probe":
    sys.exit(f"Nur valeo_probe, nicht {url.database}.")
engine = sa.create_engine(url, poolclass=sa.pool.NullPool, connect_args={"application_name": "agent:abnahme"})

from app.services import artikel_kennungen, psm_stamm  # noqa: E402
from test_psm_stamm import _holen, _stand_2  # noqa: E402

ARTIKEL = {"SYN-PSM-1": ("Synthofungin 5 l", "SYN001-00"), "SYN-PSM-2": ("Synthoherb 10 l", "SYN002-00"),
           "SYN-PSM-3": ("Synthofungin Duo 5 l", "SYN003-00")}
with Session(engine) as db:
    stand = psm_stamm.importieren(db, T, "abnahme", holen=_holen(_stand_2()), synthetisch=True)
    ids = {}
    for nr, (name, kennr) in ARTIKEL.items():
        ids[nr] = f"{T}-{nr}"
        neu = db.execute(sa.text(
            "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, sales_price, category, "
            "is_active) VALUES (:id, :t, :nr, :n, 'Stk', 120, 'Pflanzenschutz', true) ON CONFLICT DO NOTHING "
            "RETURNING id"), {"id": ids[nr], "t": T, "nr": nr, "n": name}).first()
        if neu:
            artikel_kennungen.anlegen(db, T, ids[nr], "bvl_kennnummer", kennr, "abnahme")
    db.commit()
print(json.dumps({"stand": str(stand["stand"]), "artikel": ids}))
