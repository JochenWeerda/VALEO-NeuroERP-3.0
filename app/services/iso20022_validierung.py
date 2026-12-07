"""SEPA-Dateien gegen das offizielle ISO-20022-Schema pruefen (Qualitaetsprinzip 07.12.2026: Referenzvalidatoren).

Das Schema (pain.001.001.03, iso20022.org) wird mit festgeschriebener SHA-256 in einen Cache geladen
(``EINVOICE_VALIDATOR_DIR`` bzw. ``~/.cache/valeo-einvoice-validator``), nie ins Repository. Eine ungueltige Datei
wird nie ausgeliefert. Ist das Schema nicht ladbar (offline), gilt "nicht geprueft" - mit
``SEPA_VALIDIERUNG_PFLICHT=1`` (Produktion) wird dann ebenfalls nichts ausgeliefert.
"""
from __future__ import annotations

import hashlib
import os
import urllib.request
import zipfile
from functools import lru_cache
from pathlib import Path
from typing import Optional

PAIN_001_001_03 = ("https://www.iso20022.org/sites/default/files/documents/messages/pain/schemas/pain.001.001.03.zip",
                   "5de3bcf55e0937d2ea14797d6ac7d751d1d368d1e011fbe011c6a003e9139b1e", "pain.001.001.03.xsd")


def _cache() -> Path:
    return Path(os.environ.get("EINVOICE_VALIDATOR_DIR") or Path.home() / ".cache" / "valeo-einvoice-validator")


@lru_cache(maxsize=4)
def _schema(url: str, sha: str, name: str):
    from lxml import etree

    datei = _cache() / url.rsplit("/", 1)[-1]
    if not datei.exists():
        datei.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=60) as antwort:  # nosec B310 - feste https-URL von iso20022.org
            datei.write_bytes(antwort.read())
    if hashlib.sha256(datei.read_bytes()).hexdigest() != sha:
        datei.unlink()
        raise RuntimeError(f"Pruefsumme falsch fuer {datei.name}")
    with zipfile.ZipFile(datei) as z:
        return etree.XMLSchema(etree.fromstring(z.read(name)))


def pflicht() -> bool:
    return os.environ.get("SEPA_VALIDIERUNG_PFLICHT") == "1"


def pain001_fehler(xml: str | bytes) -> Optional[list[str]]:
    """Schemafehler des pain.001.001.03 (leer = gueltig); None, wenn das Schema nicht verfuegbar ist."""
    from lxml import etree

    try:
        schema = _schema(*PAIN_001_001_03)
    except (OSError, RuntimeError):
        return None  # Schema nicht ladbar - der Aufrufer entscheidet ueber "nicht geprueft"
    dokument = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    if schema.validate(dokument):
        return []
    return [f"Zeile {e.line}: {e.message}"[:300] for e in schema.error_log]


def pruefe_pain001(xml: str | bytes) -> None:
    """Wirft, wenn die Datei nicht schemakonform ist (oder ungeprueft bleibt, wo die Pruefung Pflicht ist)."""
    from app.core.exceptions import ValidationFailedError

    fehler = pain001_fehler(xml)
    if fehler is None and pflicht():
        raise ValidationFailedError("SEPA-Datei nicht erzeugt: ISO-20022-Schema nicht verfuegbar.")
    if fehler:
        raise ValidationFailedError("SEPA-Datei nicht schemakonform (ISO 20022 pain.001.001.03): " + "; ".join(fehler[:5]))
