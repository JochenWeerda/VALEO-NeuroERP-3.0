"""Gemeinsame Sperre des Pruefstands ``valeo_probe`` (eine Datenbank fuer alle Arbeitsbaeume, Nutzervorgabe 08.12.2026).

Der Pruefstand ist bewusst **eine** Datenbank (Docker-Speicher des Entwicklungsrechners). Wer ihr Schema aendert oder
datenbankabhaengige Tests faehrt, haelt diese Sperre: eine Datei mit PID und Arbeitsbaum im Temp-Verzeichnis.

* exklusiv: ``O_CREAT | O_EXCL`` - nur ein Halter.
* Abbruchsicher: eine Sperre, deren Prozess nicht mehr lebt, wird uebernommen (Absturz, Strg+C, getoetetes Terminal).
* verschachtelbar: setzt der aeussere Halter ``VALEO_PRUEFSTAND_SPERRE=gehalten`` (Hook -> vor_push -> pytest), sperrt
  der innere nicht erneut.

Datenbankunabhaengige Tests brauchen die Sperre nicht und laufen weiter parallel.
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Optional

SPERRE = Path(os.environ.get("TEMP") or os.environ.get("TMP") or "/tmp") / "valeo_vor_push.lock"
FRIST_S = 45 * 60
GEHALTEN = "gehalten"


def lebt(pid: int) -> bool:
    if os.name == "nt":
        ausgabe = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True,
                                 errors="replace", check=False).stdout or ""
        return str(pid) in ausgabe
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def halter(datei: Optional[Path] = None) -> Optional[str]:
    """Wer die Sperre haelt (``"<pid> <arbeitsbaum>"``) - oder None."""
    try:
        return (datei or SPERRE).read_text().strip() or None
    except OSError:
        return None


class Sperre:
    """Kontextmanager fuer den exklusiven Pruefstandzugriff."""

    def __init__(self, wer: str, *, frist_s: int = FRIST_S, melden=print, datei: Optional[Path] = None,
                 pruefe=None) -> None:
        self.wer = wer
        self.frist_s = frist_s
        self.melden = melden
        self.datei = datei or SPERRE
        self.lebt = pruefe or lebt
        self.eigene = False

    def __enter__(self) -> "Sperre":
        if os.environ.get("VALEO_PRUEFSTAND_SPERRE") == GEHALTEN:
            return self
        frist = time.monotonic() + self.frist_s
        gemeldet = False
        while True:
            try:
                fd = os.open(self.datei, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, f"{os.getpid()} {self.wer}".encode())
                os.close(fd)
                self.eigene = True
                return self
            except FileExistsError:
                inhalt = halter(self.datei) or ""
                try:
                    pid = int(inhalt.split()[0])
                except (ValueError, IndexError):
                    pid = 0
                if not pid or not self.lebt(pid):
                    self.datei.unlink(missing_ok=True)  # verwaist: Halter beendet oder abgestuerzt
                    continue
                if not gemeldet:
                    self.melden(f"  Pruefstand belegt ({inhalt}) - warte.")
                    gemeldet = True
                if time.monotonic() > frist:
                    raise SystemExit(f"Pruefstand seit {self.frist_s // 60} Minuten belegt ({inhalt}) - abgebrochen.")
                time.sleep(15)

    def __exit__(self, *_) -> None:
        if self.eigene:
            self.datei.unlink(missing_ok=True)
            self.eigene = False
