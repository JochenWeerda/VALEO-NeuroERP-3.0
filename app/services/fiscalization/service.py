from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_date_at
from app.finance.steuerschluessel import schluessel_auswahl

from .contracts import (
    DSFINVK_UST_SAETZE,
    GELDBEWEGUNGEN,
    GUTSCHEIN_AUSGABE,
    GUTSCHEIN_EINLOESUNG,
    CashPointClosingCommand,
    ExportCommand,
    FinishTransactionCommand,
    FiscalTransactionResult,
    ProviderResult,
    StartTransactionCommand,
)
from .providers import (
    FiscalKonfigurationsfehler,
    FiscalProvider,
    FiscalProviderError,
    FiskalyProvider,
    SimulationProvider,
    SwissbitProvider,
    ist_produktion,
    pruefe_tse_export,
)

_SECRET_SETTING_TOKENS = ("secret", "token", "password", "credential", "api_key", "apikey")


#: Vorgang ohne Signatur, weil die TSE nicht antwortete (AEAO zu § 146a Nr. 7: bei Ausfall weiter kassieren).
AUSFALL = "AUSFALL"

_SQL_AUSFALL_OFFEN = (
    "SELECT id::text AS id, beginn, grund, vorgaenge FROM domain_pos.pos_tse_ausfaelle "
    "WHERE tenant_id = :t AND kasse = :k AND ende IS NULL")
_SQL_AUSFALL_NEU = (
    "INSERT INTO domain_pos.pos_tse_ausfaelle (id, tenant_id, kasse, beginn, grund, vorgaenge) "
    "VALUES (CAST(:id AS uuid), :t, :k, now(), :grund, 1) "
    "ON CONFLICT (tenant_id, kasse) WHERE ende IS NULL DO UPDATE SET vorgaenge = pos_tse_ausfaelle.vorgaenge + 1")
_SQL_AUSFALL_ENDE = (
    "UPDATE domain_pos.pos_tse_ausfaelle SET ende = now() WHERE tenant_id = :t AND kasse = :k AND ende IS NULL")


class FiscalTaxRateError(ValueError):
    """Ein Positionssatz ist kein gueltiger Verkaufs-Steuerschluessel des Mandanten oder nicht nach DSFinV-K meldbar."""


class FiscalNotConfiguredError(FiscalKonfigurationsfehler):
    """Der Mandant hat keine (vollstaendige) Fiskalisierung; der Aufrufer waehlt den HTTP-Status."""


class FiscalizationService:
    def __init__(self, db: Session, tenant_id: str):
        self.db = db
        self.tenant_id = tenant_id

    def require_config(self, *required: str) -> dict[str, Any]:
        """Konfiguration des Mandanten — oder ``FiscalNotConfiguredError``, wenn sie fehlt oder ``required`` leer ist."""
        config = self.get_config()
        if not config.get("configured") or any(not config.get(key) for key in required):
            raise FiscalNotConfiguredError("Fiskalisierungsprovider ist fuer diesen Mandanten nicht konfiguriert")
        return config

    def get_config(self) -> dict[str, Any]:
        row = self.db.execute(
            text(
                """
                SELECT provider, dsfinvk_provider, cash_register_id, client_id,
                       simulation_allowed, settings, updated_at
                FROM domain_docflow.pos_fiscal_provider_configs
                WHERE tenant_id = :tenant_id
                """
            ),
            {"tenant_id": self.tenant_id},
        ).mappings().first()
        if not row:
            return {
                "provider": "simulation",
                "dsfinvk_provider": "simulation",
                "cash_register_id": None,
                "client_id": None,
                "simulation_allowed": False,
                "settings": {},
                "configured": False,
            }
        result = dict(row)
        result["configured"] = True
        result["settings"] = self._public_settings(result.get("settings") or {})
        return result

    def save_config(
        self,
        *,
        provider: str,
        dsfinvk_provider: str,
        cash_register_id: str,
        client_id: str,
        simulation_allowed: bool,
        settings: dict[str, Any],
    ) -> dict[str, Any]:
        forbidden = self._secret_paths(settings)
        if forbidden:
            raise ValueError(
                "Provider-Secrets duerfen nicht in tenantbezogenen POS-Einstellungen "
                f"gespeichert werden: {', '.join(forbidden)}"
            )
        self._kein_wechsel_am_kassentag(provider, dsfinvk_provider, cash_register_id, client_id)
        self.db.execute(
            text(
                """
                INSERT INTO domain_docflow.pos_fiscal_provider_configs
                (tenant_id, provider, dsfinvk_provider, cash_register_id, client_id,
                 simulation_allowed, settings, created_at, updated_at)
                VALUES
                (:tenant_id, :provider, :dsfinvk_provider, :cash_register_id, :client_id,
                 :simulation_allowed, CAST(:settings AS jsonb), NOW(), NOW())
                ON CONFLICT (tenant_id) DO UPDATE SET
                  provider = EXCLUDED.provider,
                  dsfinvk_provider = EXCLUDED.dsfinvk_provider,
                  cash_register_id = EXCLUDED.cash_register_id,
                  client_id = EXCLUDED.client_id,
                  simulation_allowed = EXCLUDED.simulation_allowed,
                  settings = EXCLUDED.settings,
                  updated_at = NOW()
                """
            ),
            {
                "tenant_id": self.tenant_id,
                "provider": provider,
                "dsfinvk_provider": dsfinvk_provider,
                "cash_register_id": cash_register_id,
                "client_id": client_id,
                "simulation_allowed": simulation_allowed,
                "settings": json.dumps(settings),
            },
        )
        self.db.commit()
        return self.get_config()

    def _kein_wechsel_am_kassentag(self, *neu: str) -> None:
        """Kasse und TSE wechseln nur bei geschlossener Kasse: ein Tagesabschluss hat genau eine Kasse und eine TSE."""
        alt = self.get_config()
        felder = ("provider", "dsfinvk_provider", "cash_register_id", "client_id")
        if not alt["configured"] or tuple(alt[f] for f in felder) == neu:
            return
        if self.db.execute(text("SELECT 1 FROM domain_pos.pos_tagesabschluesse WHERE tenant_id = :t "
                                "AND status <> 'ABGESCHLOSSEN' LIMIT 1"), {"t": self.tenant_id}).first():
            raise ValueError("Kasse und TSE lassen sich nur bei abgeschlossenem Kassentag wechseln.")

    @staticmethod
    def _provider(name: str) -> FiscalProvider:
        if name == "fiskaly":
            return FiskalyProvider()
        if name == "swissbit_cloud":
            return SwissbitProvider(gateway=False)
        if name == "swissbit_gateway":
            return SwissbitProvider(gateway=True)
        if name == "simulation":
            return SimulationProvider()
        raise ValueError(f"Unsupported fiscal provider: {name}")

    def provider(self, *, dsfinvk: bool = False) -> FiscalProvider:
        config = self.get_config()
        name = config["dsfinvk_provider"] if dsfinvk else config["provider"]
        if name == "simulation" and not config.get("simulation_allowed"):
            raise FiscalNotConfiguredError("Simulation ist fuer diesen Mandanten nicht freigegeben")
        provider = self._provider(name)
        # ADR-FIN-CASH-001: kein Produktivbetrieb mit Mock- oder Test-TSE, gleich was der Mandant freigibt.
        # Das ist eine fehlende Einrichtung, kein Ausfall: der Vorgang wird abgewiesen, nicht ohne Signatur gefuehrt.
        if ist_produktion() and provider.umgebung != "LIVE":
            raise FiscalNotConfiguredError(f"Produktivbetrieb nur mit LIVE-TSE; {name} laeuft als {provider.umgebung}")
        return provider

    def testbetrieb(self, config: dict[str, Any] | None = None) -> bool:
        """Wahr, solange Signatur oder DSFinV-K nicht ueber eine LIVE-TSE laufen: Testbelege, kein Buchen."""
        config = config or self.get_config()
        return any(self._provider(config[feld]).umgebung != "LIVE"
                   for feld in ("provider", "dsfinvk_provider") if config.get(feld))

    def zertifikat(self, *, warnung_tage: int = 30) -> dict[str, Any]:
        """Zertifikatsgueltigkeit der eingerichteten TSE (ADR-FIN-CASH-001: Ueberwachung ist verbindlich)."""
        config = self.require_config("cash_register_id")
        provider = self._provider(config["provider"])
        if not isinstance(provider, FiskalyProvider):
            return {"tss_id": config["cash_register_id"], "status": "UNBEKANNT", "gueltig_bis": None,
                    "resttage": None, "hinweis": f"{config['provider']} meldet kein Zertifikat"}
        return provider.zertifikat(config["cash_register_id"], warnung_tage=warnung_tage)

    def tse_zertifikate(self) -> dict[str, str]:
        """Zertifikate der eingerichteten TSE je Seriennummer fuer den DSFinV-K-Export (anbieterneutral).

        Ergaenzend: ohne Einrichtung oder ohne Antwort des Anbieters leer; der Export nimmt dann, was die
        gespeicherten Transaktionsantworten mitbringen.
        """
        config = self.get_config()
        tss_id = config.get("cash_register_id")
        if not config.get("configured") or not tss_id:
            return {}
        try:
            angabe = self._provider(config["provider"]).tse_zertifikat(tss_id)
        except (FiscalProviderError, FiscalKonfigurationsfehler, ValueError):
            return {}
        if not angabe:
            return {}
        return {angabe["seriennummer"]: angabe["zertifikat"]}

    def kassenmeldung(self) -> dict[str, Any]:
        """Meldedatensatz nach Paragraf 146a Abs. 4 AO fuer ELSTER (Uebermittlung durch den Mandanten)."""
        from app.services.fiscalization.meldung import kassenmeldung

        config = self.require_config("cash_register_id")
        provider = self._provider(config["provider"])
        tse: dict[str, Any] = {}
        if isinstance(provider, FiskalyProvider):
            try:
                tse = provider.zertifikat(config["cash_register_id"])
            except (FiscalProviderError, FiscalKonfigurationsfehler):
                # Ergaenzend: ohne Antwort des Providers fehlen Seriennummer und BSI-ID, die Meldung nennt sie.
                tse = {}
        return kassenmeldung(self.db, self.tenant_id, config, umgebung=provider.umgebung, tse=tse)

    def readiness(self) -> dict[str, Any]:
        config = self.get_config()
        sign = self._provider(config["provider"]).readiness()
        dsfinvk = self._provider(config["dsfinvk_provider"]).readiness()
        config_blockers = []
        if not config["configured"]:
            config_blockers.append("Mandant hat noch keine Fiskalisierungskonfiguration")
        if not config.get("cash_register_id"):
            config_blockers.append("Kassen-/TSS-ID fehlt")
        if not config.get("client_id"):
            config_blockers.append("Client-ID fehlt")
        if config["provider"] == "simulation" and not config.get("simulation_allowed"):
            sign.ready = False
            sign.blockers.append("Mandantenkonfiguration erlaubt keine Simulation")
        if config["dsfinvk_provider"] == "simulation" and not config.get("simulation_allowed"):
            dsfinvk.ready = False
            dsfinvk.blockers.append("Mandantenkonfiguration erlaubt keine Simulation")
        for status in (sign, dsfinvk):
            if ist_produktion() and status.umgebung != "LIVE" and status.ready:
                status.ready = False
                status.blockers.append("Produktivbetrieb nur mit LIVE-TSE")
        products = FiskalyProvider().product_readiness()
        return {
            "configured": config["configured"],
            "config_blockers": config_blockers,
            "sign": sign.model_dump(mode="json"),
            "dsfinvk": dsfinvk.model_dump(mode="json"),
            "products": [product.model_dump(mode="json") for product in products],
            "ready": not config_blockers and sign.ready and dsfinvk.ready,
            "testbetrieb": config["configured"] and self.testbetrieb(config),
        }

    @classmethod
    def _secret_paths(cls, value: Any, prefix: str = "settings") -> list[str]:
        if isinstance(value, dict):
            paths: list[str] = []
            for key, nested in value.items():
                path = f"{prefix}.{key}"
                if any(token in str(key).lower() for token in _SECRET_SETTING_TOKENS):
                    paths.append(path)
                paths.extend(cls._secret_paths(nested, path))
            return paths
        if isinstance(value, list):
            paths = []
            for index, nested in enumerate(value):
                paths.extend(cls._secret_paths(nested, f"{prefix}[{index}]"))
            return paths
        return []

    @classmethod
    def _public_settings(cls, settings: dict[str, Any]) -> dict[str, Any]:
        return {
            key: value
            for key, value in settings.items()
            if not cls._secret_paths({key: value}, prefix="settings")
        }

    def check_vat_rates(self, command: StartTransactionCommand) -> None:
        """Signiert wird nur ein Satz, den ein gueltiger Verkaufs-Steuerschluessel des Mandanten fuehrt.

        Saetze sind laender- und mandantenbezogen und kommen aus ``domain_erp.tax_keys`` — nie vom Client.
        """
        if command.transaction_type in GELDBEWEGUNGEN:
            return  # Bargeld ohne Umsatz traegt keine Steuer
        saetze = {line.vat_rate for line in command.lines if not line.gutschein}  # Gutscheine: nicht steuerbar
        if not saetze:
            return
        nicht_meldbar = sorted(satz for satz in saetze if satz not in DSFINVK_UST_SAETZE)
        if nicht_meldbar:
            raise FiscalTaxRateError(
                f"Steuersatz {nicht_meldbar[0].normalize():f} % kann an der Kasse nicht signiert werden.")
        gueltig = {wahl.steuersatz for wahl in schluessel_auswahl(self.db, self.tenant_id, "verkauf")}
        ohne_schluessel = sorted(saetze - gueltig)
        if ohne_schluessel:
            raise FiscalTaxRateError(
                f"Steuersatz {ohne_schluessel[0].normalize():f} % hat keinen gueltigen Verkaufs-Steuerschluessel.")

    def start(self, command: StartTransactionCommand, *, bei_ausfall: bool = False) -> FiscalTransactionResult:
        """TSE-Transaktion beginnen. ``bei_ausfall``: antwortet die TSE nicht, wird der Vorgang ohne Signatur
        als ``AUSFALL`` festgehalten statt abgewiesen (Verkauf und Ruecknahme; Bargeldbewegungen nie)."""
        existing = self.stored_transaction(command.transaction_id)
        if existing and existing["state"] in {"ACTIVE", "FINISHED", AUSFALL}:
            return self._stored_result(existing)
        self.check_vat_rates(command)
        try:
            result = self.provider().start(command)
        except FiscalProviderError as grund:
            if not bei_ausfall:
                raise
            return self._ausfall(command, str(grund), beendet=False)
        self._persist_transaction(command, result)
        self._ausfall_beenden(command.cash_register_id)
        self.db.commit()
        return result

    def finish(self, command: FinishTransactionCommand, *, bei_ausfall: bool = False) -> FiscalTransactionResult:
        """TSE-Transaktion abschliessen. Ein Vorgang, der im Ausfall begann, bleibt ohne Signatur: eine spaetere
        Signatur truege eine falsche Beginnzeit."""
        existing = self.stored_transaction(command.transaction_id)
        if existing and existing["state"] == "FINISHED":
            return self._stored_result(existing)
        self.check_vat_rates(command)
        if existing and existing["state"] == AUSFALL:
            return self._ausfall(command, (existing["provider_response"] or {}).get("ausfall") or "TSE ausgefallen",
                                 beendet=True, zaehlen=False)
        try:
            result = self.provider().finish(command)
        except FiscalProviderError as grund:
            if not bei_ausfall:
                raise
            return self._ausfall(command, str(grund), beendet=True)
        self._persist_transaction(command, result)
        self._ausfall_beenden(command.cash_register_id)
        self.db.commit()
        return result

    def cancel(self, command: FinishTransactionCommand) -> FiscalTransactionResult:
        """Belegabbruch: Transaktion ohne Umsatz beenden. Ein abgeschlossener Bon wird nicht abgebrochen.
        Begann der Bon im Ausfall oder antwortet die TSE nicht, wird der Abbruch ohne Signatur festgehalten."""
        existing = self.stored_transaction(command.transaction_id)
        if existing and existing["state"] == "CANCELLED":
            return self._stored_result(existing)
        if existing and (existing["state"] == "FINISHED" or (existing["state"] == AUSFALL and existing["finished_at"])):
            raise ValueError("Der Bon ist bereits signiert und kann nur storniert werden.")
        leer = command.model_copy(update={"lines": [], "payments": []})
        try:
            if existing and existing["state"] == AUSFALL:
                raise FiscalProviderError("Bon begann im TSE-Ausfall")
            result = self.provider().cancel(leer)
        except FiscalProviderError as grund:
            result = self._ohne_signatur(leer, "CANCELLED", str(grund), beendet=True)
        self._persist_transaction(leer, result)
        self.db.commit()
        return result

    def nachtragen(self, command: FinishTransactionCommand, *, beginn: datetime, geschaeftstag: date,
                   grund: str) -> FiscalTransactionResult:
        """Notbon ohne Netz: Vorgang ohne Signatur mit seiner Verkaufszeit festhalten; ohne Commit (der Aufrufer
        schreibt Beleg und Vorgang gemeinsam fest). Eine Wiederholung aendert nichts."""
        existing = self.stored_transaction(command.transaction_id)
        if existing:
            return self._stored_result(existing)
        self.check_vat_rates(command)
        result = FiscalTransactionResult(
            provider=self.get_config()["provider"], transaction_id=command.transaction_id, state=AUSFALL,
            started_at=beginn, finished_at=beginn, raw={"ausfall": grund[:300], "notbetrieb": True})
        self._persist_transaction(command, result, geschaeftstag)
        return result

    def ausfall_offen(self, cash_register_id: str) -> dict[str, Any] | None:
        """Laufender TSE-Ausfall der Kasse: seit wann, warum, wie viele Vorgaenge ohne Signatur."""
        zeile = self.db.execute(text(_SQL_AUSFALL_OFFEN), {"t": self.tenant_id, "k": cash_register_id}).mappings().first()
        return dict(zeile) if zeile else None

    def _ohne_signatur(self, command: StartTransactionCommand, state: str, grund: str, *, beendet: bool
                       ) -> FiscalTransactionResult:
        existing = self.stored_transaction(command.transaction_id)
        jetzt = datetime.now(timezone.utc)
        return FiscalTransactionResult(
            provider=self.get_config()["provider"], transaction_id=command.transaction_id, state=state,
            started_at=existing["started_at"] if existing else jetzt, finished_at=jetzt if beendet else None,
            raw={"ausfall": grund[:300]})

    def _ausfall(self, command: StartTransactionCommand, grund: str, *, beendet: bool, zaehlen: bool = True
                 ) -> FiscalTransactionResult:
        """Vorgang ohne Signatur festhalten und den Ausfallzeitraum der Kasse beginnen oder fortschreiben."""
        result = self._ohne_signatur(command, AUSFALL, grund, beendet=beendet)
        self._persist_transaction(command, result)
        if zaehlen:
            self.db.execute(text(_SQL_AUSFALL_NEU), {"id": str(uuid4()), "t": self.tenant_id,
                                                      "k": command.cash_register_id, "grund": grund[:300]})
        self.db.commit()
        return result

    def _ausfall_beenden(self, cash_register_id: str) -> None:
        self.db.execute(text(_SQL_AUSFALL_ENDE), {"t": self.tenant_id, "k": cash_register_id})

    def close_cash_point(self, command: CashPointClosingCommand) -> ProviderResult:
        row = self.db.execute(
            text(
                """
                SELECT provider_response, provider, provider_reference, status, simulated
                FROM domain_docflow.pos_fiscal_closings
                WHERE tenant_id = :tenant_id AND closing_id = :closing_id
                """
            ),
            {"tenant_id": self.tenant_id, "closing_id": command.closing_id},
        ).mappings().first()
        if row and row["status"] in {"COMPLETED", "ACCEPTED", "SIMULATED"}:
            return ProviderResult(
                provider=row["provider"],
                operation="dsfinvk_closing",
                provider_reference=row["provider_reference"],
                status=row["status"],
                raw=row["provider_response"] or {},
                simulated=bool(row["simulated"]),
            )
        result = self.provider(dsfinvk=True).close_cash_point(command)
        self.db.execute(
            text(
                """
                INSERT INTO domain_docflow.pos_fiscal_closings
                (id, tenant_id, closing_id, provider, provider_reference, cash_register_id,
                 terminal_id, business_date, transaction_count, gross_total, status,
                 provider_response, simulated, created_at, updated_at)
                VALUES
                (:id, :tenant_id, :closing_id, :provider, :provider_reference, :cash_register_id,
                 :terminal_id, :business_date, :transaction_count, :gross_total, :status,
                 CAST(:provider_response AS jsonb), :simulated, NOW(), NOW())
                ON CONFLICT (tenant_id, closing_id) DO UPDATE SET
                  provider = EXCLUDED.provider,
                  provider_reference = EXCLUDED.provider_reference,
                  status = EXCLUDED.status,
                  provider_response = EXCLUDED.provider_response,
                  simulated = EXCLUDED.simulated,
                  updated_at = NOW()
                """
            ),
            {
                "id": str(uuid4()),
                "tenant_id": self.tenant_id,
                "closing_id": command.closing_id,
                "provider": result.provider,
                "provider_reference": result.provider_reference,
                "cash_register_id": command.cash_register_id,
                "terminal_id": command.terminal_id,
                "business_date": command.business_date,
                "transaction_count": command.transaction_count,
                "gross_total": command.gross_total,
                "status": result.status,
                "provider_response": json.dumps(result.raw),
                "simulated": result.simulated,
            },
        )
        self.db.commit()
        return result

    def request_export(self, command: ExportCommand) -> ProviderResult:
        result = self.provider(dsfinvk=command.export_type == "dsfinvk").request_export(command)
        self.db.execute(
            text(
                """
                INSERT INTO domain_docflow.pos_fiscal_exports
                (id, tenant_id, export_id, export_type, provider, provider_reference,
                 cash_register_id, period_from, period_to, status, download_url,
                 provider_response, simulated, created_at, updated_at)
                VALUES
                (:id, :tenant_id, :export_id, :export_type, :provider, :provider_reference,
                 :cash_register_id, :period_from, :period_to, :status, :download_url,
                 CAST(:provider_response AS jsonb), :simulated, NOW(), NOW())
                ON CONFLICT (tenant_id, export_id) DO UPDATE SET
                  status = EXCLUDED.status,
                  download_url = EXCLUDED.download_url,
                  provider_response = EXCLUDED.provider_response,
                  updated_at = NOW()
                """
            ),
            {
                "id": str(uuid4()),
                "tenant_id": self.tenant_id,
                "export_id": command.export_id,
                "export_type": command.export_type,
                "provider": result.provider,
                "provider_reference": result.provider_reference,
                "cash_register_id": command.cash_register_id,
                "period_from": command.period_from,
                "period_to": command.period_to,
                "status": result.status,
                "download_url": result.download_url,
                "provider_response": json.dumps(result.raw),
                "simulated": result.simulated,
            },
        )
        self.db.commit()
        return result

    def export_pruefen(self, export_id: str) -> dict[str, Any]:
        """Stand eines TSE-Exports beim Anbieter; ist er fertig, wird die TAR-Datei geladen und geprueft.

        Die Datei wird nicht gespeichert: Aufbewahrungspflichtig ist sie beim Anbieter und im Export des Pruefers;
        hier steht nur das Ergebnis der Pruefung am Exportsatz.
        """
        satz = self.db.execute(text(
            "SELECT export_type, provider, cash_register_id, simulated, provider_response "
            "FROM domain_docflow.pos_fiscal_exports WHERE tenant_id = :t AND export_id = :e"),
            {"t": self.tenant_id, "e": export_id}).mappings().first()
        if satz is None:
            raise ValueError(f"Export {export_id} ist unbekannt")
        if satz["export_type"] != "tse":
            raise ValueError("Geprueft wird hier nur der TSE-Export; DSFinV-K prueft das amtliche Werkzeug")
        if satz["simulated"] and satz["provider"] == "simulation":
            return {"export_id": export_id, "status": "SIMULATED", "gueltig": None,
                    "fehler": "Simulierter Export ohne Datei"}
        provider = self._provider(satz["provider"])
        if not isinstance(provider, FiskalyProvider):
            raise ValueError(f"{satz['provider']} liefert keinen pruefbaren TSE-Export")
        stand = provider.tse_export_status(satz["cash_register_id"], export_id)
        status = str(stand.get("state") or "PENDING")
        ergebnis: dict[str, Any] = {"export_id": export_id, "status": status}
        if status == "COMPLETED":
            ergebnis.update(pruefe_tse_export(provider.tse_export_datei(satz["cash_register_id"], export_id)))
        antwort = dict(satz["provider_response"] or {}) | {"pruefung": ergebnis}
        self.db.execute(text(
            "UPDATE domain_docflow.pos_fiscal_exports SET status = :s, provider_response = CAST(:r AS jsonb), "
            "updated_at = NOW() WHERE tenant_id = :t AND export_id = :e"),
            {"s": status, "r": json.dumps(antwort, default=str), "t": self.tenant_id, "e": export_id})
        self.db.commit()
        return ergebnis

    def daily_summary(self, business_date: date, terminal_id: str | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {"tenant_id": self.tenant_id, "business_date": business_date,
                                  "geld": list(GELDBEWEGUNGEN), "ausgabe": GUTSCHEIN_AUSGABE,
                                  "einloesung": GUTSCHEIN_EINLOESUNG}  # kein Umsatz, aber auch sie muessen signiert sein
        terminal_clause = ""
        if terminal_id:
            params["terminal_id"] = terminal_id
            terminal_clause = "AND terminal_id = :terminal_id"
        row = self.db.execute(
            text(
                f"""
                SELECT COUNT(*) FILTER (WHERE transaction_type <> ALL(:geld)) AS transaction_count,
                       COALESCE(SUM(gross_total) FILTER (WHERE transaction_type <> ALL(:geld)), 0) AS gross_total,
                       COALESCE(SUM((payment_breakdown->>'BAR')::numeric)
                         FILTER (WHERE transaction_type <> ALL(:geld)), 0) AS cash_total,
                       COALESCE(SUM((payment_breakdown->>'KARTE')::numeric)
                         FILTER (WHERE transaction_type <> ALL(:geld)), 0) AS card_total,
                       COUNT(*) FILTER (WHERE state NOT IN ('FINISHED', 'CANCELLED', 'AUSFALL')
                                         OR (state = 'AUSFALL' AND finished_at IS NULL)) AS incomplete_count,
                       COUNT(*) FILTER (WHERE state = 'AUSFALL' AND finished_at IS NOT NULL) AS ausfall_count,
                       COALESCE(SUM((vat_breakdown->>:ausgabe)::numeric), 0) AS gutscheine_ausgegeben,
                       -COALESCE(SUM((vat_breakdown->>:einloesung)::numeric), 0) AS gutscheine_eingeloest
                FROM domain_docflow.pos_fiscal_transactions
                WHERE tenant_id = :tenant_id
                  AND business_date = :business_date
                  {terminal_clause}
                """  # nosec B608  # reviewed-safe: SQL-Fragmente sind Code-Literale, Werte sind gebunden
            ),
            params,
        ).mappings().one()
        summary = dict(row)
        # Brutto je Satz ueber alle Vorgaenge des Tages; ``gross_by_rate_total`` deckt sich nur dann mit
        # ``gross_total``, wenn jeder Vorgang seine Saetze kennt (Altvorgaenge vor dem 19.11.2026 nicht).
        saetze = self.db.execute(
            text(
                f"""
                SELECT satz.key AS satz, COALESCE(SUM(satz.value::numeric), 0) AS brutto
                FROM domain_docflow.pos_fiscal_transactions t, jsonb_each_text(t.vat_breakdown) AS satz
                WHERE t.tenant_id = :tenant_id
                  AND t.business_date = :business_date AND t.transaction_type <> ALL(:geld)
                  AND satz.key NOT IN (:ausgabe, :einloesung)
                  {terminal_clause}
                GROUP BY satz.key
                """  # nosec B608  # reviewed-safe: SQL-Fragmente sind Code-Literale, Werte sind gebunden
            ),
            params,
        ).mappings().all()
        summary["gross_by_rate"] = {Decimal(str(r["satz"])): Decimal(str(r["brutto"])) for r in saetze}
        summary["gross_by_rate_total"] = sum(summary["gross_by_rate"].values(), Decimal("0"))
        return summary

    def stored_transaction(self, transaction_id: str) -> Any:
        return self.db.execute(
            text(
                """
                SELECT *
                FROM domain_docflow.pos_fiscal_transactions
                WHERE tenant_id = :tenant_id AND transaction_id = :transaction_id
                """
            ),
            {"tenant_id": self.tenant_id, "transaction_id": transaction_id},
        ).mappings().first()

    @staticmethod
    def _stored_result(row: Any) -> FiscalTransactionResult:
        return FiscalTransactionResult(
            provider=row["provider"],
            transaction_id=row["transaction_id"],
            state=row["state"],
            signature=row["signature"],
            signature_counter=row["signature_counter"],
            serial_number=row["serial_number"],
            qr_code_data=row["qr_code_data"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            provider_reference=row["provider_reference"],
            raw=row["provider_response"] or {},
            simulated=bool(row["simulated"]),
        )

    def _persist_transaction(
        self,
        command: StartTransactionCommand,
        result: FiscalTransactionResult,
        geschaeftstag: date | None = None,
    ) -> None:
        payment_breakdown: dict[str, Decimal] = {}
        for payment in command.payments:
            normalized_method = {
                "CASH": "BAR",
                "NON_CASH": "KARTE",
                "INTERNAL": "B2B",
            }.get(payment.method.upper(), payment.method.upper())
            payment_breakdown[normalized_method] = (
                payment_breakdown.get(normalized_method, Decimal("0")) + payment.amount
            )
        gross_total = sum((line.gross_amount for line in command.lines), Decimal("0"))
        # Brutto je Umsatzsteuersatz (wie die TSE ihn meldet): der Tagesabschluss bucht daraus Erloes und Steuer.
        vat_breakdown: dict[str, Decimal] = {}
        for line in command.lines:
            satz = line.satz_schluessel
            vat_breakdown[satz] = vat_breakdown.get(satz, Decimal("0")) + line.gross_amount
        now = datetime.now(timezone.utc)
        self.db.execute(
            text(
                """
                INSERT INTO domain_docflow.pos_fiscal_transactions
                (id, tenant_id, transaction_id, provider, provider_reference, terminal_id,
                 cash_register_id, client_id, business_date, transaction_type, state,
                 receipt_number, gross_total, payment_breakdown, vat_breakdown, signature,
                 signature_counter, serial_number, qr_code_data, started_at, finished_at,
                 provider_response, simulated, created_at, updated_at)
                VALUES
                (:id, :tenant_id, :transaction_id, :provider, :provider_reference, :terminal_id,
                 :cash_register_id, :client_id, :business_date, :transaction_type, :state,
                 :receipt_number, :gross_total, CAST(:payment_breakdown AS jsonb), CAST(:vat_breakdown AS jsonb), :signature,
                 :signature_counter, :serial_number, :qr_code_data, :started_at, :finished_at,
                 CAST(:provider_response AS jsonb), :simulated, NOW(), NOW())
                ON CONFLICT (tenant_id, transaction_id) DO UPDATE SET
                  state = EXCLUDED.state,
                  -- Der Bon beginnt mit der ersten Position; Betrag, Zahlung und Nummer stehen erst am Ende fest.
                  gross_total = EXCLUDED.gross_total,
                  payment_breakdown = EXCLUDED.payment_breakdown,
                  receipt_number = COALESCE(EXCLUDED.receipt_number, pos_fiscal_transactions.receipt_number),
                  vat_breakdown = EXCLUDED.vat_breakdown,
                  provider_reference = EXCLUDED.provider_reference,
                  signature = EXCLUDED.signature,
                  signature_counter = EXCLUDED.signature_counter,
                  serial_number = EXCLUDED.serial_number,
                  qr_code_data = EXCLUDED.qr_code_data,
                  finished_at = EXCLUDED.finished_at,
                  provider_response = EXCLUDED.provider_response,
                  updated_at = NOW()
                """
            ),
            {
                "id": str(uuid4()),
                "tenant_id": self.tenant_id,
                "transaction_id": command.transaction_id,
                "provider": result.provider,
                "provider_reference": result.provider_reference,
                "terminal_id": command.terminal_id,
                "cash_register_id": command.cash_register_id,
                "client_id": command.client_id,
                # Betriebszeitzone, nicht UTC; ein nachgereichter Notbon zaehlt zum Kassentag, der ihn aufnimmt
                "business_date": geschaeftstag or business_date_at(result.started_at or now),
                "transaction_type": command.transaction_type,
                "state": result.state,
                "receipt_number": command.receipt_number,
                "gross_total": gross_total,
                "payment_breakdown": json.dumps({key: str(value) for key, value in payment_breakdown.items()}),
                "vat_breakdown": json.dumps({key: str(value) for key, value in vat_breakdown.items()}),
                "signature": result.signature,
                "signature_counter": result.signature_counter,
                "serial_number": result.serial_number,
                "qr_code_data": result.qr_code_data,
                "started_at": result.started_at or now,
                "finished_at": result.finished_at,
                "provider_response": json.dumps(result.raw),
                "simulated": result.simulated,
            },
        )
