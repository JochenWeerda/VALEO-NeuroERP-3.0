---
title: AI Engineering Metrics
type: reference
audience: [entwickler, ki-agent, product]
owner: Cursor
status: aktiv
last_reviewed: 2026-12-12
version: 3.0.0
generated: 2026-12-12
---

# AI Engineering Metrics

> **Automatisch generiert** · Daten seit: `2026-09-13` · Stand: `2026-12-12`

## Überblick

| Kennzahl | Wert |
|---|---|
| Slices gesamt | **364** |
| Slices abgeschlossen | **320** (88 %) |
| Mit externen Gates | 229 |
| Ohne Doku-Dateien | 89 |
| Slices ohne Cycle-Time (kein Claim-Commit) | 364 |

## Cycle Time

| Metrik | Wert |
|---|---|
| Median | **n/a** |
| P90 | **n/a** |

!!! info "Interpretation"
    Cycle Time = Zeit zwischen `chore: claim <SLICE-ID>` und dem ersten `feat(…): <SLICE-ID>`-Commit.
    Slices ohne Claim-Commit werden nicht gezählt (häufig bei älteren Slices ohne Claim-Konvention).

## Rework-Rate

**166.9 %** der Feature-Commits werden von mindestens einem `fix`/`revert`-Commit gefolgt.

### Top Rework-Slices

| Slice | fix-Commits | Owner |
|---|---|---|
| `DESIGN-STATUS-COLORS-019` | 4 | Claude Code |
| `DESIGN-STATUS-COLORS-018` | 2 | Claude Code |
| `UIX-035` | 1 | offen |

## Langläufer (≥ P90)

| Slice | Cycle Time | Owner |
|---|---|---|
| — | — | — |

## Agent-Produktivität (Slices je Owner)

| Owner | Slices | Anteil |
|---|---|---|
| Codex | 103 | `████████████████████` |
| Cursor | 70 | `██████████████░░░░░░` |
| Claude Code | 51 | `██████████░░░░░░░░░░` |
| Claude | 44 | `█████████░░░░░░░░░░░` |
| Codex-01a0f3fc | 36 | `███████░░░░░░░░░░░░░` |
| Cursor Auto | 21 | `████░░░░░░░░░░░░░░░░` |
| claude-feed-chain | 11 | `██░░░░░░░░░░░░░░░░░░` |
| Cursor Agent | 6 | `█░░░░░░░░░░░░░░░░░░░` |
| offen | 6 | `█░░░░░░░░░░░░░░░░░░░` |
| Cursor Composer | 5 | `█░░░░░░░░░░░░░░░░░░░` |
| None | 2 | `░░░░░░░░░░░░░░░░░░░░` |
| Cursor Grok | 1 | `░░░░░░░░░░░░░░░░░░░░` |
| Cursor Cloud Agent (bc-1a18d8b2) | 1 | `░░░░░░░░░░░░░░░░░░░░` |
| Cursor Cloud Agent (bc-bf6a9f4b) | 1 | `░░░░░░░░░░░░░░░░░░░░` |
| Cursor Cloud Agent (bc-e746f00c) | 1 | `░░░░░░░░░░░░░░░░░░░░` |
| Cursor-Cloud-bc-e6058277 | 1 | `░░░░░░░░░░░░░░░░░░░░` |
| Codex -> Claude (Uebernahme nach Codex-Token-Stopp auf ausdruecklichen Auftrag) | 1 | `░░░░░░░░░░░░░░░░░░░░` |
| Claude (Fortfuehrung der Kette nach Codex-Token-Stopp) | 1 | `░░░░░░░░░░░░░░░░░░░░` |
| Codex (Umsetzung) / Claude Code (Uebernahme, Tests und Abschluss) | 1 | `░░░░░░░░░░░░░░░░░░░░` |
| unclaimed | 1 | `░░░░░░░░░░░░░░░░░░░░` |

---

*Generiert von `scripts/ai_engineering_metrics.py` + `scripts/generate_metrics_page.py`
via [AI Engineering Metrics Workflow](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/workflows/ai-engineering-metrics.yml).*
