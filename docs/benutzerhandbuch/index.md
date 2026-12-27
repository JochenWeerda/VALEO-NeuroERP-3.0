---
title: Benutzerhandbuch
type: explanation
audience: [endnutzer, power-user]
owner: Cursor
status: aktiv
last_reviewed: 2026-07-01
version: 3.2.0
---

# Benutzerhandbuch

Aufgabenorientierte Anleitungen fuer die taegliche Arbeit, gegliedert nach
Fachdomaene statt nach technischer Menuestruktur. Jede Anleitung folgt dem
Muster: Ziel, Voraussetzungen, Schritte, Ergebnis und haeufige Fehler.

## Bereiche

- [**Einstieg**](einstieg.md) - Anmeldung, Mandantenwahl, Navigation.
- [**Dashboard und Workflows**](dashboard-workflows.md) - Leitstand, Flow Spine, Freigaben, Prozessüberwachung, KI-Copilot. (35 Masken).
- [**Masken-Plattform (Universal Mask Runtime)**](masken-plattform.md) - Einheitliche Detailmasken, Sort/Filter, Rollout-Piloten, Agenten-Modus. (1 Masken).
- [**Moderne Bedienung**](moderne-bedienung.md) - Omnibox/Kommandoleiste (Strg+K), Rollen-Workspaces, Sprach-Eingabe/Diktat, persoenliche Ansichten, Prozessband, Notizen, Planungskalender, Leitstand-Belegungsplan, ESG-Kachel.
- [**Wissensbasis und Kundenportal**](wissensbasis-kundenportal.md) - Interne Wissensdatenbank und externes Kundenportal. (20 Masken).
- [**Ernteannahme und Waage**](annahme.md) - LKW, Waage, Qualität, Hofliste, Wiegung. (19 Masken).
- [**Agrar-Kontrakte**](agrar-kontrakte.md) - Kontrakt, Fixierung, Erfüllung, Settlement. (20 Masken).
- [**Agrar-Warenwirtschaft**](agrar-warenwirtschaft.md) - PSM, Düngung, Saatgut, Feldbuch, Tierhaltung, Agrar-Stammdaten. (91 Masken).
- [**Verkauf (Auftrag bis Rechnung)**](verkauf.md) - O2C-Belegkette, Angebot, Auftrag, Lieferschein, Rechnung. (57 Masken).
- [**Einkauf und Beschaffung**](einkauf.md) - P2P, Bestellung, Wareneingang, Lieferantenbewertung, Bestell-Inbox. (82 Masken).
- [**Vertreter und Provisionen**](vertreter-provisionen.md) - Außendienst, Vertreterstamm, Provisionsabrechnung. (2 Masken).
- [**CRM und Marketing**](crm.md) - Kontakte, Leads, Kampagnen, DSGVO, KIM, Termine. (91 Masken).
- [**Preise und Kalkulation**](preise-kalkulation.md) - Preislisten, Kalkulation, Konditionen. (7 Masken).
- [**Artikel und Stammdaten**](artikel-stammdaten.md) - Artikelstamm, Chargen, Warengruppen, Etikettendruck. (18 Masken).
- [**Lager und Bestände**](lager.md) - Bestand, Bewegungen, Inventur, Silo, Verladung, Rückverfolgbarkeit. (34 Masken).
- [**Futtermittel und Produktion**](futtermittel-produktion.md) - Rezeptur, Produktionsauftrag, Chargen. (43 Masken).
- [**Qualitätssicherung**](qualitaetssicherung.md) - Proben, Labor, QS-Leitstand, Reklamation. (14 Masken).
- [**Compliance und Meldewesen**](compliance-meldewesen.md) - Register, Meldungen, GoBD, PCN/UFI, ESG, EUDR. (35 Masken).
- [**NaWaRo**](nawaro.md) - Verträge, Anbauflächen, Mitteilungen. (4 Masken).
- [**Streckengeschäft**](strecke-handelsgeschaeft.md) - Streckenhandel, Dokumente, Abrechnung. (12 Masken).
- [**Logistik und Touren**](logistik.md) - Disposition, Touren, Frachtbriefe, Fahrer. (16 Masken).
- [**Fuhrpark**](fuhrpark.md) - Fahrzeuge, Wartung, Kosten, Tankstelle. (14 Masken).
- [**Finanzbuchhaltung**](finanzbuchhaltung.md) - Hauptbuch, OP, Zahlungen, Abschluss, Bank, Mahnwesen, Schnittstellen. (122 Masken).
- [**Controlling und Kostenrechnung**](controlling-kostenrechnung.md) - Kostenstellen, Umlagen, Auswertungen. (7 Masken).
- [**POS und Kasse**](pos-kasse.md) - Bon, Zahlungsarten, Tagesabschluss. (17 Masken).
- [**Personal, Zeit und Lohn**](personal-lohn.md) - Zeiterfassung, Abwesenheit, Schichtplan, Lohnabrechnung. (19 Masken).
- [**Genossenschaft**](genossenschaft.md) - Mitglieder, Geschäftsanteile, Dividende. (2 Masken).
- [**Dokumente und Belegarchiv**](dokumente-belegarchiv.md) - DMS, Versand, Archivierung. (5 Masken).
- [**Reports und Analytics**](reports-analytics.md) - Standardreports, KPI-Dashboards, Statistik. (7 Masken).
- [**Service und Support**](service-support.md) - Servicefälle, Projekte, Schäden, Wartung, Versicherungen, Energie. (24 Masken).
- [**Release Notes**](release-notes.md) - Anwenderrelevante Änderungen.
- [**Glossar**](glossar.md) - Fachbegriffe Landhandel/Agrar.
- [**In-App-Hilfe**](in-app-hilfe.md) - kontextsensitive Deep-Links.

## Screenshots

Unter GitHub Actions **Handbuch-Screenshots** auf `main` auswählen. Für den ersten Test `limit=20`, `skip_existing=false` und `create_pr=false` setzen. Die Anmeldung erfolgt über Test-Keycloak. Für den gezielten Nachlauf `slugs=planung__kalender,workspace__lager` verwenden.

Das Artefakt entpacken und `screenshot-review.html` öffnen. Prüfen Sie Daten, Zuschnitt und Ladezustand. Das Teilmanifest darf das Gesamtmanifest nicht ersetzen. Nur geprüfte Bilder mit `approval=approved` übernehmen. Der monatliche Lauf erfasst fehlende und ungeprüfte Bilder. [Betriebsanleitung](../agent-ops/muse-handbuch.md)

## Quellen und Reverse-Pflege

- Bestehende Handbuchseiten unter `docs/benutzerhandbuch/`.
- MkDocs-Navigation in `mkdocs.yml`.
- Prozess-, Slice- und Workflow-Quellen sind auf den jeweiligen Unterseiten
  genannt.

Reverse-Pflege: Wenn neue Benutzerhandbuchseiten angelegt, umbenannt oder
archiviert werden, diese Startseite und `mkdocs.yml` im gleichen Slice
aktualisieren.


## Studio im Fachgespraech

[Masken erstellen und interaktiv testen](studio-fachdialog.md) beschreibt die abgenommene manuelle Referenzmaske mit echten Bildern und verbleibenden Grenzen. [Vier-Augen-Freigabe](studio-freigabe.md) erklaert die gesonderte Freigabe bereits abgenommener Prozessvarianten.
