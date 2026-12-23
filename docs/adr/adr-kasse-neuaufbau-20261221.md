---
title: Neuaufbau der Kasse (Barverkauf)
status: accepted
owner: Claude Code
type: adr
last_reviewed: 2026-12-22
---

# Neuaufbau der Kasse (Barverkauf)

**Status:** Accepted (Nutzerauftrag 21.12.2026: "POS neu aufbauen", Vorlage: Historie und bekannte Open-Source-Kassen)
**Datum:** 2026-12-21

## Kontext

Das Kassenterminal wurde am 22.10.2026 (`deeb707b4`) durch eine Platzhalterliste ersetzt; seitdem kann niemand an der
Kasse verkaufen. Fiskaldienst, Tagesabschluss, Retoure und die Bausteine unter `components/pos` blieben.

### Was das alte Terminal konnte - und was nicht wiederkommt

Wieder aufzunehmen: Artikelkacheln mit Favoriten, Suche, Scanner ohne Fokusfeld, Menge vorab, Rabatt je Position,
Wechselgeld, geteilte Zahlung, geparkte Bons, Touch-Bedienfeld, Kundendisplay, Offline-Warteschlange.

Fehler, die nicht zurueckkommen duerfen:

| Altes Verhalten | Folge |
|---|---|
| Bon wies den ganzen Betrag mit 19 % aus | falscher Steuerausweis bei 7 % und 0 % |
| Preise und Steuersaetze kamen aus dem Browser | manipulierbar, neben der Preisfindung |
| Netto-Verkaufspreis wurde als Bruttopreis kassiert | Umsatzsteuer nicht eingenommen |
| Positionen ueber die EAN verknuepft | Artikel ohne EAN fielen zu einer Position zusammen |
| Jeder Fehler landete in der Offline-Warteschlange | fachliche Ablehnungen wurden als "gespeichert" gemeldet |
| Tara, Schublade, Einlage meldeten Erfolg ohne Wirkung | Anzeige ohne Vorgang |
| Bon war kein Beleg | kein Bestandsabgang, keine Fristen- und Sachkundepruefung |

### Vergleich (21.12.2026; Lizenz an der Quelle gelesen)

| System | Lizenz | Uebernommenes Prinzip |
|---|---|---|
| [Odoo `point_of_sale`](https://github.com/odoo/odoo/tree/master/addons/point_of_sale) | LGPL-3 | mehrere Bons gleichzeitig offen, Kassensitzung mit Anfangs- und Endbestand, Abgleich nach Offline-Betrieb |
| [Open Source POS](https://github.com/opensourcepos/opensourcepos) | MIT mit Hinweispflicht | Verkauf parken, Rueckgabe, Kassensturz (Cash up) |
| [logicPOS](https://github.com/logicpulse/logicPOS) | GPL-3.0 | Touch-Kacheln je Warengruppe |
| [Posnic](https://github.com/Posnic/POS) | AGPL-3.0 | keine Uebernahme |
| uniCenta oPOS | GPL-3.0 (laut [SourceForge](https://sourceforge.net/projects/unicentaopos/)) | keine Uebernahme; amtliches Quellarchiv nicht geprueft |

Uebernommen werden Ablaeufe, kein Quelltext, keine Texte, keine Bilder. Keines der Systeme wird eingebunden.
Einzelhandel ist der Fall; Gastronomie (Tische, Kueche) ist nicht Ziel.

### Recht

[AEAO zu § 146a AO und KassenSichV](https://ao.bundesfinanzministerium.de/ao/2026/Abgabenordnung/Vierter-Teil/Zweiter-Abschnitt/Erster-Unterabschnitt/Paragraf-146a/inhalt.html),
gelesen am 21.12.2026: Fuer jeden Vorgang wird unmittelbar eine Transaktion gestartet (§ 2 KassenSichV); abzusichern
sind auch Belegabbrueche und nicht abgeschlossene Geschaeftsvorfaelle; vor Belegausgabe und Kassenabschluss ist der
Vorgang zu beenden. Die Mindestangaben des Bons stehen in § 6 KassenSichV. Keine Rechtsberatung; die Abnahme mit
Steuerberatung und echter TSE bleibt Freigabekriterium.

## Entscheidungen

1. **Der Bon ist ein DocFlow-Beleg `pos_receipt`.** Mit der ersten Position entsteht der Entwurf samt Nummer; Fristen-
   und Sachkundepruefung laufen ueber die gemeinsame Freigabe. Kein eigenes Verkaufsmodell.
2. **Die TSE-Transaktion beginnt mit der ersten Position**, nicht mit der Zahlung. Kennung = Belegkennung.
3. **Parken = der Entwurf bleibt offen.** Der Tagesabschluss sperrt, solange Bons offen sind.
4. **Abbruch wird signiert** und der Beleg `cancelled`. Kein Loeschen, Nummer bleibt erhalten.
5. **Preis, Steuersatz und Summen rechnet nur der Server.** An der Kasse gilt der Bruttopreis je Einheit auf den Cent;
   Netto und Steuer werden je Position herausgerechnet.
6. **Reihenfolge beim Bezahlen:** Probelauf aller Pruefungen und Buchungen (wird zurueckgerollt), dann Signatur, dann
   Freigabe, Lagerabgang, TSE-Nachweis und `completed`. Scheitert der letzte Schritt, ist der Bon signiert und nicht
   mehr aenderbar; erneutes Abschliessen holt ihn nach, ohne zweite Signatur.
7. **Erloes bucht der Tagesabschluss**, nicht der einzelne Bon (keine Doppelbuchung).
8. **Zahlarten zuerst bar und Karte.** Kauf auf Rechnung laeuft ueber Lieferschein und Rechnung.
9. **Storno und Retoure brauchen eine eigene Signatur.** Die Umwandlung `pos_receipt` -> `pos_storno`/`pos_retoure`
   uebernahm frueher die Signatur des Originals. Seit K3 laeuft beides ueber `app/services/pos_ruecknahme.py`; ein
   Kassenbon laesst sich gar nicht mehr umwandeln (auch nicht in Rechnung oder Gutschrift, siehe 7).
10. **Grundlage jeder Ruecknahme ist der Originalbon.** Preis, Rabatt, Steuersatz und Charge kommen von dort. Storno
    nur fuer den ganzen Bon und nur, solange nichts zurueckgegeben ist; sonst Rueckgabe bis zur Restmenge. Die letzte
    Teilrueckgabe nimmt den Restbetrag, damit kein Cent stehen bleibt. Auf die Karte geht hoechstens zurueck, was mit
    Karte bezahlt wurde. Nicht wieder verkaeufliche Ware geht nicht ins Lager.
11. **DocFlow fuehrt Ruecknahmen positiv**, wie die Gutschrift. Negativ werden Betraege nur in Signatur und auf dem Bon.
12. **Ein Kassentag je Tag und Kasse.** Verkauf und Ruecknahme beginnen nur bei geoeffneter Kasse des laufenden Tages.
    Nach Mitternacht lassen sich angefangene Bons noch abschliessen; dann ist erst der alte Tag abzuschliessen.
13. **Anfangsbestand = gezaehlter Endbestand des Vortags.** Frei angegeben wird er nur am ersten Kassentag. Weicht
    das Geld ab, ist das eine Einlage oder Entnahme, keine stille Korrektur.
14. **Anfangsbestand, Einlage und Entnahme sind Kassenvorgaenge mit eigener TSE-Transaktion**, aber kein Umsatz.
15. **Alle Betraege des Abschlusses rechnet der Server** aus den signierten Vorgaengen. Vom Kassierer kommt nur die
    Zaehlung; den Sollbestand sieht er erst danach. Jede Differenz braucht eine Begruendung.
16. **Reihenfolge beim Abschluss:** Pruefungen und Probebuchung, Zaehlung festhalten, DSFinV-K-Abschluss, Buchung.
    Nach einem Abbruch setzt derselbe Aufruf mit der festgehaltenen Zaehlung fort. Danach ist der Tag unveraenderlich.
17. **Ein Tag mit simulierter TSE wird nie gebucht** und vererbt keinen Bestand an den Echtbetrieb.
18. *(Fuer Karte ersetzt durch [ADR-FIN-CASH-001](adr-fin-cash-001-kasse-steuerfachlich-20261222.md), Abschnitt 3: Karte auf eigenes Verrechnungskonto; Bankeinzahlung bleibt auf Geldtransit.)* **Karte und Bankeinzahlung gehen auf Geldtransit** (SKR03 1360, SKR04 1460), nicht direkt auf das Bankkonto: Das
    Geld ist erst mit dem Kontoauszug auf der Bank. Konten je Kasse ueberschreibbar (`settings.konten`). Die Konten
    sind vom Steuerberater abzunehmen.
19. **Faellt die TSE aus, wird weiter verkauft** (AEAO zu § 146a AO, Nr. 7). Der Vorgang wird ohne Signatur als
    `AUSFALL` festgehalten, der Bon traegt den Vermerk "TSE ausgefallen". Ein Ausfallzeitraum je Kasse beginnt mit dem
    ersten Fehler und endet mit der naechsten gelungenen Signatur; er zaehlt seine Vorgaenge. Ein Vorgang, der im
    Ausfall begann, bleibt ohne Signatur, auch wenn die TSE vor dem Bezahlen zurueckkommt: eine Signatur mit falscher
    Beginnzeit waere schlechter als keine. Kassenbewegungen (Einlage, Entnahme) warten weiter auf ihre Signatur, sie
    haben keinen Kunden, der wartet. Der Tagesabschluss nennt die Vorgaenge ohne TSE.
20. **Ohne Netz verkauft die Kasse im Notbetrieb** mit den zuletzt geladenen Preisen, ohne Kunde, Rabatt und
    Pflanzenschutz. Der Notbon wird im Browser abgelegt, bevor er gedruckt wird; scheitert die Ablage, wird nicht
    kassiert. Abgelegt wird je Mandant der Anmeldung, nachgereicht ueber `POST /pos/notbons` genau einmal (Kennung).
    Solange Notbons warten, laesst sich der Kassentag nicht abschliessen.
21. **Der Server bucht einen Notbon zum bezahlten Preis** in den offenen Kassentag, ohne Signatur, mit Lagerabgang.
    Was nicht stimmt, wird nicht verworfen, sondern ein Klaerfall: abweichender Preis (gebucht), anderer Kalendertag
    (gebucht), Pflanzenschutz ohne Sachkundenachweis, unbekannter Artikel, nicht gedeckte Zahlung (nicht gebucht, alle
    Angaben im Klaerfall). Ohne offenen Kassentag bleibt der Notbon in der Warteschlange.
22. **Klaerfaelle werden erledigt, nie geaendert oder geloescht** (Trigger `pos_klaerfall_fest`). Erledigt wird mit
    einem Vermerk in der Klaerliste `pos/klaerfaelle`.

23. **Verkauft wird nur der Mehrzweckgutschein** (Paragraf 3 Abs. 15 UStG): ein Geldwert fuer alle Waren, bei Ausgabe
    nicht steuerbar. Einzweckgutscheine (Steuer schon bei Ausgabe) gibt es an der Kasse nicht. Gueltig bis zum Ende des
    dritten Jahres nach dem Verkauf (Paragrafen 195, 199 BGB); an der Kasse wird nicht ausgezahlt.
24. **Der Gutscheinverkauf ist ein eigener TSE-Vorgang `GUTSCHEIN`**, kein DocFlow-Beleg: Er ist keine Lieferung und
    hat keinen Lagerabgang. Er traegt eine nicht steuerbare Zeile (TSE-Satz `NULL`), der Gutschein mit Code ist zugleich
    sein Beleg. Gueltig wird der Gutschein mit der Signatur oder im TSE-Ausfall; die Vorgangskennung setzt einen
    unterbrochenen Verkauf fort.
25. **Eingeloest wird als Zahlart `gutschein` mit Code.** Auf der TSE steht die Einloesung als negative nicht steuerbare
    Zeile, die Ware zu ihrem Satz (DSFinV-K); die Zahlungen decken den Bon genau. Der Gutschein ist bis zur Signatur
    gesperrt; ein Storno bucht zurueck. Im Notbetrieb gibt es keinen Gutschein (Restwert nicht pruefbar).
26. **Das Gutscheinkonto wird nur fortgeschrieben** (`pos_gutschein_bewegungen`: Ausgabe, Einloesung, Rueckbuchung;
    Trigger `pos_gutschein_fest`). Der Restwert ist die Summe. Das Brutto je Satz der TSE fuehrt Gutscheine unter eigenen
    Schluesseln; der Tagesabschluss bucht Verkauf und Einloesung auf das Gutscheinkonto (SKR 03: 1700), Umsatz ist nur
    die Ware.
27. **Die Kundenanzeige ist ein zweites Fenster desselben Browsers** (ScreenDefinition `pos/customer-display`). Die
    Kasse schickt ihren Stand ueber einen Kanal des Browsers (`BroadcastChannel`, je Mandant). Die Anzeige liest nichts
    vom Server und schreibt nichts. Rueckgaben und Stornos erscheinen nicht.
28. **Die Schublade oeffnet nur mit Bargeld**: Barzahlung, Barerstattung, Einlage, Entnahme. Der Impuls geht ueber den
    verbundenen Bondrucker (ESC/POS). Ohne Bondrucker meldet die Kasse das, statt eine Oeffnung vorzutaeuschen.
    Eine Oeffnung ohne Vorgang gibt es nicht.
29. **Das Kartenterminal bleibt eigenstaendig** (Bestaetigung von Hand wie in K2). Die Belegnummer des Terminals kann
    mitgegeben werden, sie steht an der Kartenzahlung und auf dem Bon, nicht auf der TSE. Eine Anbindung (ZVT, O.P.I.)
    braucht einen Treiber am Kassenplatz und ist ein eigener Schritt.

## Schritte

| Schritt | Inhalt |
|---|---|
| K1 | Verkaufsdienst und API: anlegen, Positionen, Kunde, Sachkunde-Vorlage, parken, abbrechen, bezahlen, Bondaten |
| K2 | Verkaufsmaske (ScreenDefinition mit Spezialbaustein), Scanner, Touch, Bondruck; Browserabnahme |
| K3 | Storno und Retoure zum Originalbon mit eigener Signatur und Lagerzugang |
| K4 | Kassensitzung: Anfangsbestand, Einlage, Entnahme, Kassensturz, Tagesabschluss |
| K5 | TSE-Ausfall und Offline-Betrieb; nachtraegliche Bons mit Klaerliste fuer Pflanzenschutzverstoesse |
| K6a | Gutschein verkaufen und einloesen, Gutscheinkonto, Tagesabschluss |
| K6b | Kundendisplay, Schublade, Kartenterminal |

## Konsequenzen

- `/pos/retoure` (Preise aus der Anfrage) und die alten Wege fuer pausierte Verkaeufe sind entfernt.
- `/pos/checkout` ist entfernt (K5); offline kassierte Bons kommen ueber `POST /pos/notbons` mit Sachkundepruefung
  und Klaerliste. Die alte Warteschlange `pos-offline-queue.ts` (ungenutzt) ist entfernt.
- Neue Tabellen `domain_pos.pos_tse_ausfaelle` (Ausfallzeitraeume je Kasse) und `domain_pos.pos_klaerfaelle`, beide
  mit RLS je Befehl.
- Der Notbetrieb haelt die Preise nur im Speicher der geoeffneten Seite: Wer die Kasse ohne Netz neu laedt, kann
  nicht weiterverkaufen. Ein Offline-Start der Seite (Service Worker) ist nicht Teil von K5.
- `POST /pos/tagesabschluss` (alle Betraege aus dem Browser) und `/kasse/tagesabschluss/aktuell` sind entfernt; Kassenmasken, Kassenbuch und Finanzauswertung lesen `domain_pos.pos_tagesabschluesse`.
- Kasse und TSE lassen sich nur bei abgeschlossenem Kassentag wechseln.
- Rabatt von Hand: Grenze je Kasse (`rabatt_max_prozent` der Kasseneinstellung, ohne Eintrag 0 %); darueber nur die Verkaufsleitung. Artikel mit Rabattsperre bekommen nie Rabatt.
- Der Maskengenerator bekommt nur den neuen Bausteintyp `pos_workbench` (je ein Eintrag in `registry.ts`, `schema.ts` und `UniversalMaskRenderer.tsx`).
- Neue Tabellen `domain_pos.pos_gutscheine` und `domain_pos.pos_gutschein_bewegungen` (K6a), beide mit RLS je Befehl und
  unveraenderlich. Der Stumpf `domain_erp.gift_cards` (frisch ohne Fachspalten) und seine Listenbruecke sind entfernt;
  die Liste `pos/gift-cards` zeigt die Gutscheine der Kasse.
- Die Rueckgabe eines mit Gutschein bezahlten Bons erstattet bar oder auf die Karte; eine Gutschrift auf den Gutschein
  ist nicht vorgesehen. Die steuerliche Behandlung bleibt Teil der Abnahme mit der Steuerberatung.
