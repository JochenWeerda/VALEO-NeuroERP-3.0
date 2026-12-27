---
title: POS und Kasse
type: how-to
audience: [endnutzer, power-user]
owner: Claude
status: aktiv
last_reviewed: 2026-12-22
version: 4.4.0
---

# POS und Kasse

Barverkauf am Tresen mit TSE-Signatur: Kasse öffnen, Bon erfassen, bar oder mit Karte bezahlen, Rückgabe und Storno
zum Originalbon, Einlage und Entnahme, Tagesabschluss mit Kassensturz und Z-Bon, Gutscheine (Abschnitt 11),
Kundenanzeige, Schublade und Kartenterminal (Abschnitt 12). Fällt die TSE oder das Netz aus, wird weiterverkauft
(Abschnitt 10).

Die Bilder zeigen einen Testmandanten mit simulierter TSE. Dort steht auf jedem Bon und jedem Abschluss
**„Testbetrieb“**; ein Tag mit simulierter TSE wird nie in der Finanzbuchhaltung gebucht.

## Voraussetzungen

- Recht **Verkauf bearbeiten**; es gilt für Verkauf, Rücknahme und Kassentag.
- Die Kasse ist eingerichtet: TSE (fiskaly oder Swissbit; Simulation nur im Testbetrieb), Lager, Steuerschlüssel der
  Artikel. Kasse und TSE lassen sich nur bei abgeschlossenem Kassentag wechseln.
- Artikel haben einen Verkaufspreis und einen Steuerschlüssel. Was nicht verkäuflich ist, zeigt die Kachel mit Grund
  (zum Beispiel „hat keinen Steuerschlüssel für den Verkauf“) und lässt sich nicht antippen.

## 1. Kasse öffnen

![Geschlossene Kasse mit Anfangsbestand](img/pos-kasse-oeffnen.webp)

1. **POS & Filialen → Kassen-Terminal** (`/pos/terminal`).
2. Ist die Kasse geschlossen, steht oben **„Die Kasse ist geschlossen“**; die Artikel sind gesperrt.
3. Am ersten Kassentag den Bargeldbestand eintragen. Danach übernimmt die Kasse den gezählten Endbestand des Vortags;
   weicht das Geld in der Schublade ab, buchen Sie die Abweichung als Einlage oder Entnahme (Abschnitt 6).
4. **Kasse öffnen**. Der Anfangsbestand wird signiert, ist aber kein Umsatz.

## 2. Verkaufen

![Bon mit zwei Artikeln](img/pos-kasse-bon.webp)

1. **Scannen**: Der Scanner arbeitet ohne Klick ins Suchfeld; die Eingabetaste übernimmt. Oder Artikelnamen tippen
   und die Kachel antippen. Jeder Tipp erhöht die Menge um eins.
2. Warengruppen (**Futter**, **Pflanzenschutz** …) filtern die Kacheln.
3. **Kunde** (optional): Feld „Ohne Kunde (Barverkauf)“. Mit Kunde gelten seine Preise; gewählte Rabatte bleiben.
4. Position antippen, um **Menge**, **Rabatt** oder **Charge** zu ändern oder die Position zu entfernen.

![Position bearbeiten](img/pos-kasse-position.webp)

- Rabatt von Hand nur bis zur Grenze dieser Kasse; darüber nur die Verkaufsleitung. Artikel mit Rabattsperre bekommen
  keinen Rabatt.
- Preise, Steuer und Summen rechnet der Server. Der Bon zeigt die Umsatzsteuer je Satz.
- Mit der ersten Position beginnt die TSE-Transaktion; der Bon hat ab dann seine Nummer.

### Was der Scanner lesen kann

Jeder Handscanner, der wie eine Tastatur tippt (USB oder Bluetooth, mit Eingabetaste am Ende), arbeitet an der Kasse.
Gelesen werden:

| Code | Beispiel | Ergebnis |
|------|----------|----------|
| Strichcode EAN-13, EAN-8, UPC-A, GTIN-14 | `4006381333931` | Artikel mit dieser GTIN, gleich in welcher Länge sie im Stamm steht |
| GS1-Datenmatrix oder GS1-128 | `(01)04006381333931(10)P-42` | Artikel und **Charge** P-42 an der Position |
| QR-Code (GS1 Digital Link) | `https://id.gs1.org/01/04006381333931/10/P-42` | Artikel und Charge wie oben |
| Artikelnummer oder Lieferantencode | `SYN-K-ZANGE` | Artikel mit dieser Nummer oder Kennung |

Zweimal dieselbe Charge gescannt zählt die Menge hoch; eine andere Charge wird eine eigene Position. Zweidimensionale
Codes (Datenmatrix, QR) brauchen einen 2D-Scanner. Der Scanner sollte das Gruppentrennzeichen (FNC1) mitsenden; die
Klammerform und den Digital Link liest die Kasse auch ohne.

Im Artikelstamm nimmt **Kennung anlegen** dieselben Codes an: in das Feld **Kennung** scannen, bei Art „GTIN/EAN“
wird die GTIN aus dem Code gespeichert (Register **Kennungen**). Eine GTIN gehört genau einem Artikel, auch wenn sie
einmal mit 13 und einmal mit 14 Stellen erfasst wird.

## 3. Bezahlen und Bon drucken

![Bar bezahlen mit Rückgeld](img/pos-kasse-bezahlen.webp)

1. **Bezahlen**.
2. **Bar**: erhaltenen Betrag eintippen oder einen Schein antippen; das Rückgeld steht darunter.
   **Karte**: den angezeigten Betrag am Kartenterminal eingeben; erst wenn das Terminal ihn bestätigt hat, das
   Häkchen setzen. Die Belegnummer vom Terminalstreifen kann eingetragen werden, sie steht dann auf dem Bon.
   **Geteilt**: den Kartenanteil eintragen, der Rest ist bar.
   **Gutschein**: Code eintippen und **Anrechnen** (Abschnitt 11); den Rest wie oben bar oder mit Karte.
3. **Bezahlt – Bon abschließen**. Jetzt ist der Bon signiert und nicht mehr änderbar.

![Kartenzahlung](img/pos-kasse-karte.webp)

![Bon bezahlt](img/pos-kasse-bezahlt.webp)

4. **Bon drucken** druckt den Kassenbeleg mit allen Angaben nach § 6 KassenSichV (Signatur, Zähler, Seriennummer,
   QR-Code). **Bondrucker verbinden** koppelt einmalig einen Bondrucker; ohne ihn druckt der Browser.
5. **Neuer Verkauf**.

![Kassenbeleg](img/pos-kasse-bondruck.webp)

## 4. Pflanzenschutz: Sachkundenachweis

Mittel, die nur an berufliche Anwender abgegeben werden dürfen, tragen auf der Kachel ein Schild. Mit so einem Artikel
im Bon lässt sich erst bezahlen, wenn der Nachweis erfasst ist.

![Sachkundenachweis nötig](img/pos-kasse-sachkunde-noetig.webp)

1. **Sachkundenachweis erfassen**.
2. Name im Nachweis, Nachweis-Nr., ausstellende Stelle und Abholer eintragen; Ausweis prüfen und abhaken. Es wird keine
   Ausweiskopie gespeichert.
3. **Nachweis übernehmen**, dann wie gewohnt bezahlen.

![Sachkundenachweis erfassen](img/pos-kasse-sachkunde.webp)

## 5. Parken, fortsetzen, abbrechen

![Bon parken](img/pos-kasse-parken.webp)

- **Parken**: Der Bon bleibt offen. Eine Notiz („Blauer Traktor“) hilft beim Wiederfinden.
- **Offene Bons** zeigt geparkte Bons; antippen setzt fort.
- **Abbrechen**: mit Grund. Der Abbruch wird signiert, Nummer und Positionen bleiben erhalten; gelöscht wird nichts.

![Offene Bons](img/pos-kasse-offene-bons.webp)

![Bon abbrechen](img/pos-kasse-abbruch.webp)

Solange ein Bon offen oder geparkt ist, lässt sich der Tag nicht abschließen.

## 6. Rückgabe und Storno

Grundlage ist immer der **Originalbon**: Preis, Rabatt, Steuersatz und Charge kommen von dort.

![Rückgabe zum Originalbon](img/pos-kasse-rueckgabe.webp)

1. **Rückgabe** → Bonnummer suchen → Bon antippen.
2. Je Position die Menge wählen. „Wieder verkäuflich, zurück ins Lager“ abwählen, wenn die Ware nicht zurück ins
   Lager geht (zum Beispiel defekt).
3. Grund wählen und **… € erstatten**. Bar zahlt die Kasse höchstens aus, was in der Kasse ist; auf die Karte geht
   höchstens, was mit Karte bezahlt wurde.
4. **Ganzen Bon stornieren** nimmt den Bon vollständig zurück, solange noch nichts zurückgegeben ist.
5. **Nachdrucken** druckt eine Kopie mit dem Vermerk „Nachdruck“.

![Rückgabe gebucht](img/pos-kasse-rueckgabe-gebucht.webp)

Jede Rückgabe und jedes Storno bekommt eine eigene Nummer (PRT-… bzw. PST-…) und eine eigene Signatur.

## 7. Einlage und Entnahme

![Kassentag mit Bewegungen](img/pos-kasse-kassentag.webp)

1. Im Bon oben **Kassentag**.
2. **Einlage** (zum Beispiel Wechselgeld geholt), **Zur Bank** (Bankeinzahlung) oder **Privatentnahme**.
3. Betrag und Grund eintragen, buchen. Die Bewegung wird signiert; ausgezahlt wird nie mehr, als in der Kasse ist.

![Bankeinzahlung buchen](img/pos-kasse-bewegung.webp)

## 8. Tagesabschluss

1. **Kassentag → Zum Tagesabschluss**.
2. **Bargeld zählen**: Anzahl je Schein und Münze. Den Sollbestand sehen Sie erst nach dem Zählen.
3. Optional den **Kassenschnitt des Kartenterminals** eintragen; weicht er von den Kartenzahlungen ab, meldet die Kasse
   das.
4. Bei einer Differenz die **Begründung** eintragen (ohne Begründung kein Abschluss).
5. **Kassentag abschließen**. Danach ist der Tag unveränderlich und wird gebucht (Kasse, Geldtransit für Karte und
   Bankeinzahlung, Erlöse je Steuersatz, Kassendifferenz).

![Bargeld zählen](img/pos-kasse-zaehlen.webp)

![Ergebnis des Tagesabschlusses](img/pos-kasse-abschluss.webp)

6. **Z-Bon drucken**: Umsatz bar und Karte, Brutto je Steuersatz, Anfangsbestand, Bareinnahmen, Einlagen, Entnahmen,
   Sollbestand, gezählt, Differenz mit Begründung. Den Z-Bon können Sie bis zum nächsten Öffnen erneut drucken.

![Z-Bon](img/pos-kasse-zbon.webp)

![Kasse nach dem Abschluss](img/pos-kasse-geschlossen.webp)

Geht der Abschluss mittendrin schief (zum Beispiel TSE nicht erreichbar), bleibt Ihre Zählung erhalten; ein erneuter
Klick setzt fort und bucht nur einmal. Nach Mitternacht lassen sich angefangene Bons noch abschließen, dann ist zuerst
der alte Tag abzuschließen.

## 9. Listen

| Liste | Route | Inhalt |
|-------|-------|--------|
| Tagesabschlüsse | `/pos/tagesabschluss` | Abgeschlossene Kassentage mit Kassensturz |
| TSE-Journal | `/pos/tse-journal` | Alle signierten Vorgänge, neueste zuerst: Verkauf, Rücknahme, Abbruch, Anfangsbestand, Einlage, Entnahme |
| Kassenbuch | `/fibu/kassenbuch` | Bargeldbestand je Kassentag |
| Rückgaben und Stornos | `/pos/retoure` | Rücknahmen mit Originalbon und Grund |
| Offene Bons | `/pos/suspended-sales` | Geparkte und angefangene Bons |
| Klärliste Kasse | `/pos/klaerfaelle` | Nachgebuchte Notbons und was an ihnen zu prüfen ist (Abschnitt 10) |
| Gutscheine | `/pos/gift-cards` | Verkaufte Gutscheine mit Restwert, Frist und Stand (Abschnitt 11) |

![Tagesabschlüsse](img/pos__tagesabschluss.webp)

![TSE-Journal](img/pos__tse-journal.webp)

![Kassenbuch](img/pos-kasse-kassenbuch.webp)

![Rückgaben und Stornos](img/pos__retoure.webp)

## 10. Wenn die TSE oder das Netz ausfällt

### TSE ausgefallen

Antwortet die TSE nicht (Gerät getrennt, Dienst gestört), verkauft die Kasse weiter. Über der Kasse steht seit wann
und warum die TSE ausgefallen ist und wie viele Vorgänge seitdem ohne Signatur festgehalten wurden. Sobald die TSE
wieder signiert, verschwindet der Hinweis von selbst.

![Hinweis „TSE ausgefallen“ über der Kasse](img/pos-kasse-tse-ausfall.webp)

Ein Bon aus dieser Zeit trägt statt Signatur und QR-Code den Vermerk **„TSE AUSGEFALLEN – Beleg ohne Signatur“**,
dazu Beginn und Ende des Vorgangs. Im TSE-Journal steht bei diesen Vorgängen „TSE-Ausfall“, und der Z-Bon nennt die
Zahl der Vorgänge ohne TSE.

![Bon während des TSE-Ausfalls](img/pos-kasse-bon-ausfall.webp)

Einlagen und Entnahmen warten dagegen auf die Signatur: Sie lassen sich erst wieder buchen, wenn die TSE antwortet.
Bitte die Störung beheben lassen und den Ausfall wie im Betrieb üblich dokumentieren.

### Keine Verbindung: Notbetrieb

Hat der Kassenplatz keine Verbindung zum Server, erscheint über der Kasse **„Keine Verbindung zum Server“** mit dem
Knopf **Notbetrieb starten**.

![Keine Verbindung zum Server](img/pos-kasse-offline.webp)

Im Notbetrieb wird mit den zuletzt geladenen Artikeln und Preisen verkauft:

1. Artikel antippen oder die Artikelnummer scannen; mit **−** und **+** die Menge ändern.
2. **Bar** oder **Karte** wählen. Bei Bar den erhaltenen Betrag eintragen; Karte nur, wenn das Kartenterminal selbst
   bezahlen kann – seinen Beleg zum Notbon legen.
3. **Kassieren und Notbon drucken**. Der Notbon wird zuerst im Kassenplatz gespeichert und dann gedruckt. Kann er
   nicht gespeichert werden, erscheint „bitte nicht kassieren“ – dann wird nichts verkauft.

![Notbetrieb](img/pos-kasse-notbetrieb.webp)

Im Notbetrieb gibt es keinen Kunden, keinen Rabatt und kein Pflanzenschutzmittel; diese Kacheln sind gesperrt.
**Die Seite nicht neu laden**: Die Preise liegen nur in der geöffneten Seite.

![Notbon](img/pos-kasse-notbon.webp)

Die Zahl der wartenden Notbons steht im Hinweis oben.

![Ein Notbon wartet auf das Nachbuchen](img/pos-kasse-notbon-wartet.webp)

### Nachbuchen

Ist die Verbindung zurück, **Notbetrieb beenden**. Die Kasse bucht die Notbons nach – auch von selbst, sobald das
Netz wieder da ist, und danach alle 30 Sekunden. Jeder Notbon wird genau einmal gebucht: zum bezahlten Preis, ohne
Signatur, mit Lagerabgang, in den offenen Kassentag.

![Notbon nachgebucht](img/pos-kasse-nachgebucht.webp)

Solange Notbons warten, steht über der Kasse **„… noch nicht nachgebucht“** mit dem Knopf **Jetzt nachbuchen**, und
der Tagesabschluss ist gesperrt: Die Notbons gehören in diesen Kassentag. Ist keine Kasse geöffnet, bleiben die
Notbons liegen, bis sie geöffnet ist.

### Klärliste

Was beim Nachbuchen nicht stimmt, landet in der **Klärliste Kasse** (`/pos/klaerfaelle`):

| Anlass | Was passiert ist | Gebucht? |
|--------|------------------|----------|
| Preis | Bezahlt wurde ein anderer Preis als der heutige | ja, zum bezahlten Preis |
| Kassentag | Der Notbon stammt von einem anderen Tag als der offene Kassentag | ja, im offenen Kassentag |
| Sachkunde | Pflanzenschutzmittel ohne Sachkundenachweis | nein |
| Artikel | Artikel unbekannt oder ohne Steuerschlüssel | nein |
| Freigabe | Zahlung deckt den Bon nicht oder Buchung abgelehnt | nein |

Ein nicht gebuchter Notbon steht mit allen Angaben im Klärfall; er muss von Hand nachgeholt werden.

![Klärliste Kasse](img/pos-kasse-klaerliste.webp)

Ist ein Fall geklärt, in der Zeile **Erledigen** wählen und eintragen, was geprüft oder nachgeholt wurde. Ein
Klärfall wird nie geändert oder gelöscht, nur erledigt.

![Klärfall erledigen](img/pos-kasse-klaerfall-erledigen.webp)

## 11. Gutscheine

Verkauft wird ein **Wertgutschein**: ein Geldbetrag, einlösbar für alle Waren (Mehrzweckgutschein). Beim Verkauf
fällt keine Umsatzsteuer an; sie entsteht erst mit der Ware, für die der Gutschein eingelöst wird. Ein Gutschein gilt
bis zum Ende des dritten Jahres nach dem Verkauf. Ausgezahlt wird er an der Kasse nicht.

### Gutschein verkaufen

![Gutschein verkaufen](img/pos-kasse-gutschein-verkaufen.webp)

1. Über dem Bon **Gutschein** wählen (nur bei geöffneter Kasse).
2. Wert eintippen oder antippen (10, 20, 25, 50 €), höchstens 10.000 €.
3. **Bar** oder **Karte**. Bei Karte erst verkaufen, wenn das Kartenterminal den Betrag bestätigt hat, dann das
   Häkchen setzen.
4. **Gutschein über … verkaufen**. Der Verkauf wird signiert, der Gutschein mit Code, Wert und Frist gedruckt.
   Er ist zugleich der Beleg des Verkaufs mit den TSE-Angaben. **Nachdrucken** druckt ihn noch einmal.

![Gutschein verkauft](img/pos-kasse-gutschein-verkauft.webp)

![Gedruckter Gutschein](img/pos-kasse-gutschein-druck.webp)

Bricht der Verkauf ab (Netz, Drucker), denselben Dialog noch einmal absenden: Er setzt den Verkauf fort und gibt
keinen zweiten Gutschein aus. Ein Gutschein, dessen Verkauf nicht signiert ist, lässt sich nicht einlösen. Fällt die
TSE aus, wird er ohne Signatur verkauft und gilt (Abschnitt 10).

### Gutschein einlösen

1. Beim Bezahlen den **Code** eintippen. Groß- und Kleinschreibung, Leerzeichen und Striche sind egal.
2. **Anrechnen**: Der Restwert wird angerechnet, höchstens die Bonsumme. Darunter steht, was noch zu zahlen ist.
3. Den Rest bar, mit Karte oder geteilt zahlen. Deckt der Gutschein den Bon, gibt es keine weitere Zahlart.
4. **Bezahlt – Bon abschließen**. Erst jetzt wird der Betrag vom Gutschein abgebucht.

![Gutschein angerechnet, Rest mit Karte](img/pos-kasse-gutschein-einloesen.webp)

![Bon mit Gutschein und Terminal-Beleg](img/pos-kasse-bon-gutschein-terminal.webp)

Auf dem Bon steht der Gutschein mit seinem Code als Zahlung. Ein Rest bleibt auf dem Gutschein. **Entfernen** nimmt
den Gutschein wieder aus der Zahlung, solange der Bon nicht bezahlt ist.

Ein Storno eines mit Gutschein bezahlten Bons bucht den Betrag auf den Gutschein zurück. Eine Rückgabe erstattet bar
oder auf die Karte wie jede Rückgabe.

Im Notbetrieb ohne Netz lässt sich kein Gutschein einlösen: Der Restwert kann nicht geprüft werden.

### Gutscheine ansehen

**POS & Filialen → Gutscheine** (`/pos/gift-cards`) listet alle verkauften Gutscheine mit Stand, Wert, Restwert und
Frist; ein Klick zeigt die Einzelheiten.

![Gutscheinliste](img/pos-kasse-gutscheinliste.webp)

### Im Tagesabschluss

Der Z-Bon nennt die verkauften und die eingelösten Gutscheine. Verkaufte Gutscheine stehen im Bargeld oder in der
Kartensumme, sind aber kein Umsatz. Sie werden auf das Gutscheinkonto (SKR 03: 1700) gebucht. Eingelöste Gutscheine
mindern dieses Konto. Der Umsatz ist nur die Ware, zu ihrem Steuersatz.

## 12. Kundenanzeige, Schublade und Kartenterminal

### Kundenanzeige

1. In der Kasse oben **Kundenanzeige**. Es öffnet sich ein eigenes Fenster.
2. Das Fenster auf den zweiten Bildschirm ziehen, der zum Kunden zeigt, und groß stellen (F11).
3. Die Anzeige folgt der Kasse: Positionen und Summe des laufenden Bons, nach dem Bezahlen „Vielen Dank!“ und das
   Rückgeld, ohne Bon „Guten Tag“. Rückgaben und Stornos erscheinen dort nicht.

![Kundenanzeige während des Verkaufs](img/pos-kasse-kundenanzeige.webp)

![Kundenanzeige nach dem Bezahlen](img/pos-kasse-kundenanzeige-bezahlt.webp)

Die Anzeige braucht denselben Browser und dieselbe Anmeldung wie die Kasse. Sie fragt nichts beim Server ab. Bleibt
sie leer, das Fenster schließen und über **Kundenanzeige** neu öffnen.

### Schublade

Die Schublade hängt am Bondrucker. Sie geht von selbst auf, wenn Bargeld fließt: nach einer Barzahlung, einer
Barerstattung, einer Einlage oder einer Entnahme. Nach einer reinen Karten- oder Gutscheinzahlung bleibt sie zu.

Ist kein Bondrucker verbunden, meldet die Kasse **„Kein Bondrucker verbunden: Schublade mit dem Schlüssel
öffnen“**. Bondrucker verbinden: Abschnitt 3.

### Kartenterminal

Das Kartenterminal ist nicht an die Kasse angeschlossen. Den Betrag zeigt der Bezahldialog an, eingegeben wird er
am Terminal. Bezahlt ist erst, wenn das Terminal den Betrag bestätigt hat. Dann im Dialog das Häkchen setzen. Die
Belegnummer vom Terminalstreifen kann eingetragen werden: Sie steht auf dem Bon und hilft beim Kassenschnitt im
Tagesabschluss. Wird ein Kartenbon storniert, die Gutschrift auch am Terminal buchen.

## Auf Tablet und Handy

Die Kasse passt sich der Breite an: Auf schmalen Geräten stehen Bon und Artikel untereinander, alle Knöpfe sind groß
genug zum Antippen, und die Seite scrollt nur in einer Richtung.

![Kasse auf dem Handy](img/pos-kasse-handy.webp)

## Häufige Meldungen

| Meldung | Ursache | Was tun |
|---------|---------|---------|
| Die Kasse ist nicht geöffnet. | Kassentag noch nicht geöffnet | Kasse öffnen (Abschnitt 1) |
| … hat keinen Steuerschlüssel für den Verkauf | Artikelstamm unvollständig | Steuerschlüssel im Artikel pflegen |
| Rabatt über der Grenze dieser Kasse | Rabatt von Hand zu hoch | kleineren Rabatt oder Verkaufsleitung |
| Abgabe nur mit Sachkundenachweis | Pflanzenschutzmittel für berufliche Anwender | Nachweis erfassen (Abschnitt 4) |
| Kassendifferenz … bitte begründen | Gezählt ≠ Soll | erneut zählen oder Begründung eintragen |
| … Bon(s) sind noch offen | geparkter oder angefangener Bon | Bon bezahlen oder abbrechen |
| Kasse und TSE lassen sich nur bei abgeschlossenem Kassentag wechseln | Einrichtung während des Tages | erst den Tag abschließen |
| TSE ausgefallen | TSE antwortet nicht | weiterverkaufen, Störung beheben lassen (Abschnitt 10) |
| Keine Verbindung zum Server | Netz oder Server weg | Notbetrieb starten (Abschnitt 10) |
| Erst den Notbon … nachbuchen | Notbons warten | Jetzt nachbuchen, dann abschließen |
| Der Notbon wurde nicht gespeichert, bitte nicht kassieren | Speicher des Kassenplatzes voll oder beschädigt | nicht kassieren, Betreuung rufen |
| Gutschein …: Der Verkauf ist noch nicht signiert. | Gutscheinverkauf wurde unterbrochen | Verkauf am selben Platz wiederholen |
| Gutschein … hat noch … €; mehr lässt sich nicht einlösen. | Restwert kleiner als der angerechnete Betrag | nur den Restwert anrechnen |
| Gutschein …: abgelaufen am … | Frist vorbei (Ende des dritten Jahres) | nicht einlösen |
| Ein Gutscheincode hat zwölf Zeichen | Code unvollständig vertippt | Code vom Gutschein ablesen |
| Kein Bondrucker verbunden: Schublade mit dem Schlüssel öffnen | Bondrucker nicht gekoppelt | Schlüssel nehmen, Bondrucker verbinden (Abschnitt 3) |
| Die Schublade ging nicht auf | Bondrucker antwortet nicht | Schlüssel nehmen, Bondrucker neu verbinden |
| Dieser Browser kann die Kundenanzeige nicht mit der Kasse verbinden | sehr alter Browser | aktuellen Browser verwenden |
| … ist keine gueltige GTIN (beim Anlegen einer Kennung) | Code ohne GTIN oder Ziffer vertippt | Strichcode der Ware scannen oder Art „Sonstige“ wählen |

## Bon und Geldtransit

Holen Sie für den elektronischen Bon die Zustimmung des Empfängers ein. Kartenzahlungen laufen über ein eigenes Verrechnungskonto. Übergeben Sie für Bargeldabgaben an die Bank die Transitreferenz an die Buchhaltung. Prüfen Sie beim DSFinV-K-Export 2.4 die Zuordnung des TSE-Zertifikats in `tse.csv`.

## Maskenregister

Vollständige Abdeckung: **18** App-Routen
(0 explizit in der Sidebar-Navigation).

| Maske | Route | Modul |
|-------|-------|-------|
| Historie | `/kasse/historie` | `@/pages/kasse/tagesabschluss` |
| Tagesabschluss | `/kasse/tagesabschluss` | `@/pages/kasse/tagesabschluss` |
| Customer Display | `/pos/customer-display` | `@/pages/pos/customer-display` |
| Gift Card Neu | `/pos/gift-card-neu` | `@/pages/pos/gift-cards` |
| :Id | `/pos/gift-card/:id` | `@/pages/pos/gift-cards` |
| Gift Cards | `/pos/gift-cards` | `@/pages/pos/gift-cards` |
| Klaerfaelle | `/pos/klaerfaelle` | `@/pages/pos/klaerfaelle` |
| Promotionen | `/pos/promotionen` | `@/pages/pos/promotionen` |
| Rabatt Neu | `/pos/rabatt-neu` | `@/pages/pos/rabatte` |
| :Id | `/pos/rabatt/:id` | `@/pages/pos/rabatte` |
| Rabatte | `/pos/rabatte` | `@/pages/pos/rabatte` |
| Retoure | `/pos/retoure` | `@/pages/pos/retoure` |
| Suspended Sales | `/pos/suspended-sales` | `@/pages/pos/suspended-sales` |
| Tagesabschluss | `/pos/tagesabschluss` | `@/pages/pos/tagesabschluss-enhanced` |
| Tagesabschluss Enhanced | `/pos/tagesabschluss-enhanced` | `@/pages/pos/tagesabschluss-enhanced` |
| Terminal | `/pos/terminal` | `@/pages/pos/terminal` |
| Tse Journal | `/pos/tse-journal` | `@/pages/pos/tse-journal` |
| Uebernahme Kasse | `/pos/uebernahme-kasse` | `@/pages/pos/uebernahme-kasse` |

## Masken im Detail

Für jede Route: Navigation, Bearbeitung, Ergebnis und typische Fehler.

### Historie

**Route:** `/kasse/historie` · **Modul:** `@/pages/kasse/tagesabschluss`

**Ziel:** Historie in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Historie — Bedienoberfläche](img/kasse__historie.webp)


**Schritte:**

1. Sidebar oder Suche: **Historie** öffnen (`/kasse/historie`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Tagesabschluss

**Route:** `/kasse/tagesabschluss` · **Modul:** `@/pages/kasse/tagesabschluss`

**Ziel:** Tagesabschluss in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Tagesabschluss — Bedienoberfläche](img/kasse__tagesabschluss.webp)


**Schritte:**

1. Sidebar oder Suche: **Tagesabschluss** öffnen (`/kasse/tagesabschluss`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Customer Display

**Route:** `/pos/customer-display` · **Modul:** `@/pages/pos/customer-display`

**Ziel:** Customer Display in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Customer Display — Bedienoberfläche](img/pos__customer-display.webp)


**Schritte:**

1. Sidebar oder Suche: **Customer Display** öffnen (`/pos/customer-display`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Gift Card Neu

**Route:** `/pos/gift-card-neu` · **Modul:** `@/pages/pos/gift-cards`

**Ziel:** Gift Card Neu in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Gift Card Neu — Bedienoberfläche](img/pos__gift-card-neu.webp)


**Schritte:**

1. Sidebar oder Suche: **Gift Card Neu** öffnen (`/pos/gift-card-neu`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### :Id

**Route:** `/pos/gift-card/:id` · **Modul:** `@/pages/pos/gift-cards`

**Ziel:** :Id in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![:Id — Bedienoberfläche](img/pos__gift-card__demo-1.webp)


**Schritte:**

1. Sidebar oder Suche: **:Id** öffnen (`/pos/gift-card/:id`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Gift Cards

**Route:** `/pos/gift-cards` · **Modul:** `@/pages/pos/gift-cards`

**Ziel:** Gift Cards in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Gift Cards — Bedienoberfläche](img/pos__gift-cards.webp)


**Schritte:**

1. Sidebar oder Suche: **Gift Cards** öffnen (`/pos/gift-cards`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Klaerfaelle

**Route:** `/pos/klaerfaelle` · **Modul:** `@/pages/pos/klaerfaelle`

**Ziel:** Klaerfaelle in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

**Schritte:**

1. Sidebar oder Suche: **Klaerfaelle** öffnen (`/pos/klaerfaelle`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Promotionen

**Route:** `/pos/promotionen` · **Modul:** `@/pages/pos/promotionen`

**Ziel:** Promotionen in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Promotionen — Bedienoberfläche](img/pos__promotionen.webp)


**Schritte:**

1. Sidebar oder Suche: **Promotionen** öffnen (`/pos/promotionen`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Rabatt Neu

**Route:** `/pos/rabatt-neu` · **Modul:** `@/pages/pos/rabatte`

**Ziel:** Rabatt Neu in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Rabatt Neu — Bedienoberfläche](img/pos__rabatt-neu.webp)


**Schritte:**

1. Sidebar oder Suche: **Rabatt Neu** öffnen (`/pos/rabatt-neu`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### :Id

**Route:** `/pos/rabatt/:id` · **Modul:** `@/pages/pos/rabatte`

**Ziel:** :Id in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![:Id — Bedienoberfläche](img/pos__rabatt__demo-1.webp)


**Schritte:**

1. Sidebar oder Suche: **:Id** öffnen (`/pos/rabatt/:id`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Rabatte

**Route:** `/pos/rabatte` · **Modul:** `@/pages/pos/rabatte`

**Ziel:** Rabatte in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Rabatte — Bedienoberfläche](img/pos__rabatte.webp)


**Schritte:**

1. Sidebar oder Suche: **Rabatte** öffnen (`/pos/rabatte`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Retoure

**Route:** `/pos/retoure` · **Modul:** `@/pages/pos/retoure`

**Ziel:** Retoure in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Retoure — Bedienoberfläche](img/pos__retoure.webp)


**Schritte:**

1. Sidebar oder Suche: **Retoure** öffnen (`/pos/retoure`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Suspended Sales

**Route:** `/pos/suspended-sales` · **Modul:** `@/pages/pos/suspended-sales`

**Ziel:** Suspended Sales in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Suspended Sales — Bedienoberfläche](img/pos__suspended-sales.webp)


**Schritte:**

1. Sidebar oder Suche: **Suspended Sales** öffnen (`/pos/suspended-sales`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Tagesabschluss

**Route:** `/pos/tagesabschluss` · **Modul:** `@/pages/pos/tagesabschluss-enhanced`

**Ziel:** Tagesabschluss in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Tagesabschluss — Bedienoberfläche](img/pos__tagesabschluss.webp)


**Schritte:**

1. Sidebar oder Suche: **Tagesabschluss** öffnen (`/pos/tagesabschluss`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Tagesabschluss Enhanced

**Route:** `/pos/tagesabschluss-enhanced` · **Modul:** `@/pages/pos/tagesabschluss-enhanced`

**Ziel:** Tagesabschluss Enhanced in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Tagesabschluss Enhanced — Bedienoberfläche](img/pos__tagesabschluss-enhanced.webp)


**Schritte:**

1. Sidebar oder Suche: **Tagesabschluss Enhanced** öffnen (`/pos/tagesabschluss-enhanced`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Terminal

**Route:** `/pos/terminal` · **Modul:** `@/pages/pos/terminal`

**Ziel:** Terminal in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Terminal — Bedienoberfläche](img/pos__terminal.webp)


**Schritte:**

1. Sidebar oder Suche: **Terminal** öffnen (`/pos/terminal`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Tse Journal

**Route:** `/pos/tse-journal` · **Modul:** `@/pages/pos/tse-journal`

**Ziel:** Tse Journal in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Tse Journal — Bedienoberfläche](img/pos__tse-journal.webp)


**Schritte:**

1. Sidebar oder Suche: **Tse Journal** öffnen (`/pos/tse-journal`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Uebernahme Kasse

**Route:** `/pos/uebernahme-kasse` · **Modul:** `@/pages/pos/uebernahme-kasse`

**Ziel:** Uebernahme Kasse in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Uebernahme Kasse — Bedienoberfläche](img/pos__uebernahme-kasse.webp)


**Schritte:**

1. Sidebar oder Suche: **Uebernahme Kasse** öffnen (`/pos/uebernahme-kasse`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

## Quellen und Reverse-Pflege

- `packages/frontend-web/src/app/navigation/domains/*.tsx` — Sidebar-Navigation.
- `packages/frontend-web/src/app/routing/route-inventory.gen.json` — Routen-Inventar.
- `docs/MASKEN.md` — Layout-Standard (Gewohnheits-Prinzip).

Reverse-Pflege: Bei neuen Routen Generator `scripts/generate_benutzerhandbuch_full.py`
ausführen; `mkdocs.yml`, `index.md` und `generate_inapp_help_map.py` mitziehen.
