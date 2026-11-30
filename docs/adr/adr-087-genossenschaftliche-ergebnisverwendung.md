# ADR-087: Genossenschaftliche Ergebnisverwendung - Satzung als Daten, ein Hauptbuch

**Status:** Accepted (fachliche Vorgabe des Produktverantwortlichen vom 29.11.2026, M3)
**Datum:** 2026-11-29

## Kontext

Der Musterjahrtest (PR #243) schliesst ein Geschaeftsjahr mit Bilanz, GuV und Saldenvortrag ab. Die
**Ergebnisverwendung** fehlte. Fuer eine eingetragene Genossenschaft (eG) ist sie kein Buchungssatz, sondern ein
Verfahren mit drei Organen und drei Zeitpunkten:

* **Vor dem Abschluss:** Vorstand und Aufsichtsrat beschliessen die genossenschaftliche Rückvergütung (Aufwand bzw.
  Erloesschmaelerung des Geschaeftsjahres, § 22 KStG).
* **Bei der Aufstellung:** satzungsmaessige Mindestzufuehrungen zu den Rücklagen (Vorwegzuweisung, § 268 Abs. 1 HGB),
  Bilanzgewinn, Verwendungsvorschlag.
* **Generalversammlung:** Feststellung (§ 48 GenG), Verwendungsbeschluss, Dividende, Zuschreibung zum
  Geschaeftsguthaben, Auszahlung, Kapitalertragsteuer.

Vorhanden waren das Mitgliederregister mit Anteilsbewegungen und Hauptbuchbuchung
(`app/services/genossenschaft_service.py`, `app/api/v1/endpoints/genossenschaft.py`), Geschaeftsjahre
(`domain_shared.fibu_geschaeftsjahre`) und das Journal als einzige Buchungsquelle (`FinanceTransactionService`).

## Entscheidung

1. **Die Satzung ist Daten.** Rücklagensaetze, Zielgroesse, Dividendenbasis, Quartalsregel, Zuschreibung bis zur
   Volleinzahlung, Beschlussorgane und Verlustschluessel stehen in einem versionierten **Satzungsprofil** je Mandant
   (`app/finance/satzungsprofil.py`). Das Profil hat **keine Vorgabewerte**; fehlt ein Schluessel, ist es ungueltig.
   Das Referenzprofil der Raiffeisen-Warengenossenschaft Niedersachsen Mitte eG (Satzung §§ 37-44) liegt als Datei bei
   und wird nur auf ausdruecklichen Auftrag uebernommen.
2. **Ein Rechenkern, der nicht bucht.** `app/finance/ergebnisverwendung.py` rechnet Vorschlag und Kontrollen,
   Dividendenbasis je Mitglied, Aufteilung in Zuschreibung und Auszahlung, Steuerabzug und Verlustanteile - in
   `Decimal`, mit einer dokumentierten Rundungsregel je Groesse. Ein Vorschlag erzeugt **keine**
   Dividendenverbindlichkeit.
3. **Ein Hauptbuch.** Gebucht wird ausschliesslich ueber `FinanceTransactionService`. Das Mitglieder-Nebenbuch
   (Geschaeftsguthaben je Mitglied als Einzelbewegungen) ist ein Nebenbuch wie Debitoren und Kreditoren und muss mit
   dem Hauptbuch centgenau abstimmen.
4. **Kontenrollen statt Kontonummern.** Die Buchungsengine kennt fachliche Rollen (gesetzliche Rücklage, andere
   Ergebnisrücklagen, Kapitalrücklage, Geschaeftsguthaben, Bilanzgewinn/-verlust, Gewinn-/Verlustvortrag,
   Rückvergütungs-, Dividenden-, Auseinandersetzungsverbindlichkeit, Kapitalertragsteuer, SolZ, KiSt,
   Erloes-/Wareneinsatzkorrektur). Die Rolle wird je Mandant einem Konto zugeordnet und gegen dessen Kontoart geprueft
   (Muster `steuerschluessel.KONTENROLLEN`). Keine ungeprueften SKR-Nummern im Code.
5. **Rechtsform schaltet.** Nur ein Mandant mit gueltigem eG-Profil erhaelt die Genossenschaftsprozesse; alle anderen
   Finanzfunktionen bleiben unveraendert.
6. **Ein Lauf je Geschaeftsjahr mit Zustaenden** (Entwurf -> ... -> Archiviert, 14 Zustaende nach Auftrag). Jede
   Buchung eines Laufs traegt eine eindeutige Referenz (Lauf + Schritt); ein zweiter Buchungslauf wird abgewiesen.
   Bei der Aufstellung gebuchte Mindestzufuehrungen werden beim Verwendungsbeschluss **nicht** erneut gebucht.

## Satzungsauslegung im Referenzprofil

| Satzung | Regel im Profil |
| --- | --- |
| § 38 Abs. 2: mindestens 50 % von Jahresueberschuss +/- Vortrag, "solange" die Rücklage 20 % der Bilanzsumme nicht erreicht | `when_target_reached = NO_MINIMUM`: Ist der Bestand vor Zufuehrung auf Zielhoehe, entfaellt die Mindestzufuehrung, sonst gilt der volle Satz. Alternative `CAP_AT_TARGET` (Kappung auf den Abstand). |
| § 39: mindestens 25 % derselben Basis + 5 % der vorgesehenen Rückvergütung | `other_revenue_reserves` |
| § 42a: Rückvergütung durch Vorstand und Aufsichtsrat vor Bilanzerstellung, 100 % Zuschreibung bis Volleinzahlung | `member_rebate` |
| § 43: Dividende nach Guthaben zum Schluss des Vorjahres, Einzahlungen ab dem folgenden Kalendervierteljahr, Zuschreibung bis zum vollen Anteil bzw. Wiederauffuellung | `dividend`; zeitanteilig in vollen Monaten |
| § 44 Abs. 3: Verlustanteile nach Geschaeftsanteilen zu Beginn des Verlustjahres | `loss_coverage.member_allocation_key` |
| § 40: keine Nachschusspflicht | `additional_contribution_obligation = false`; ungedeckter Rest bleibt ausgewiesen |
| § 41: Geschaeftsjahr 01.07.-30.06. | `fiscal_year` |

## Buchungsfolge (Schnitt 4)

* **Aufstellung:** Die satzungsmaessigen Mindestzufuehrungen werden als Vorwegzuweisung am letzten Tag des
  Geschaeftsjahres gebucht: Soll *Ergebnisverwendung* (Eigenkapital), Haben gesetzliche und andere Ergebnisrücklagen.
  Die GuV bleibt unberuehrt - der Jahresueberschuss erscheint voll, die Bilanz zeigt die Rücklagen. Der letzte Monat
  darf dafuer nicht gesperrt sein (offen oder ``ADJUSTING``); erst danach Monatsabschluss und Saldenvortrag.
* **Saldenvortrag:** traegt das Jahresergebnis auf *Gewinnvortrag vor Verwendung* und die Vorwegzuweisung als
  Bestandskonto vor.
* **Verwendungsbeschluss:** im Folgejahr am Beschlusstag: Soll *Gewinnvortrag vor Verwendung* (Jahresergebnis) und
  alter Gewinnvortrag, Haben *Ergebnisverwendung* (loest die Vorwegzuweisung auf), weitere Zufuehrungen,
  Dividendenverbindlichkeit, neuer Gewinnvortrag. Mindestzufuehrungen werden nicht noch einmal gebucht.
* Rückvergütung: bis Schnitt 5 wird ihre Buchung nachgewiesen (gebuchter Beleg, Haben auf der
  Rückvergütungsverbindlichkeit in Hoehe des Beschlusses), nicht erzeugt. Verlustjahre enden vor der Aufstellung
  (Schnitt 7). Fachliche Pruefung im Vier-Augen-Prinzip (pruefen ≠ berechnen).

## Mitglieder-Nebenbuch (Schnitt 4b)

* Es gibt zwei Mitgliedermodelle: das **Mitgliederregister** (`genossenschaft_mitglieder` mit Anteilsbewegungen und
  Hauptbuchbuchung) und die **Mitgliedsrolle am Geschaeftspartner** (`business_partner_cooperative_memberships`).
  Nebenbuch ist das Register; es erhaelt `business_partner_id` als Verweis auf den Partner. Die Partnerrolle bleibt
  Stammdatenansicht, bis beide zusammengefuehrt sind (offen).
* Gezeichnete Anteile folgen aus den Anteilsbewegungen, das **Geschaeftsguthaben** aus Einzelbewegungen in Euro
  (`geno_guthabenbewegungen`: Einzahlung, Rueckzahlung, Uebertrag, Dividenden-/Rueckverguetungszuschreibung,
  Verlustabschreibung) - nie aus "Anteile mal Nennwert". Daraus: offene Einzahlung, Verlustminderung,
  Dividendenbasis nach der Quartalsregel. Die Abstimmung vergleicht die Summe centgenau mit dem Konto der Rolle
  `geschaeftsguthaben`.
* Bis 30.11.2026 blieb die Hauptbuchbuchung einer Anteilsbewegung ein **Entwurf** (`draft`): Das Hauptbuch zeigte kein
  Geschaeftsguthaben. Seither wird sie in derselben Transaktion gebucht. Die Konten 1200/0900/1600 der Anteilsbewegung
  sind noch fest im Code (Altbestand) - Umstellung auf Kontenrollen offen.

## Rückvergütung (Schnitt 5)

* Vorstand und Aufsichtsrat beschliessen **einen Satz je Sparte** (Name, Bezug/Absatz, Konten). Ein Konto gehoert zu
  hoechstens einer Sparte.
* Umsaetze aus dem **Hauptbuch**: gebuchte Belege des Geschaeftsjahres, Gutschriften und Stornos eingerechnet. Ein Beleg
  gehoert einem Mitglied, wenn eine Zeile das Personenkonto seines Geschaeftspartners traegt und das Belegdatum in die
  Mitgliedschaft faellt (Ein- und Austritt); sonst Nichtmitgliedergeschaeft.
* Steuersatz aus dem Konto ueber die Steuerschluessel (Erloes- bzw. Aufwandskonto) - mehrdeutig = Abbruch.
* Buchung am letzten Tag des Geschaeftsjahres: Bezug Soll Erloesschmaelerung + Umsatzsteuer (§ 17 UStG), Absatz Soll
  Wareneinsatz + Vorsteuer (auch § 24 UStG), Haben Rückvergütungsverbindlichkeit je Mitglied mit seinem Kreditorkonto.
* § 22 KStG: Hoechstbetrag vereinfacht = Ueberschuss vor Rückvergütung x Mitgliederanteil der Spartenumsaetze; ein
  nicht abziehbarer Teil wird im Protokoll ausgewiesen (fachlicher Pruefpunkt, keine automatische Korrektur).

## Mitgliederabrechnung (Schnitt 6)

* Dividende je Mitglied aus dem Nebenbuch (Quartalsregel), kaufmaennisch gerundet; kommt die Basis aus dem Nebenbuch,
  bucht der Beschluss genau die Summe der Mitgliederbetraege. Eine von Hand angegebene Basis ist nicht je Mitglied
  abrechenbar.
* Steuerprofil je Mitglied ab Datum (`geno_steuerprofile`): Kirchensteuer 0/8/9 %, Freistellungsauftrag (verbraucht im
  Kalenderjahr des Zuflusses), NV-Bescheinigung, Merkmalsabfrage. Ohne Profil: kein Freibetrag, keine Kirchensteuer,
  Hinweis in Abrechnung und Protokoll.
* Die Luecke im Geschaeftsguthaben fuellt zuerst die Rückvergütung (§ 42a), dann die Dividende netto (§ 43).
* Auszahlung in einem Beleg: Soll Dividenden- und Rückvergütungsverbindlichkeit, Haben Kapitalertragsteuer, SolZ,
  KiSt, Geschaeftsguthaben (Zuschreibung) und Bank; die Zuschreibungen gleichzeitig im Nebenbuch. Danach stimmen
  Nebenbuch und Hauptbuch ab. Auszahlung ueber einen Zahlungslauf (SEPA) und die KapESt-Anmeldung sind offen.

## Verlustdeckung (Schnitt 7)

* Ein Verlustjahr wird geprueft und aufgestellt wie ein Gewinnjahr, nur ohne Vorwegzuweisung; eine Dividende macht es
  nicht pruefbar. Statt des Verwendungsbeschlusses beschliesst die Generalversammlung die **Deckung**: Vortrag, andere
  Ergebnisruecklagen, gesetzliche Ruecklage, Kapitalruecklage, Abschreibung auf die Geschaeftsguthaben - in Summe genau
  der Bilanzverlust, keine Entnahme ueber den Bestand.
* Die Abschreibung verteilt sich nach den Anteilen bei Beginn des Verlustjahres (Satzung § 44 Abs. 3) und macht kein
  Guthaben negativ; was die Guthaben nicht tragen, weist den Beschluss ab (keine Nachschusspflicht, § 40).
* Buchung im Folgejahr am Beschlusstag: loest "Verlustvortrag vor Verwendung" (bzw. "Gewinnvortrag vor Verwendung" und
  alte Vortraege) auf, entnimmt aus den Ruecklagen, schreibt die Guthaben ab (zugleich im Nebenbuch) und traegt den
  Rest vor. Eine Reihenfolge der Deckungsarten erzwingt das System nicht - sie liegt beim Beschluss (Pruefpunkt).

## Studio-Masken (Schnitt 8)

* **Eine Maske je Lauf, keine Assistenten je Schritt:** `genossenschaft/ergebnisverwendung` (Kennung = Geschaeftsjahr)
  traegt alle Schritte als Aktionen - Berechnen, Pruefen, Rückvergütung, Aufstellen, Organbeschluesse,
  Verlustdeckung, Buchen, Mitgliederabrechnung, Auszahlung, Archivieren. Der Stand steht im ProcessBand (Phasen =
  Zustaende des Laufs); Verwendungsrechnung (Vorschlag neben Beschluss), Kontrollen, Mitgliederabrechnung und
  Protokoll sind Reiter. Getrennte Assistentenmasken waeren dieselbe Folge in mehreren Masken.
* Listen: Laeufe (mit "Lauf anlegen"), Satzungsprofile (Referenzprofil nur durch ausdrueckliches Ankreuzen),
  Kontenrollen (Konto zuordnen), Mitglieder-Nebenbuch (Steuerprofil ab Datum), Abstimmung Nebenbuch/Hauptbuch zu
  jedem Geschaeftsjahresende mit Lauf und zu heute.
* Die Schritte laufen in der Maske ueber `POST .../ergebnisverwendung/{jahr}/actions/{schritt}` - derselbe Fachweg wie
  der REST-Schritt, dazu Trockenlauf ohne Schreiben, Audit, Ereignis und Wiederholschutz. Grund: die Objektmaske
  schickt ab Gefahrstufe "moderate" einen Trockenlauf, den der REST-Schritt echt ausgefuehrt haette. Aus welchem
  Zustand ein Schritt kommen darf, steht einmal im Dienst (`SCHRITT_ZUSTAENDE`).
* Agenten duerfen lesen und den Vorschlag berechnen; Organentscheidungen, Buchungen und Zahlungen sind menschliche
  Aktionen (`forbiddenForAgents`), die Auszahlung verlangt eine Begruendung.
* Offen: Spartensaetze der Rückvergütung im Dialog (eine Tabelle - bis dahin wird eine ohne Sparten beschlossene
  Rückvergütung nachgewiesen), eigene Organrollen je Schritt, Mitgliedsname statt ID in der Mitgliederabrechnung.

## Musterjahr, Spiegel und DATEV (Schnitt 9)

* **Musterjahr** `tests/test_genossenschaft_musterjahr.py`: drei Geschaeftsjahre in Folge gegen den Pruefstand -
  Gewinn mit Rückvergütung und Dividende (KapESt einbehalten), Verlust gedeckt aus Ruecklagen und Geschaeftsguthaben,
  Erholung mit Wiederauffuellung der abgeschriebenen Guthaben aus der Dividende. Je Jahr Bilanz und GuV, Abstimmung
  Haupt-/Nebenbuch, Periodensperre, Wiederanlauf (kein zweiter Auszahlungslauf), paralleler Buchungsversuch (genau ein
  Beleg) und Mandantentrennung.
* **Ruecklagenspiegel** (`genossenschaft_spiegel_service.ruecklagenspiegel`, `GET /genossenschaft/spiegel/{jahr}/
  ruecklagen`): je Ruecklagen- und Vortragskonto Anfang (Saldenvortrag), Vorwegzuweisung, Verwendung des Vorjahres,
  Verlustdeckung, Sonstiges und Ende - aus dem Hauptbuch, zugeordnet ueber die Belegreferenz des Laufs.
* **Mitgliederkapitalspiegel** (`.../{jahr}/mitgliederkapital`, § 338 HGB): Mitglieder und Anteile zu Beginn und am
  Ende, Geschaeftsguthaben mit den Bewegungen des Nebenbuchs, abgestimmt mit dem Hauptbuch.
* **DATEV-Journal** (`FinanceDatevService.export_journal`): Bis 30.11.2026 standen dort interne Konto-IDs und kein
  Gegenkonto - kein Stapel waere einlesbar gewesen. Jetzt Kontonummer und Gegenkonto je Satz; ein mehrzeiliger Beleg
  wird ohne Hilfskonto in Paare aus Soll- und Habenzeile zerlegt (`app/finance/datev_buchungssaetze.py`), massgeblich
  ist die Periode des Belegs. Offen: BU-Schluessel, zertifizierter EXTF-Kopf (Abnahme Steuerberater).

## Rundung

Mindestzufuehrungen auf den Cent aufgerundet ("mindestens"); Dividende und Rückvergütung je Mitglied kaufmaennisch,
Summe = Summe der Mitglieder; Steuerabzuege abgerundet; Verlustanteile nach groesstem Rest.

## Schnittfolge (je ein PR)

1. Rechenkern, Satzungsprofil, Referenzprofil, diese ADR. *(#244)*
2. Abweichendes Geschaeftsjahr in Jahresabschluss, Saldenvortrag und Berichten (heute Kalenderjahr).
3. Persistenz: versionierte Satzungsprofile, Kontenrollen je Mandant, Ergebnisverwendungslauf mit Zustaenden und
   Beschluessen, idempotente Buchung, Periodensperre.
4. Mitglieder-Nebenbuch: historisierte Mitgliedschaft am Geschaeftspartner, Geschaeftsguthabenkonto in Einzelbewegungen,
   Abstimmung mit dem Hauptbuch.
5. Rückvergütung: Umsatzermittlung aus gebuchten Belegen (Mitglieder-/Nichtmitglieder-/Nebengeschaeft, Bezug/Absatz),
   USt-Korrektur nach § 17 UStG aus dem Originalbeleg, Hoechstbetrag nach § 22 KStG / R 22 KStR.
6. Dividendenabrechnung, Kapitalertragsteuer, Auszahlung bzw. Zuschreibung.
7. Verlustdeckung. *(#251)*
8. Studio-Masken (Genossenschaftsstammdaten, Ergebnisverwendungs-, Rückvergütungs-, Verlustdeckungsassistent,
   Beschluesse, Mitgliederabrechnung, Nebenbuchabstimmung) - als eine Laufmaske mit Schritten und fuenf Listen.
9. Musterjahrtest mit Referenzfall, DATEV-Export, Saldenvortrag. *(Musterjahr ueber drei Jahre, Spiegel, DATEV-Saetze)*

## Fachliche Pruefpunkte (vor produktiver Buchung mit Pruefungsverband/Steuerberater klaeren)

Bis zur Klaerung bucht kein Lauf produktiv, der einen dieser Punkte beruehrt; der Lauf weist sie als offene Punkte aus.

* § 38 Satzung: Wortlaut-Auslegung (`NO_MINIMUM`) gegen Kappung (`CAP_AT_TARGET`); massgebliche Bilanzsumme.
* ~~Kapitalertragsteuer bei Zuschreibung~~ **entschieden 30.11.2026:** Zugeschrieben wird die Nettodividende nach
  Steuerabzug; eine Bruttozuschreibung mit Steueruebernahme durch die eG ist ohne dokumentierte steuerliche Freigabe
  unzulaessig und im System nicht vorgesehen. Zufluss nach § 44 Abs. 2 EStG (bestimmter Auszahlungstag, sonst Tag nach
  dem Beschluss). Offen: Rundung der Kapitalertrag- und Kirchensteuer; Anmeldung und Abfuehrung (Gap-Analyse
  `docs/quality-assurance/geno-production-readiness-gap-20261130.md`).
* Mitglieder mit Betriebsvermoegen und Koerperschaften (Abstandnahme, § 44a Abs. 4/5 EStG).
* Dividende fuer im Geschaeftsjahr ausgeschiedene Mitglieder.
* Rückvergütung: Abgrenzung Mitglieder-/Nichtmitgliedergeschaeft je Sparte, einheitliche Saetze, § 24 UStG-Umsaetze.
* Nachtraegliche Abschlussaenderung nach Feststellung (§ 48 GenG).

## Konsequenzen

* Satzungsaenderungen sind neue Profilversionen mit Gueltigkeit, kein Code-Release.
* Die Kontrollen des Vorschlags (Mindestzufuehrungen gedeckt, verteilbares Ergebnis nicht ueberschritten) sind
  Voraussetzung jedes Beschlusses.
* Andere Rechtsformen (GmbH-Gewinnverwendung, KG-Kapitalkonten) koennen denselben Aufbau nutzen, sind aber nicht Teil
  dieser Entscheidung.
