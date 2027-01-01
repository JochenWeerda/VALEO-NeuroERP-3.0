# Fütterungsberatung und Rationsoptimierung – Gesamtmodell

Stand 31.12.2026 · Basis [0ef76f0](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/commit/0ef76f0) · [Auftrag #649](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/issues/649)

## Produktziel

Der Landwirt sieht morgens je Gruppe, welcher Plan gilt, was gestern tatsächlich aufgenommen wurde und welche Entscheidung heute ansteht. Er kann die Ursache einer Abweichung prüfen, eine Variante vergleichen und nach der Umstellung erkennen, ob sie gewirkt hat. Der zuständige Berater arbeitet nach Freigabe am selben Datenstand. Eine fachlich sinnvolle Empfehlung bleibt auch ohne Kauf möglich.

Die Diagramme beschreiben das Ziel. Der [Fachentwurf](04-domaenenmodell.md), die [Rechenregeln](09-berechnungsregeln.md), die [24 Fachpakete](work-packages/README.md) und der [Umsetzungsplan](implementation-plan.md) liefern Details. Bestehende FEED-IDs bleiben erhalten. Die F0–F23 aus #649 sind im untersuchten Plan nicht einzeln zugeordnet. Ihre Zuordnung ist Teil von A00. Die Nummern der Fachpakete sind davon unabhängig.

## 1. Wer darf für wen handeln?

```mermaid
classDiagram
  direction TB
  Mandant "1" --> "*" Kunde
  Kunde "1" --> "*" Betrieb
  Betrieb "1" --> "*" Tiergruppe
  Kunde "1" --> "*" Kundenmandat : erteilt
  Kundenmandat "*" --> "1" Betrieb : begrenzt auf
  Kundenmandat "*" --> "1" Berater : benannt
  Betrieb --> Berater : aktuelle Zustaendigkeit
  Kundenmandat "1" *-- "1..*" Mandatsversion
  Mandatsversion : Zweck
  Mandatsversion : Rechte
  Mandatsversion : Gueltigkeit
  Mandatsversion : Widerruf
  Mandatsversion "1" --> "*" DelegierteAktion
  DelegierteAktion --> Akteur : ausgefuehrt durch
  Akteur <|-- Berater
  Akteur <|-- KI_Dienst
  DelegierteAktion --> Auditereignis
```

Eigene Bedienung verlangt ein berechtigtes Kundenkonto. Bei Stellvertretung prüft der Server zusätzlich Kundenvertretung, Betrieb, aktuelle CRM-Zuordnung, Mandatsversion und Einzelrechte. Kein Berater erteilt sich selbst ein Mandat. Ein Beraterwechsel überträgt keine Rechte. Für KI gelten zusätzlich Dienstidentität und [ADR-086](../../adr/adr-086-risk-based-autonomous-erp.md). Angebote benötigen einen eigenen Zweck. Aus einer Zustimmung zur Berechnung folgt keine Erlaubnis zur Kontaktaufnahme.

## 2. Wie wird aus Betriebsdaten ein nachprüfbarer Plan?

```mermaid
classDiagram
  direction TB
  Tiergruppe "1" *-- "*" Gruppenstand
  Gruppenstand --> Bedarfsprofil
  Futtermittel "1" --> "*" Charge
  Charge "1" --> "*" Laboranalyse
  Eingabestand --> Gruppenstand
  Eingabestand --> Laboranalyse
  Eingabestand --> PreisUndBestand
  Eingabestand --> Bedarfsprofil
  Eingabestand "1" --> "*" Rechenlauf
  Rechenlauf --> Bewertung
  Rechenlauf --> Rationsversion : Vorschlag
  Ration "1" *-- "*" Rationsversion
  Rationsversion "1" *-- "*" Position
  Position --> Futtermittel
  Rationsversion "1" --> "*" Planversion
  Planversion --> Mischanweisung
  Planversion --> Bedarfsprognose
  Planversion "1" --> "*" IstFuetterung
  IstFuetterung --> SollIstVergleich
  Leistungsmessung --> SollIstVergleich
  SollIstVergleich --> Beratungsfall
  Beratungsfall "1" --> "*" Massnahme
  Massnahme --> Wirksamkeitspruefung
  Wirksamkeitspruefung --> Eingabestand : Folgepruefung
```

Ein Rechenlauf hält Datenquellen, Zeitbezug, Einheiten, Bedarfsmodell, Grenzwerte, Solverversion und Ergebnis fest. Referenzwerte bleiben als solche erkennbar. Unbekannte Werte dürfen keine Nullwerte vortäuschen. Die Bewertung trennt gemessene Leistung, Ziel und Modellprognose. Harte Grenzen sperren ungeeignete Vorschläge. Bei Unlösbarkeit zeigt der Editor die widersprüchlichen Grenzen. Die KI darf diese weder lockern noch Laborwerte ergänzen.

## 3. Delegierte Neuberechnung

```mermaid
sequenceDiagram
  actor K as Kunde
  participant P as Portal und Mandatsdienst
  participant J as Beratungsauftrag
  participant S as Solver
  participant D as Versionsspeicher
  K->>P: Betrieb, Berater, Rechte und Laufzeit bestätigen
  P->>D: Mandatsversion und Nachweis speichern
  J->>P: Ereignis prüfen, Akteur und aktuelle Rechte laden
  alt Auftrag unzulässig oder bereits erledigt
    P-->>J: Abbruch ohne neue Berechnung
  else Auftrag zulässig
    J->>S: Geprüften Eingabestand berechnen
    S-->>J: Ergebnis, Grenzen und Warnungen
    alt Datenlücke oder harte Verletzung
      J-->>P: Klärungsbedarf anzeigen
    else Variante zulässig
      J->>D: Unter Sperre Mandat, Zuordnung und Eingabestand prüfen
      alt Widerruf, Ablauf oder veralteter Stand
        D-->>J: Schreiben verweigern
      else Weiterhin berechtigt
        D->>D: Entwurf, Audit und Ereignis atomar speichern
        D-->>P: Version zum Vergleich bereitstellen
        P-->>K: Änderungen und Begründung zeigen
      end
    end
  end
```

Für den Berater gilt dieselbe Prüfung beim Speichern. Automatische Aufträge binden Mandant, Betrieb, Gruppe, Ereignis-ID und Eingabeversion. Bei Wiederholung entsteht höchstens ein Entwurf. Die Sperre muss auch den Widerruf serialisieren. Der Auditnachweis enthält Akteur, Auftraggeber, Zweck, Versionen, Zeit und Ergebnis ohne vollständige Rationsdaten im Log.

## 4. Freigabe und Ausführung

```mermaid
stateDiagram-v2
  [*] --> Entwurf
  Entwurf --> Klaerung : Eingaben fehlen oder Grenzen verletzt
  Klaerung --> Entwurf : neue Version
  Entwurf --> Bewertet : fachlich berechenbar
  Bewertet --> Freigegeben : berechtigte Person entscheidet
  Freigegeben --> Aktiv : Geltungsbeginn und Aktivierung
  Aktiv --> Abgeloest : Folgeversion aktiv
  Abgeloest --> [*]
  Bewertet --> Verworfen
  Verworfen --> [*]
```

Fachliche Zustände, keine neuen Datenbankwerte. Der Plan hat einen eigenen Lebenszyklus. Der bestehende FeedingPlanService akzeptiert approved oder active als Quelle. Vor Veröffentlichung müssen Gruppe, Tierzahl und Gültigkeit passen. Eine veraltete Planversion bleibt historisch lesbar. Keine automatische Maschinenübergabe, Bestellung oder Aktivierung durch das Beratungsmandat.

## 5. Arbeitspakete bis zur Abnahme

[Bestandsmatrix der 24 Fachpakete und Prüfauftrag für Betriebsrechte](abgleich-a00.md)

A-Nummern bündeln bestehende FEED-Slices zur Abnahme. F24–F30 entsprechen #649. Jede Zeile beginnt mit dem Abgleich vorhandener Funktionen und Tests. Bereits belegte Teile werden wiederverwendet. Ohne verlinkten Nachweis bleibt die Zeile offen.

Die Reihenfolge gibt die Priorität vor. „Nach“ nennt die fachlichen Voraussetzungen. A07 und A08 können nach Fütterungsplan-Freigabe (A06) parallel beginnen.

| Paket | Entwicklungsziel | Nach | Lieferung und Bezug | Abnahmekriterium |
|---|---|---|---|---|
| A00 | Bestandsaufnahme und Wettbewerbsabgleich | – | M0/M1 Bestand und Referenzen | Jede Anforderung aus F0–F23 und den 24 Fachpaketen hat Quelle, Maske, API, Test-ID und Lückenstatus oder einen ausdrücklich ungeklärten Bezug. |
| F24 | Mandanten- und Kundentrennung | A00 | M5 Betriebsgrenze, 015 | Zwei Mandanten mit je zwei Kunden, einer mit zwei Betrieben. Fremde IDs liefern weder Treffer noch Inhalte über API, Suche, Export, Cache, Dateien, Jobs und RAG. |
| F25 | Kundenmandate und Berechtigungen | F24 | M5 Kundenmandat, [#653](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/653) | Prüfmodul um Betriebsbindung und persistente Erteilung ergänzen. Unberechtigte Vertreter, Selbstfreigabe, Ablauf und Zweckwechsel sperren. Fehlgeschlagene Speicherung meldet keinen Erfolg. |
| F26 | Stellvertretung und revisionsfähige Historie | F25 | M5 Stellvertretung und Audit, 048 | Mandat und Version im API-Schreibpfad prüfen. Paralleländerung erzeugt Konflikt. Widerruf vor Commit verhindert Schreiben. Historie zeigt den echten Akteur. |
| F28 | Kundenfreigabe und Beraterportal | F26 | M2/M5 Portal und Berateransicht | Kunde erteilt, prüft und entzieht Einzelrechte mobil. Offene Beratersitzung verliert Zugriff. Eigene Pläne bleiben erreichbar. |
| A01 | Digitale Betriebsakte und Tiergruppen | F24 | M4 Betriebsakte, 015–016, 043 | Gruppenwechsel und rückdatierte Tierzahl ändern keine historischen Berechnungen. |
| A02 | Futtermittelkatalog und Laboranalysen | A01 | M4 Futter, Labor und Import, 017–019, 034 | Einheit, Charge, Probe und Herkunft sichtbar. Dubletten ohne Doppeleffekt, ungültige Zeilen in Quarantäne. |
| A03 | Bedarfsermittlung und realistische Futteraufnahme | A02 | M4 Bedarf und Aufnahme, 020, [#647](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/647) | Berater bestätigt Referenzfälle je unterstützter Tiergruppe. Vorlage und Rest mit eigener TM, Weide und Roboterfutter ohne Doppelzählung. Unvollständige Aufnahme kennzeichnen. |
| A04 | Wissenschaftlich abgesicherte Optimierung | A03 | M4 Optimierung, 024, 042 | Bekannte lösbare, begrenzte und unlösbare Fälle reproduzierbar. Tiergesundheit und harte Grenzen vor Kosten. Keine garantierte Milchleistung. |
| A05 | Interaktiver Rationseditor und Variantenvergleich | A04,F26 | M2/M4 Editor, 021–025, 041 | Ist und zwei Varianten zeigen Menge, Energie, Protein, Struktur, Kosten und Engpässe. Ohne Ist-Milch kein scheinbar gemessener Erlös. |
| A06 | Fütterungspläne und Freigaben | A05 | M4 Plan und Freigabe, 026–027 | Je Gruppe und Zeitpunkt höchstens eine aktive Ration. Druck und Mobilansicht verwenden dieselbe freigegebene Version. |
| A07 | Bestandsreichweite und Beschaffungsplanung | A06 | M4 Versorgung, 028 | Reichweite berücksichtigt gesperrte Chargen, Kontrakte und offene Lieferungen. Übergabe an Einkauf bleibt ein Vorschlag. |
| A08 | Mischtechnik und mobile Fütterungserfassung | A06 | M4/M6 Ausführung, 029, 035–036, 045 | Mischauftrag, Rückmeldung und Offline-Wiederholung je Komponente genau einmal zugeordnet. Veraltete Anweisung gesperrt. |
| A09 | Leistungscontrolling und Maßnahmen | A08 | M4 Controlling, 030–033, 044 | Abweichung erzeugt eine Aufgabe mit Verantwortlichem und Termin. Wirkung mit Folgemessung belegt. Vergleichsgruppen nur mit zulässiger Datenbasis. |
| A10 | Beratungsberichte und Dokumentenarchiv | A09 | M7 Berichte, 039–040 | Beratung, Plan und Verlauf als versionsgebundenes PDF im DMS. Empfängerrechte vor Abruf und Versand erneut geprüft. |
| F27 | Automatisierte KI-Fütterungsberatung | F28,A05 | M5/M6 KI-Auftrag, 046 | Labor-, Leistungs-, Preis- und Bestandsereignis jeweils doppelt zustellen. Je Ereignis höchstens ein Entwurf. Widerruf während des Laufs verhindert Ablage. |
| F30 | Kundenroutine und personalisierte Angebote | A07,A09,F28 | M4 Portalroutine und Angebote | Tagesansicht zeigt Plan, Rest, Reichweite und nächste Maßnahme. Ohne Angebotsrecht keine Personalisierung. Änderung der Marge lässt die fachliche Rangfolge unverändert. |
| F29 | Fachliche und technische Gesamtabnahme | A10,F27,F30 | M0/M5/M7 Gesamtprüfung | PostgreSQL, API und Browser mit synthetischen Daten belegen sämtliche Rechte-, Fehler- und Fachfälle. Mobile und Desktop-Abnahme inklusive Tastatur. Kein übersprungener Pflichtfall. |
| A11 | Pilotbetrieb und Rollout | F29 | M7/M8 Pilot, 047 | Landwirt und Berater bestätigen einen vollständigen Zyklus mit Folgemessung. Handbuch, Support, Wiederanlauf und Rücknahme getestet. Rollout nur nach separater Freigabe. |

## 6. Steuerung und Belege

**Als Erstes** A00 und F24 bearbeiten. Anschließend können Betriebsdaten und Mandatsverwaltung parallel entstehen. Beide Wege treffen im Editor zusammen. Die KI benötigt eine bereits geprüfte fachliche Berechnung. Für M3 bleiben bestehende Finanzregeln maßgeblich. Eine kostenbewertete Variante erzeugt keine Buchung.

**Durchgängiger Pilotfall** – 50 Kühe, 2.500 kg Vorlage mit 40 % TM, 100 kg Rest mit 30 % TM, 24 Stunden. Erwartet sind (1.000 − 30) / 50 = 19,4 kg TM je Kuh aus der TMR. Separates Kraftfutter getrennt ergänzen. Ein neuer Laborwert erzeugt einen Vergleich. Der Berater erklärt die Abweichung, der Kunde entscheidet, der Stall meldet zurück. Nach dem Widerruf bleibt der Kundenverlauf erhalten und der Beraterzugriff endet.

**Erfolg im Alltag** – Im Pilot Zeit bis zur Tagesmeldung, Anteil vollständiger Gruppenmeldungen, wiederkehrende Betriebe je Woche, Futterreste und Kosten je kg tatsächlich gemessener Milch erfassen. Zeitraum, Datenabdeckung und Bezugsgruppe dokumentieren. Zielwerte vor dem Pilot mit den Beteiligten festlegen. Verkaufsumsatz ist kein Gütekriterium für die Ration.

**Pflege** – Jeder Folge-PR nennt Paket-ID, FEED-Bezug, Owner, betroffene Sicht, Commit, Testlauf und Restlücke im [Nachweisregister](16-traceability.md). Bei geänderten Grenzen oder Zuständen das Diagramm im selben PR anpassen. Externe Labor-, Herden- und Mischtechnikverträge, Rollenvergabe und fachliche Pilotunterschrift separat belegen.
