"""Ops-Notifier: sendet Eskalationen an Teams/Webhook (optional)."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


async def notify_ops(summary: str, details: dict[str, Any] | None = None) -> None:
    """Sende eine kurze Notifikation an den konfigurierten Kanal (Teams/Webhook)."""
    if not settings.TEAMS_WEBHOOK_URL:
        logger.info("Ops-Notify: %s | %s", summary, details or {})
        return
    payload = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "contentUrl": None,
                "content": {
                    "$schema": "https://adaptivecards.io/schemas/adaptive-card.json",
                    "type": "AdaptiveCard",
                    "version": "1.4",
                    "body": [
                        {"type": "TextBlock", "text": "VALEO Inventory - Auto-Remediation", "weight": "bolder"},
                        {"type": "TextBlock", "text": summary, "wrap": True},
                        {
                            "type": "FactSet",
                            "facts": [{"title": k, "value": str(v)} for k, v in (details or {}).items()],
                        },
                    ],
                },
            }
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(settings.TEAMS_WEBHOOK_URL, json=payload)
            resp.raise_for_status()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Ops-Notify fehlgeschlagen: %s", exc)
