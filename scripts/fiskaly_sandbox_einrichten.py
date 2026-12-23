"""Sandbox-TSS bei fiskaly einrichten (SIGN DE v2, nur Umgebung TEST, kostenlos).

Aufruf mit Sandbox-Zugang aus der Umgebung, nie als Argument::

    FISKALY_ENV=TEST FISKALY_API_KEY=... FISKALY_API_SECRET=... python scripts/fiskaly_sandbox_einrichten.py

Ausgabe: TSS-ID und Client-ID fuer die Fiskalisierungskonfiguration der Kasse (``cash_register_id``,
``client_id``) sowie Admin-PIN und Admin-PUK. PIN und PUK stehen nur in dieser Ausgabe; sie gehoeren in den
Passwortspeicher, nicht ins Repository und nicht in die Datenbank.
"""
from __future__ import annotations

import json
import os
import secrets
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.fiscalization.providers import FiscalProviderError, FiskalyProvider  # noqa: E402


def main() -> int:
    if os.getenv("FISKALY_ENV", "").upper() != "TEST":
        print("Nur fuer die Sandbox: FISKALY_ENV=TEST setzen. Eine LIVE-TSS ist kostenpflichtig.", file=sys.stderr)
        return 2
    provider = FiskalyProvider()
    tss_id, client_id, pin = str(uuid.uuid4()), str(uuid.uuid4()), secrets.token_hex(6)
    try:
        ergebnis = provider.tss_einrichten(tss_id, client_id, f"VALEO-{client_id[:8]}", pin)
        zertifikat = provider.zertifikat(tss_id)
    except FiscalProviderError as exc:
        print(f"Einrichtung fehlgeschlagen: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({**ergebnis, "admin_pin": pin, "zertifikat": zertifikat}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
