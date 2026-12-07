---
title: E-Rechnung nach EN 16931 aus der Steuerentscheidung - Dreiecksgeschaeft, ig. Lieferung, Ausfuhr
status: umgesetzt
stand: 2026-12-07
---

# E-Rechnung (EN 16931): Abbildung der Steuerfaelle

Vorgabe 07.12.2026 (fachliche Klaerung zum Dreiecksgeschaeft; Peppol-Codelisten 2026-Q4, § 14a Abs. 7 UStG).
Einzige Quelle ist die bei der Freigabe festgehaltene Steuerentscheidung je Position
(`app/services/erechnung_steuer.py`); keine zweite Steuerlogik in der E-Rechnung.

| Steuerfall | BT-118/151 | BT-119/152 | BT-121 | BT-120 | weitere |
|---|---|---|---|---|---|
| Dreiecksgeschaeft, erster Abnehmer (§ 25b) | AE | 0 | VATEX-EU-AE | Steuerschuldnerschaft des Leistungsempfaengers | BT-22 "Innergemeinschaftliches Dreiecksgeschaeft nach § 25b UStG"; BT-31/BT-48 = tatsaechlich verwendete USt-IdNrn. (erster/letzter Abnehmer); BT-117 0,00; BT-72/BT-80 |
| § 13b Inland | AE | 0 | VATEX-EU-AE | wie oben | kein § 25b-Hinweis |
| Innergemeinschaftliche Lieferung | K | 0 | VATEX-EU-IC | Steuerfreie innergemeinschaftliche Lieferung | BT-72, BT-80 mit Ort/PLZ (BR-IC-11/12, BR-DE-10/11) |
| Ausfuhr | G | 0 | VATEX-EU-G | Steuerfreie Ausfuhrlieferung | |
| Inland | S | Satz | - | - | |

Intern bleiben § 25b und § 13b getrennte Steuerfaelle (Kz 42/ZM gegen Kz 60), obwohl EN 16931 beide als AE fuehrt.

## Keine E-Rechnung, sondern Klaerung

* offene Steuerklaerung (`TAX_REVIEW_REQUIRED`) an einer Position,
* Steuerausweis bei AE/K/G,
* fehlende strukturierte Lieferanschrift im Bestimmungsland (K, Dreieck),
* fehlende Stammangaben des Verkaeufers (Anschrift, Rechnungskontakt mit Telefon und E-Mail, elektronische Adresse)
  oder elektronische Adresse des Kunden,
* eigene § 25b-Pruefung (`pruefe_dreieck`): BT-22, BT-31, BT-48, AE mit 0 %, BT-120/121, Steuer 0 - eine formal
  valide EN-16931-Rechnung erfuellt § 25b/§ 14a Abs. 7 nicht zwingend.

## Validierung mit dem offiziellen Validator

`scripts/einvoice_validator.py` laedt den KoSIT-Validator (1.6.3) und die XRechnung-Konfiguration 3.0.2
(2026-08-31) mit festgeschriebenen Pruefsummen und prueft synthetische Referenzrechnungen je Steuerfall
(`tests/einvoice_beispiele.py`): XRechnung UBL und CII im EN-16931-Profil (ZUGFeRD). Der Schritt laeuft im Quality
Gate; lokal mit `EINVOICE_VALIDATOR_DIR` auch als Test.

Beim ersten Lauf fielen alte Fehler auf und sind behoben: falsche CustomizationID (`urn:xoev-de:...` statt
`urn:xeinkauf.de:kosit:xrechnung_3.0` - keine XRechnung wurde als solche erkannt), Reihenfolge Description/Name,
fehlende elektronische Adressen (BT-34/49), Zahlungsanweisung (BG-16) und Verkaeuferkontakt (BT-41/42).

## ZUGFeRD-PDF (PDF/A-3) mit Mustangproject

Der erste Mustang-Lauf (2.26.0, mit veraPDF) zeigte: die PDF-Erzeugung scheiterte mit factur-x 3 vollstaendig (geaenderte
API), und das PDF waere nicht PDF/A-3-konform gewesen (Schriften nicht eingebettet, kein OutputIntent). Jetzt:
eingebettete TrueType-Schriften (Vera aus reportlab, auch als Startschrift), sRGB-OutputIntent (Profil aus littlecms
ueber Pillow), `factur-x.xml` per `generate_from_binary` (Profil EN 16931, XSD-Pruefung), Pflichthinweise (BT-22,
BT-120) auch im lesbaren Teil. Mustang: PDF/A, XML und Gesamtergebnis "valid" fuer alle Referenzrechnungen.

## Referenzvalidator im Betrieb

`beleg_erechnung.erzeuge_und_archiviere` prueft jede XRechnung vor dem Archivieren mit dem KoSIT-Validator
(`app/services/einvoice_validierung.py`). Abgelehnt = keine E-Rechnung (Meldungen an der Maskenaktion). Der
Pruefbericht (Validator- und Konfigurationsversion, Szenario, Dokument-Hash) liegt als eigenes Artefakt neben dem
Original im GoBD-Archiv (`Pruefbericht_XRechnung_<Nr>.xml`). Ohne Validator (kein Java/Netz) wird ein Vermerk
"nicht geprueft" mit Regelversion und Hash archiviert; mit `EINVOICE_VALIDIERUNG_PFLICHT=1` (Produktion) entsteht dann
keine E-Rechnung. Vorab angefordert statt abgelehnt: Ort/PLZ des Kunden (BR-DE-8/9); leere Elemente werden nie
erzeugt (PEPPOL-EN16931-R008).

Offen: Kategorien O, Z, E fuer weitere Steuerfaelle nach fachlicher Klaerung.
