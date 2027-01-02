# A00 – Bestandsmatrix und F24-Prüfauftrag

Basis [0ef76f0](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/commit/0ef76f0) · [Gesamtmodell](gesamtmodell.md) · [#649](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/issues/649)

Die Links zeigen Einstiegspunkte für die Prüfung. Testdateien sind Kandidaten. Keine Zeile bestätigt, dass die Gegenprobe bereits implementiert oder bestanden ist. Die Nummern links stammen aus dem Fachkatalog. Für F0–F23 fehlt in #649 die einzeln nummerierte Ausgangsliste. Bis zum Quellenabgleich bleiben alle 24 externen Zuordnungen ungeklärt.

| Fachpaket | Zielpaket | API-Modul | Testdatei | Noch nachzuweisen |
|---|---|---|---|---|
| [01-organisation](work-packages/01-organisation.md) | A01 | [feeding_core](../../../app/api/v1/endpoints/feeding_core.py) | [feeding_business_core](../../../tests/test_feeding_business_core.py) | Betriebswechsel ohne fremde Standorte |
| [02-tiergruppen](work-packages/02-tiergruppen.md) | A01 | [feeding_herd_history](../../../app/api/v1/endpoints/feeding_herd_history.py) | [feeding_herd_snapshots_api](../../../tests/test_feeding_herd_snapshots_api.py) | Gruppenzuordnung zum Stichtag |
| [03-einheiten](work-packages/03-einheiten.md) | A02 | [rations_reference_data](../../../app/api/v1/endpoints/rations_reference_data.py) | [feeding_reference_data](../../../tests/test_feeding_reference_data.py) | FM/TM mit abweichender Restfeuchte |
| [04-futtermittel](work-packages/04-futtermittel.md) | A02 | [feeding_feed_catalog](../../../app/api/v1/endpoints/feeding_feed_catalog.py) | [feeding_feed_catalog_api](../../../tests/test_feeding_feed_catalog_api.py) | Betriebsfutter und Referenzkatalog trennen |
| [05-analysen](work-packages/05-analysen.md) | A02 | [feeding_feed_analyses](../../../app/api/v1/endpoints/feeding_feed_analyses.py) | [feeding_feed_analysis_api](../../../tests/test_feeding_feed_analysis_api.py) | Fremde Probe und veraltete Analyse |
| [06-bedarf](work-packages/06-bedarf.md) | A03 | [feeding_requirements](../../../app/api/v1/endpoints/feeding_requirements.py) | [feeding_requirements_api](../../../tests/test_feeding_requirements_api.py) | Bedarf je Tiergruppe und Modellversion |
| [07-ration-lifecycle](work-packages/07-ration-lifecycle.md) | A06 | [rations_lifecycle](../../../app/api/v1/endpoints/rations_lifecycle.py) | [rations_lifecycle_api](../../../tests/test_rations_lifecycle_api.py) | Zwei gleichzeitige Aktivierungen |
| [08-editor](work-packages/08-editor.md) | A05 | [feeding_ration_editor](../../../app/api/v1/endpoints/feeding_ration_editor.py) | [feeding_ration_editor_api](../../../tests/test_feeding_ration_editor_api.py) | Veraltete Eingabe beim Speichern |
| [09-warnungen](work-packages/09-warnungen.md) | A04 | [feeding_ration_editor](../../../app/api/v1/endpoints/feeding_ration_editor.py) | [feeding_ration_editor](../../../tests/test_feeding_ration_editor.py) | Harte Warnung sperrt Übernahme |
| [10-optimierung](work-packages/10-optimierung.md) | A04 | [rations_optimization](../../../app/api/v1/endpoints/rations_optimization.py) | [rations_lp_constraints](../../../tests/test_rations_lp_constraints.py) | Unlösbarkeit ohne Grenzlockerung |
| [11-varianten](work-packages/11-varianten.md) | A05 | [feeding_ration_editor](../../../app/api/v1/endpoints/feeding_ration_editor.py) | [feeding_editor_optimize_api](../../../tests/test_feeding_editor_optimize_api.py) | Kostenvergleich bei identischen Preisen |
| [12-plan](work-packages/12-plan.md) | A06 | [feeding_plans](../../../app/api/v1/endpoints/feeding_plans.py) | [feeding_plan_api](../../../tests/test_feeding_plan_api.py) | Neue Tierzahl vor Veröffentlichung |
| [13-ausfuehrung](work-packages/13-ausfuehrung.md) | A08 | [feeding_actual](../../../app/api/v1/endpoints/feeding_actual.py) | [feeding_actual_api](../../../tests/test_feeding_actual_api.py) | Doppelte Offline-Rückmeldung |
| [14-versorgung](work-packages/14-versorgung.md) | A07 | [feeding_supply](../../../app/api/v1/endpoints/feeding_supply.py) | [feeding_supply_api](../../../tests/test_feeding_supply_api.py) | Reservierte Menge abziehen |
| [15-einkauf](work-packages/15-einkauf.md) | A07 | [feeding_supply](../../../app/api/v1/endpoints/feeding_supply.py) | [feeding_supply](../../../tests/test_feeding_supply.py) | Bestellung nur nach eigener Freigabe |
| [16-leistung](work-packages/16-leistung.md) | A09 | [feeding_performance](../../../app/api/v1/endpoints/feeding_performance.py) | [feeding_performance_api](../../../tests/test_feeding_performance_api.py) | Fehlende Milchmenge offen ausweisen |
| [17-beratung](work-packages/17-beratung.md) | F24 | [feeding_consulting](../../../app/api/v1/endpoints/feeding_consulting.py) | [feeding_consulting_api](../../../tests/test_feeding_consulting_api.py) | Berater mit Rolle ohne Betriebsrecht |
| [18-massnahmen](work-packages/18-massnahmen.md) | A09 | [feeding_measures](../../../app/api/v1/endpoints/feeding_measures.py) | [feeding_measure_lifecycle_api](../../../tests/test_feeding_measure_lifecycle_api.py) | Maßnahme nur mit Wirksamkeitsbeleg schließen |
| [19-berichte](work-packages/19-berichte.md) | A10 | [feeding_reports](../../../app/api/v1/endpoints/feeding_reports.py) | [feeding_reports_api](../../../tests/test_feeding_reports_api.py) | Export nach Rechteentzug verweigern |
| [20-zusammenarbeit](work-packages/20-zusammenarbeit.md) | F28 | [feeding_governance](../../../app/api/v1/endpoints/feeding_governance.py) | [feeding_governance_api](../../../tests/test_feeding_governance_api.py) | Getrennte Freigaben und Widerruf im Portal |
| [21-labor](work-packages/21-labor.md) | A02 | [feeding_import_monitor](../../../app/api/v1/endpoints/feeding_import_monitor.py) | [feeding_import_monitor_api](../../../tests/test_feeding_import_monitor_api.py) | Laborimport mit unbekannter Einheit |
| [22-herd-data](work-packages/22-herd-data.md) | A01 | [rations_integrations](../../../app/api/v1/endpoints/rations_integrations.py) | [rations_herd_data_connectors](../../../tests/test_rations_herd_data_connectors.py) | Herdenwechsel ohne Historienverlust |
| [23-mixer](work-packages/23-mixer.md) | A08 | [feeding_mixer](../../../app/api/v1/endpoints/feeding_mixer.py) | [feeding_mixer_api](../../../tests/test_feeding_mixer_api.py) | Rückmeldung zur richtigen Planversion |
| [24-agenten](work-packages/24-agenten.md) | F27 | [feeding_assist](../../../app/api/v1/endpoints/feeding_assist.py) | [feeding_assist_api](../../../tests/test_feeding_assist_api.py) | Mandatsentzug vor Entwurfsspeicherung |

## F24 zuerst am Beratungsfall prüfen

Im [Betriebsrouter](../../../app/api/v1/endpoints/feeding_core.py) prüft die Strukturansicht über `_require_business_scope` den Zugriff. Freigaberollen sind ausgenommen. Der [Betriebsdienst](../../../app/services/feeding_business_service.py) berücksichtigt auch den Ersteller. Beide Sonderfälle getrennt vom ausdrücklichen Kundenmandat bewerten.

Der [Beratungsrouter](../../../app/api/v1/endpoints/feeding_consulting.py) prüft Fachrollen. Im [Falldienst](../../../app/services/feeding_consulting_service.py) filtern `list_cases` und `_case` nach Mandant sowie Status bzw. ID. `create_case` prüft Betrieb und Gruppe einzeln. Eine gemeinsame Betriebszuordnung ist dort nicht ersichtlich. Vor einer Aussage zur tatsächlichen Sichtbarkeit auch RLS, Sitzungsrolle und vorgelagerte Prüfungen einbeziehen.

1. Im bestehenden Prüfstand synthetisch zwei Mandanten mit je zwei Kunden, einen Kunden mit zwei Betrieben und je eine Gruppe verwenden. Dem Berater nur Betrieb A des ersten Kunden freigeben. Vergleich mit dem Kundenkonto und einem Berater ohne Freigabe.
2. Liste, Zähler, Detail und Beobachtungen dürfen nur A enthalten. Auch mit gültiger Fachrolle bleiben Betrieb B desselben Kunden, anderer Kunde und fremder Mandant unsichtbar.
3. Fall mit Betrieb A und Gruppe B sowie Fälle ohne eindeutige Betriebszuordnung abweisen. Nachweis durch unveränderte Fall- und Beobachtungsbestände. Rechte für Beobachten, Verknüpfen, Abschließen und Berichte getrennt prüfen.
4. Zugriff entziehen und mit derselben Sitzung wiederholen. Export, Suche, Cache, Dateiabruf, Warteschlange und RAG je vorhandener Schnittstelle separat prüfen. Fehlende Schnittstellen ausdrücklich als nicht angebunden markieren.
5. Je Fall Test-ID, Rollenprofil, Commit, Lauf und Ergebnis im [Nachweisregister](16-traceability.md) verlinken. Keine echten Kundendaten in Prüfberichten.

Für A00 fehlen noch die Zuordnung je Maske, konkrete Test-IDs und Ergebnisbelege. Begonnen wird mit dem Betriebswechsel im Portal, dem Editor und der mobilen Ist-Erfassung.
