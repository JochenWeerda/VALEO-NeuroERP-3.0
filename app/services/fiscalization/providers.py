from __future__ import annotations

import hashlib
import io
import os
import tarfile
import time
from abc import ABC, abstractmethod
from datetime import date, datetime, time as uhrzeit, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

import httpx

from .contracts import (
    DSFINVK_UST_SAETZE,
    CashPointClosingCommand,
    ExportCommand,
    FinishTransactionCommand,
    FiscalTransactionResult,
    FiscalProductReadiness,
    ProviderReadiness,
    ProviderResult,
    StartTransactionCommand,
    Umgebung,
)


def ist_produktion() -> bool:
    """Produktivsystem nach ``APP_ENV``; dort zaehlt nur eine LIVE-TSE (ADR-FIN-CASH-001, Abschnitt 1)."""
    return os.getenv("APP_ENV", "").strip().lower() in {"prod", "production"}


class FiscalProviderError(RuntimeError):
    def __init__(self, message: str, *, code: str | None = None, status: int | None = None):
        super().__init__(message)
        #: Fehlercode des Anbieters, z. B. ``E_CERTIFICATE_EXPIRED``; ``None`` bei Netzfehlern.
        self.code = code
        self.status = status


class FiscalKonfigurationsfehler(RuntimeError):
    """Fehlende oder falsche Einrichtung (Zugang, Umgebung, Freigabe) - **kein** TSE-Ausfall.

    Ein Ausfall (``FiscalProviderError``) laesst die Kasse ohne Signatur weiterverkaufen (AEAO zu Paragraf 146a,
    Abschnitt 1.14). Eine fehlende Integration darf das nicht (ADR-FIN-CASH-001): sie bricht den Vorgang ab.
    """


class FiscalProvider(ABC):
    #: Betriebsumgebung; der Fachdienst laesst in Produktion nur ``LIVE`` zu.
    umgebung: Umgebung = "LIVE"

    @abstractmethod
    def readiness(self) -> ProviderReadiness: ...

    @abstractmethod
    def start(self, command: StartTransactionCommand) -> FiscalTransactionResult: ...

    @abstractmethod
    def finish(self, command: FinishTransactionCommand) -> FiscalTransactionResult: ...

    @abstractmethod
    def cancel(self, command: FinishTransactionCommand) -> FiscalTransactionResult:
        """Belegabbruch: beendet die begonnene Transaktion ohne Umsatz (AEAO zu § 146a)."""

    @abstractmethod
    def close_cash_point(self, command: CashPointClosingCommand) -> ProviderResult: ...

    @abstractmethod
    def request_export(self, command: ExportCommand) -> ProviderResult: ...

    def tse_zertifikat(self, tss_id: str) -> Optional[dict[str, str]]:
        """Seriennummer und Zertifikat der TSE fuer ``tse.csv`` der DSFinV-K (TSE_ZERTIFIKAT_I/II).

        Anbieterneutral: ein Anbieter, der das Zertifikat abfragen kann, ueberschreibt das und liefert
        ``{"seriennummer": ..., "zertifikat": ...}`` (PEM oder Base64-DER). Ohne Abfrageweg ``None``; der Export
        nimmt dann das Zertifikat aus der gespeicherten Transaktionsantwort, sofern der Anbieter es dort mitgibt.
        """
        return None


class _HttpProvider(FiscalProvider):
    def __init__(self, *, timeout: float = 15.0, transport: httpx.BaseTransport | None = None):
        self.client = httpx.Client(timeout=timeout, transport=transport)

    def _send(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        try:
            response = self.client.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            raise FiscalProviderError(f"Provider request failed: {method} {url}: {exc}") from exc
        if response.is_error:
            code = message = None
            try:
                fehler = response.json()
                code, message = fehler.get("code"), fehler.get("message")
            except ValueError:
                pass  # Fehlerantwort ohne JSON: Status und Pfad reichen fuer die Meldung
            raise FiscalProviderError(
                f"Provider request failed: {method} {url}: {response.status_code} {code or ''} {message or ''}".strip(),
                code=code, status=response.status_code)
        return response

    def _request(self, method: str, url: str, **kwargs: Any) -> dict[str, Any]:
        response = self._send(method, url, **kwargs)
        try:
            return response.json() if response.content else {}
        except ValueError as exc:
            raise FiscalProviderError(f"Provider response is no JSON: {method} {url}") from exc


#: Zahlart der Kasse -> ``payment_type`` von SIGN DE v2 (``CASH`` bar, ``NON_CASH`` unbar).
FISKALY_ZAHLARTEN = {"CASH": "CASH", "BAR": "CASH", "NON_CASH": "NON_CASH", "KARTE": "NON_CASH", "UNBAR": "NON_CASH"}
CENT = Decimal("0.01")


def _betrag(wert: Decimal) -> str:
    return str(Decimal(wert).quantize(CENT, rounding=ROUND_HALF_UP))


def _zeitpunkt(wert: Any) -> Optional[datetime]:
    """SIGN DE v2 liefert Zeiten als Unix-Sekunden (``signature_timestamp_format`` ``unixTime``)."""
    if wert in (None, ""):
        return None
    if isinstance(wert, (int, float)) or str(wert).isdigit():
        return datetime.fromtimestamp(int(wert), tz=timezone.utc)
    return datetime.fromisoformat(str(wert).replace("Z", "+00:00"))


def zertifikat_base64(zertifikat: str | None) -> str:
    """Zertifikat als Base64 ohne PEM-Kopf und ohne Zeilenumbrueche (DSFinV-K ``TSE_ZERTIFIKAT_I/II``).

    Unlesbares bleibt leer statt halb im Export zu landen; die Vorpruefung meldet dann die fehlende Angabe.
    """
    import base64
    import binascii

    text = (zertifikat or "").strip()
    if text.startswith("-----BEGIN"):
        text = "".join(zeile.strip() for zeile in text.splitlines() if zeile.strip() and not zeile.startswith("-----"))
    else:
        text = "".join(text.split())
    if not text:
        return ""
    try:
        base64.b64decode(text, validate=True)
    except (ValueError, binascii.Error):
        return ""
    return text


def zertifikat_ablauf(zertifikat: str | None) -> Optional[datetime]:
    """Ende der Gueltigkeit des TSE-Zertifikats (``notAfter``); ``None`` ohne lesbares Zertifikat.

    Nimmt PEM und Base64-DER ohne Kopfzeilen: fiskaly SIGN DE v2 liefert ``certificate`` als nacktes Base64-DER
    (festgestellt in der TEST-Umgebung am 23.12.2026), andere Anbieter als PEM.
    """
    if not zertifikat:
        return None
    import base64
    import binascii

    from cryptography import x509

    text = zertifikat.strip()
    try:
        if text.startswith("-----BEGIN"):
            return x509.load_pem_x509_certificate(text.encode()).not_valid_after_utc
        return x509.load_der_x509_certificate(base64.b64decode(text, validate=True)).not_valid_after_utc
    except (ValueError, binascii.Error):
        return None


def zertifikat_status(ablauf: Optional[datetime], *, jetzt: datetime | None = None, warnung_tage: int = 30
                      ) -> dict[str, Any]:
    """GUELTIG, LAEUFT_AB (innerhalb der Warnfrist), ABGELAUFEN oder UNBEKANNT."""
    if ablauf is None:
        return {"status": "UNBEKANNT", "gueltig_bis": None, "resttage": None}
    rest = (ablauf - (jetzt or datetime.now(timezone.utc))).days
    status = "ABGELAUFEN" if rest < 0 else "LAEUFT_AB" if rest <= warnung_tage else "GUELTIG"
    return {"status": status, "gueltig_bis": ablauf.isoformat(), "resttage": rest}


def pruefe_tse_export(inhalt: bytes) -> dict[str, Any]:
    """Strukturpruefung des TAR-Exports nach BSI TR-03153: lesbar, ``info.csv``, Protokolle, Zertifikate.

    Ersetzt kein amtliches Pruefwerkzeug; es faengt leere, abgeschnittene oder falsche Dateien ab.
    """
    try:
        with tarfile.open(fileobj=io.BytesIO(inhalt), mode="r:*") as archiv:
            namen = [eintrag.name for eintrag in archiv.getmembers() if eintrag.isfile()]
    except (tarfile.TarError, EOFError) as exc:
        return {"gueltig": False, "fehler": f"kein lesbares TAR: {exc}", "dateien": 0}
    logs = [n for n in namen if n.lower().endswith(".log")]
    # fiskaly legt die Zertifikatskette als ``<hash>_X509.der`` ab (TEST, 23.12.2026)
    zertifikate = [n for n in namen if n.lower().endswith((".cer", ".crt", ".pem", ".der"))]
    info = any(n.rsplit("/", 1)[-1].lower() == "info.csv" for n in namen)
    fehler = [text for text, fehlt in (("info.csv fehlt", not info), ("keine Protokolldatei (.log)", not logs),
                                       ("kein Zertifikat", not zertifikate)) if fehlt]
    return {"gueltig": not fehler, "fehler": "; ".join(fehler) or None, "dateien": len(namen),
            "protokolle": len(logs), "zertifikate": len(zertifikate), "info_csv": info}


class FiskalyProvider(_HttpProvider):
    """fiskaly SIGN DE API v2 (Referenzprovider, Freigabe des Nutzers 22.12.2026).

    TEST und LIVE unterscheidet fiskaly nicht an der Adresse, sondern am Zugang: Schluessel entstehen in der
    TEST- oder LIVE-Umgebung des fiskaly HUB, Antworten tragen ``_env``. ``FISKALY_ENV`` legt die erwartete
    Umgebung fest; jede Abweichung bricht ab. LIVE-Zugaenge laufen nur in Produktion, TEST nie dort.
    """

    name = "fiskaly"

    def __init__(self, *, transport: httpx.BaseTransport | None = None):
        super().__init__(transport=transport)
        self.api_key = os.getenv("FISKALY_API_KEY", "")
        self.api_secret = os.getenv("FISKALY_API_SECRET", "")
        umgebung = os.getenv("FISKALY_ENV", "").strip().upper()
        self.umgebung = umgebung if umgebung in ("TEST", "LIVE") else ""  # type: ignore[assignment]
        self.sign_base = os.getenv(
            "FISKALY_SIGN_BASE_URL",
            "https://kassensichv-middleware.fiskaly.com/api/v2",
        ).rstrip("/")
        self.dsfinvk_base = os.getenv(
            "FISKALY_DSFINVK_BASE_URL",
            "https://dsfinvk.fiskaly.com/api/v1",
        ).rstrip("/")
        self._token: str | None = None
        self._token_bis = 0.0

    def _blocker(self) -> list[str]:
        blockers = []
        if not self.api_key:
            blockers.append("FISKALY_API_KEY fehlt")
        if not self.api_secret:
            blockers.append("FISKALY_API_SECRET fehlt")
        if not self.umgebung:
            blockers.append("FISKALY_ENV fehlt (TEST oder LIVE)")
        elif ist_produktion() and self.umgebung != "LIVE":
            blockers.append("In Produktion ist nur ein LIVE-Zugang zulaessig; TEST-Belege sind keine Kassenbelege")
        elif not ist_produktion() and self.umgebung == "LIVE":
            blockers.append("LIVE-Zugang nur auf dem Produktivsystem (APP_ENV=production)")
        return blockers

    def readiness(self) -> ProviderReadiness:
        blockers = self._blocker()
        return ProviderReadiness(
            provider="fiskaly",
            ready=not blockers,
            live=not blockers and self.umgebung == "LIVE",
            blockers=blockers,
            capabilities=["sign", "tse_export", "dsfinvk_closing", "dsfinvk_export"],
            details={"sign_base_url": self.sign_base, "dsfinvk_base_url": self.dsfinvk_base,
                     "umgebung": self.umgebung or None},
            umgebung=self.umgebung or None,
        )

    def product_readiness(self) -> list[FiscalProductReadiness]:
        common_blockers = []
        if not self.api_key:
            common_blockers.append("FISKALY_API_KEY fehlt")
        if not self.api_secret:
            common_blockers.append("FISKALY_API_SECRET fehlt")
        products = (
            (
                "submit_de",
                "SUBMIT DE",
                "FISKALY_SUBMIT_DE_CONTRACT_VERSION",
                "https://developer.fiskaly.com/api/sign-de/submission/v1",
            ),
            (
                "receipt",
                "RECEIPT",
                "FISKALY_RECEIPT_CONTRACT_VERSION",
                "https://developer.fiskaly.com/api/receipt/v1",
            ),
            (
                "safe",
                "SAFE",
                "FISKALY_SAFE_CONTRACT_VERSION",
                "https://developer.fiskaly.com/api/safe/v1",
            ),
        )
        result: list[FiscalProductReadiness] = []
        for product, label, contract_env, documentation_url in products:
            contract_version = os.getenv(contract_env, "")
            blockers = list(common_blockers)
            if not contract_version:
                blockers.append(f"{contract_env} fehlt; Produktvertrag/Lizenz nicht freigegeben")
            result.append(
                FiscalProductReadiness(
                    product=product,  # type: ignore[arg-type]
                    label=label,
                    ready=not blockers,
                    blockers=blockers,
                    details={
                        "contract_version": contract_version or None,
                        "documentation_url": documentation_url,
                        "execution_enabled": False,
                        "execution_note": (
                            "Live-Ausfuehrung benoetigt einen separat abgenommenen "
                            "OpenAPI-Vertrag und wird nicht aus geratenen Payloads erzeugt."
                        ),
                    },
                )
            )
        return result

    def _pruefe_umgebung(self, env: Any) -> None:
        if env and str(env).upper() != self.umgebung:
            raise FiscalKonfigurationsfehler(
                f"fiskaly-Zugang gehoert zur Umgebung {env}, erwartet ist {self.umgebung} (FISKALY_ENV)")

    def _headers(self) -> dict[str, str]:
        blockers = self._blocker()
        if blockers:
            raise FiscalKonfigurationsfehler("; ".join(blockers))
        if self._token is None or time.time() >= self._token_bis - 60:
            data = self._request(
                "POST",
                f"{self.sign_base}/auth",
                json={"api_key": self.api_key, "api_secret": self.api_secret},
            )
            token = str(data.get("access_token") or "")
            if not token:
                raise FiscalProviderError("fiskaly auth response has no access_token")
            self._pruefe_umgebung((data.get("access_token_claims") or {}).get("env"))
            ablauf = data.get("access_token_expires_at")
            self._token = token
            self._token_bis = float(ablauf) if ablauf else time.time() + float(data.get("access_token_expires_in") or 3600)
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    @staticmethod
    def _receipt_payload(command: StartTransactionCommand, state: str) -> dict[str, Any]:
        amounts: dict[str, Decimal] = {}
        for line in command.lines:
            # Ein unbekannter Satz wurde bis 27.10.2026 still als Normalsatz signiert.
            key = "NULL" if line.gutschein else DSFINVK_UST_SAETZE.get(line.vat_rate)  # Gutschein: nicht steuerbar
            if key is None:
                raise FiscalProviderError(f"Steuersatz {line.vat_rate} % hat keine DSFinV-K-Zuordnung")
            amounts[key] = amounts.get(key, Decimal("0")) + line.gross_amount
        zahlungen: dict[str, Decimal] = {}
        for payment in command.payments:
            art = FISKALY_ZAHLARTEN.get(payment.method.strip().upper())
            if art is None:
                raise FiscalProviderError(f"Zahlart {payment.method!r} hat keine Zuordnung zu CASH oder NON_CASH")
            zahlungen[art] = zahlungen.get(art, Decimal("0")) + payment.amount
        return {
            "client_id": command.client_id,
            "state": state,
            "schema": {
                "standard_v1": {
                    "receipt": {
                        "receipt_type": "RECEIPT",  # auch Geldbewegungen; ihre Art steht im eigenen Journal
                        "amounts_per_vat_rate": [
                            {"vat_rate": rate, "amount": _betrag(amount)} for rate, amount in amounts.items()
                        ],
                        "amounts_per_payment_type": [
                            {"payment_type": art, "amount": _betrag(amount)} for art, amount in zahlungen.items()
                        ],
                    }
                }
            },
        }

    def _result(self, transaction_id: str, state: str, data: dict[str, Any]) -> FiscalTransactionResult:
        self._pruefe_umgebung(data.get("_env"))
        signature = data.get("signature") or {}
        zaehler = signature.get("counter", data.get("signature_counter"))
        return FiscalTransactionResult(
            provider="fiskaly",
            transaction_id=transaction_id,
            state=str(data.get("state") or state),
            signature=signature.get("value"),
            signature_counter=int(zaehler) if zaehler not in (None, "") else None,
            serial_number=data.get("tss_serial_number") or (data.get("tss") or {}).get("serial_number"),
            qr_code_data=data.get("qr_code_data"),
            started_at=_zeitpunkt(data.get("time_start")),
            finished_at=_zeitpunkt(data.get("time_end")),
            provider_reference=str(data.get("_id") or transaction_id),
            raw=data,
            simulated=self.umgebung != "LIVE",
            umgebung=self.umgebung or None,
        )

    def _transaktion(self, command: StartTransactionCommand, state: str, revision: int) -> FiscalTransactionResult:
        # Revision 1 startet, Revision 2 beendet oder bricht ab; gleiche Revision mit gleichem Inhalt ist
        # idempotent (SIGN DE v2), ein wiederholter Aufruf nach Netzfehler startet keine zweite Transaktion.
        data = self._request(
            "PUT",
            f"{self.sign_base}/tss/{command.cash_register_id}/tx/{command.transaction_id}",
            params={"tx_revision": revision},
            headers=self._headers(),
            json=self._receipt_payload(command, state),
        )
        return self._result(command.transaction_id, state, data)

    def start(self, command: StartTransactionCommand) -> FiscalTransactionResult:
        return self._transaktion(command, "ACTIVE", 1)

    def finish(self, command: FinishTransactionCommand) -> FiscalTransactionResult:
        return self._transaktion(command, "FINISHED", 2)

    def cancel(self, command: FinishTransactionCommand) -> FiscalTransactionResult:
        return self._transaktion(command, "CANCELLED", 2)

    # --- TSS-Verwaltung (Einrichtung, Zertifikat) ---------------------------------------------------------------

    def tss_lesen(self, tss_id: str) -> dict[str, Any]:
        data = self._request("GET", f"{self.sign_base}/tss/{tss_id}", headers=self._headers())
        self._pruefe_umgebung(data.get("_env"))
        return data

    def zertifikat(self, tss_id: str, *, warnung_tage: int = 30) -> dict[str, Any]:
        """Gueltigkeit des TSE-Zertifikats aus dem Zertifikat der TSS (SIGN DE v2 hat kein eigenes Ablauffeld)."""
        tss = self.tss_lesen(tss_id)
        return {"tss_id": tss_id, "tss_zustand": tss.get("state"), "seriennummer": tss.get("serial_number"),
                "bsi_zertifizierung": tss.get("bsi_certification_id"),
                **zertifikat_status(zertifikat_ablauf(tss.get("certificate")), warnung_tage=warnung_tage)}

    def tse_zertifikat(self, tss_id: str) -> Optional[dict[str, str]]:
        tss = self.tss_lesen(tss_id)
        if not tss.get("certificate") or not tss.get("serial_number"):
            return None
        return {"seriennummer": str(tss["serial_number"]), "zertifikat": str(tss["certificate"])}

    def tss_einrichten(self, tss_id: str, client_id: str, seriennummer: str, admin_pin: str) -> dict[str, Any]:
        """Neue TSS bis zum Zustand INITIALIZED mit registriertem Client (Schnellstart SIGN DE v2).

        Eine LIVE-TSS ist kostenpflichtig: ohne ``FISKALY_LIVE_TSS_FREIGABE=ja`` wird keine angelegt
        (ADR-FIN-CASH-001; keine kostenpflichtigen Vertraege ohne Freigabe). Die Admin-PUK steht nur in der
        Antwort auf das Anlegen; sie wird zurueckgegeben und nirgends gespeichert.
        """
        if self.umgebung == "LIVE" and os.getenv("FISKALY_LIVE_TSS_FREIGABE", "").strip().lower() != "ja":
            raise FiscalKonfigurationsfehler("LIVE-TSS ist kostenpflichtig; Einrichtung erst mit FISKALY_LIVE_TSS_FREIGABE=ja")
        if len(admin_pin) < 6:
            raise FiscalKonfigurationsfehler("Admin-PIN braucht mindestens 6 Zeichen")
        if seriennummer != seriennummer.strip() or not seriennummer or len(seriennummer) > 70:
            raise FiscalKonfigurationsfehler("Seriennummer des Clients: 1 bis 70 Zeichen ohne Leerzeichen am Rand")
        basis = f"{self.sign_base}/tss/{tss_id}"
        angelegt = self._request("PUT", basis, headers=self._headers(), json={"metadata": {"valeo": "kasse"}})
        self._pruefe_umgebung(angelegt.get("_env"))
        puk = angelegt.get("admin_puk")
        if angelegt.get("state") == "CREATED":
            self._request("PATCH", basis, headers=self._headers(), json={"state": "UNINITIALIZED"})
        if puk:
            self._request("PATCH", f"{basis}/admin", headers=self._headers(),
                          json={"admin_puk": puk, "new_admin_pin": admin_pin})
        self._request("POST", f"{basis}/admin/auth", headers=self._headers(), json={"admin_pin": admin_pin})
        try:
            if self.tss_lesen(tss_id).get("state") != "INITIALIZED":
                self._request("PATCH", basis, headers=self._headers(), json={"state": "INITIALIZED"})
            self._request("PUT", f"{basis}/client/{client_id}", headers=self._headers(),
                          json={"serial_number": seriennummer})
        finally:
            self._request("POST", f"{basis}/admin/logout", headers=self._headers(), json={})
        return {"tss_id": tss_id, "client_id": client_id, "umgebung": self.umgebung, "admin_puk": puk,
                "zustand": self.tss_lesen(tss_id).get("state")}

    def tss_ausser_betrieb(self, tss_id: str, admin_pin: str) -> dict[str, Any]:
        """TSS endgueltig auf DISABLED setzen (nicht umkehrbar). Nur TEST: eine LIVE-TSS nimmt der Betreiber ausser
        Betrieb, mit Meldung an das Finanzamt (Paragraf 146a Abs. 4 AO)."""
        if self.umgebung != "TEST":
            raise FiscalKonfigurationsfehler("Ausserbetriebnahme hier nur fuer TEST-TSS")
        basis = f"{self.sign_base}/tss/{tss_id}"
        self._request("POST", f"{basis}/admin/auth", headers=self._headers(), json={"admin_pin": admin_pin})
        daten = self._request("PATCH", basis, headers=self._headers(), json={"state": "DISABLED"})
        return {"tss_id": tss_id, "zustand": daten.get("state")}

    # --- DSFinV-K und Export -----------------------------------------------------------------------------------

    def close_cash_point(self, command: CashPointClosingCommand) -> ProviderResult:
        data = self._request(
            "PUT",
            f"{self.dsfinvk_base}/cash_registers/{command.cash_register_id}/cash_point_closings/{command.closing_id}",
            headers=self._headers(),
            json={
                "business_date": command.business_date.isoformat(),
                "transaction_count": command.transaction_count,
                "gross_total": str(command.gross_total),
                "payments": [payment.model_dump(mode="json") for payment in command.payments],
                **command.payload,
            },
        )
        return ProviderResult(
            provider="fiskaly",
            operation="dsfinvk_closing",
            provider_reference=str(data.get("_id") or command.closing_id),
            status=str(data.get("state") or data.get("status") or "COMPLETED"),
            raw=data,
            simulated=self.umgebung != "LIVE",
        )

    @staticmethod
    def _unix(tag: date, *, ende: bool) -> int:
        return int(datetime.combine(tag, uhrzeit.max if ende else uhrzeit.min, tzinfo=timezone.utc).timestamp())

    def request_export(self, command: ExportCommand) -> ProviderResult:
        if command.export_type == "tse":
            # SIGN DE v2: leerer Rumpf, Zeitraum als Abfrageparameter in Unix-Sekunden.
            data = self._request(
                "PUT",
                f"{self.sign_base}/tss/{command.cash_register_id}/export/{command.export_id}",
                params={"start_date": self._unix(command.period_from, ende=False),
                        "end_date": self._unix(command.period_to, ende=True)},
                headers=self._headers(),
                json={},
            )
        else:
            data = self._request(
                "PUT",
                f"{self.dsfinvk_base}/cash_registers/{command.cash_register_id}/exports/{command.export_id}",
                headers=self._headers(),
                json={"start_date": command.period_from.isoformat(), "end_date": command.period_to.isoformat()},
            )
        return ProviderResult(
            provider="fiskaly",
            operation=f"{command.export_type}_export",
            provider_reference=str(data.get("_id") or command.export_id),
            status=str(data.get("state") or data.get("status") or "PENDING"),
            download_url=data.get("download_url"),
            raw=data,
            simulated=self.umgebung != "LIVE",
        )

    def tse_export_status(self, tss_id: str, export_id: str) -> dict[str, Any]:
        """Zustand des TSE-Exports: PENDING, WORKING, COMPLETED, CANCELLED oder ERROR."""
        return self._request("GET", f"{self.sign_base}/tss/{tss_id}/export/{export_id}", headers=self._headers())

    def tse_export_datei(self, tss_id: str, export_id: str) -> bytes:
        """TAR-Datei eines abgeschlossenen TSE-Exports."""
        return self._send("GET", f"{self.sign_base}/tss/{tss_id}/export/{export_id}/file",
                          headers=self._headers()).content


class SwissbitProvider(_HttpProvider):
    def __init__(self, *, gateway: bool, transport: httpx.BaseTransport | None = None):
        super().__init__(transport=transport)
        self.gateway = gateway
        self.provider_name = "swissbit_gateway" if gateway else "swissbit_cloud"
        prefix = "SWISSBIT_GATEWAY" if gateway else "SWISSBIT_CLOUD"
        self.base_url = os.getenv(f"{prefix}_BASE_URL", "").rstrip("/")
        self.api_token = os.getenv(f"{prefix}_API_TOKEN", "")
        self.contract_version = os.getenv("SWISSBIT_API_CONTRACT_VERSION", "")
        # Ohne ausdrueckliches LIVE gilt jede Swissbit-Anbindung als Test (in Produktion damit gesperrt).
        self.umgebung = "LIVE" if os.getenv("SWISSBIT_ENV", "").strip().upper() == "LIVE" else "TEST"  # type: ignore[assignment]

    def readiness(self) -> ProviderReadiness:
        blockers = []
        if not self.base_url:
            blockers.append("Swissbit Base URL fehlt")
        if not self.api_token:
            blockers.append("Swissbit API Token fehlt")
        if not self.contract_version:
            blockers.append("SWISSBIT_API_CONTRACT_VERSION fehlt; Partnerdokumentation nicht freigegeben")
        return ProviderReadiness(
            provider=self.provider_name,  # type: ignore[arg-type]
            ready=not blockers,
            live=not blockers and not self.gateway,
            blockers=blockers,
            capabilities=["sign", "tse_export"] + ([] if self.gateway else ["cloud_management"]),
            details={
                "base_url": self.base_url,
                "contract_version": self.contract_version or None,
                "mode": "hardware_gateway" if self.gateway else "cloud",
            },
        )

    def _headers(self) -> dict[str, str]:
        status = self.readiness()
        if not status.ready:
            raise FiscalProviderError("; ".join(status.blockers))
        return {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
            "X-API-Contract-Version": self.contract_version,
        }

    @staticmethod
    def _payload(command: StartTransactionCommand, state: str) -> dict[str, Any]:
        return {
            "transaction_id": command.transaction_id,
            "client_id": command.client_id,
            "cash_register_id": command.cash_register_id,
            "state": state,
            "type": command.transaction_type,
            "receipt_number": command.receipt_number,
            "lines": [line.model_dump(mode="json") for line in command.lines],
            "payments": [payment.model_dump(mode="json") for payment in command.payments],
        }

    def _transaction(self, command: StartTransactionCommand, state: str) -> FiscalTransactionResult:
        data = self._request(
            "PUT",
            f"{self.base_url}/transactions/{command.transaction_id}",
            headers=self._headers(),
            json=self._payload(command, state),
        )
        signature = data.get("signature") or {}
        return FiscalTransactionResult(
            provider=self.provider_name,  # type: ignore[arg-type]
            transaction_id=command.transaction_id,
            state=str(data.get("state") or state),
            signature=signature.get("value") or data.get("signature_value"),
            signature_counter=signature.get("counter") or data.get("signature_counter"),
            serial_number=data.get("serial_number"),
            qr_code_data=data.get("qr_code_data"),
            started_at=data.get("started_at"),
            finished_at=data.get("finished_at"),
            provider_reference=str(data.get("id") or command.transaction_id),
            raw=data,
            simulated=self.umgebung != "LIVE",
            umgebung=self.umgebung,
        )

    def start(self, command: StartTransactionCommand) -> FiscalTransactionResult:
        return self._transaction(command, "ACTIVE")

    def finish(self, command: FinishTransactionCommand) -> FiscalTransactionResult:
        return self._transaction(command, "FINISHED")

    def cancel(self, command: FinishTransactionCommand) -> FiscalTransactionResult:
        return self._transaction(command, "CANCELLED")

    def close_cash_point(self, command: CashPointClosingCommand) -> ProviderResult:
        raise FiscalProviderError(
            "Swissbit TSE stellt keinen DSFinV-K-Cash-Point-Closing-Service bereit; "
            "verwenden Sie VALEO DSFinV-K oder einen getrennten DSFinV-K-Provider"
        )

    def request_export(self, command: ExportCommand) -> ProviderResult:
        if command.export_type != "tse":
            raise FiscalProviderError("Swissbit Adapter unterstuetzt nur TSE-Exporte")
        data = self._request(
            "POST",
            f"{self.base_url}/exports",
            headers=self._headers(),
            json={
                "export_id": command.export_id,
                "cash_register_id": command.cash_register_id,
                "period_from": command.period_from.isoformat(),
                "period_to": command.period_to.isoformat(),
            },
        )
        return ProviderResult(
            provider=self.provider_name,  # type: ignore[arg-type]
            operation="tse_export",
            provider_reference=str(data.get("id") or command.export_id),
            status=str(data.get("status") or "PENDING"),
            download_url=data.get("download_url"),
            raw=data,
        )


class SimulationProvider(FiscalProvider):
    """Mock-TSE fuer lokale und CI-Tests ohne Kosten: kein Zertifikat, jeder Beleg ein Testbeleg."""

    umgebung: Umgebung = "MOCK"

    def readiness(self) -> ProviderReadiness:
        production = ist_produktion()
        return ProviderReadiness(
            umgebung="MOCK",
            provider="simulation",
            ready=not production,
            live=False,
            blockers=["Simulation ist in Produktion gesperrt"] if production else [],
            capabilities=["sign", "tse_export", "dsfinvk_closing", "dsfinvk_export"],
        )

    def _tx(self, command: StartTransactionCommand, state: str) -> FiscalTransactionResult:
        status = self.readiness()
        if not status.ready:
            raise FiscalProviderError(status.blockers[0])
        digest = hashlib.sha384(f"{command.transaction_id}:{state}".encode()).hexdigest()
        now = datetime.now(timezone.utc)
        return FiscalTransactionResult(
            provider="simulation",
            transaction_id=command.transaction_id,
            state=state,
            signature=digest,
            signature_counter=int(digest[:8], 16),
            serial_number="VALEO-EXPLICIT-SIMULATION",
            qr_code_data=f"V0;SIMULATION;{command.transaction_id};{digest[:24]}",
            started_at=now,
            finished_at=now if state in {"FINISHED", "CANCELLED"} else None,
            provider_reference=command.transaction_id,
            raw={"explicit_simulation": True},
            simulated=True,
            umgebung="MOCK",
        )

    def start(self, command: StartTransactionCommand) -> FiscalTransactionResult:
        return self._tx(command, "ACTIVE")

    def finish(self, command: FinishTransactionCommand) -> FiscalTransactionResult:
        return self._tx(command, "FINISHED")

    def cancel(self, command: FinishTransactionCommand) -> FiscalTransactionResult:
        return self._tx(command, "CANCELLED")

    def close_cash_point(self, command: CashPointClosingCommand) -> ProviderResult:
        if not self.readiness().ready:
            raise FiscalProviderError(self.readiness().blockers[0])
        return ProviderResult(
            provider="simulation",
            operation="dsfinvk_closing",
            provider_reference=command.closing_id,
            status="SIMULATED",
            raw={"explicit_simulation": True},
            simulated=True,
        )

    def request_export(self, command: ExportCommand) -> ProviderResult:
        if not self.readiness().ready:
            raise FiscalProviderError(self.readiness().blockers[0])
        return ProviderResult(
            provider="simulation",
            operation=f"{command.export_type}_export",
            provider_reference=command.export_id,
            status="SIMULATED",
            raw={"explicit_simulation": True},
            simulated=True,
        )
