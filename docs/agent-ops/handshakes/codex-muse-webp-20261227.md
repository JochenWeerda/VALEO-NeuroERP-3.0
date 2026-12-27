---
title: MUSE – WebP-Prüfung
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-27
version: 1.0.0
description: Übergabe der Screenshot-Verarbeitung für POS und Finanzbuchhaltung.
---

# M7-MUSE-WEBP-VALIDIERUNG-20261227

Vor dem Einfügen statische WebP vollständig dekodieren. Bestehende defekte Bilder bleiben zur manuellen Prüfung unverändert. Acht lokale Tests bestanden. Im isolierten Test mit Artefakt 17985296578 aus Lauf 52113368314 waren 86 Bilder dekodierbar. 70 wurden für ein leeres Testmanifest übernommen, 16 blieben ausstehend. Keine redaktionelle Freigabe.

Nächster Schritt nach CI: Pilot für POS-Klärfälle und Rechnungstapel bestätigen und visuell prüfen. Für die Anforderung von 17:18 Uhr war noch kein Lauf auf 0388eb5 nachweisbar.
