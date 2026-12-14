# Belegnummer und Entwurfsabruf am 14.12.2026

Die Maskenfamilie 1.29.0 reserviert serverseitig je Mandant, Belegart und Geschäftsjahr eine Nummer. Abbrechen vor dem ersten Speichern gibt sie zurück. Zum Unterbrechen „Als Entwurf speichern“ wählen. „Entwurf öffnen“ sucht die exakte Nummer in derselben Belegart. Die Pflichtfelder der Beleganlage gelten weiter.

Der erste erfolgreiche Speichervorgang verbraucht die Reservierung in derselben Transaktion wie der Beleg. Die Freigabe behält diese Nummer. Druck setzt einen gespeicherten Beleg voraus. Bestehende frei bezeichnete Entwürfe erhalten bei Freigabe weiterhin eine Nummer. Rückgaben bei geschlossenem Browser oder Netzabbruch sind ohne bestätigten Abbruch nicht garantiert. Keine zeitgesteuerte Wiedervergabe.

## Abnahme

71 gezielte Python-Tests einschließlich fünf neuer PostgreSQL-Fälle und drei Umwandlungsfällen bestanden. Lokaler Lauf mit --no-cov --noconftest und temporärer Migration in der zurückgerollten Prüftransaktion auf valeo_probe. 32 Vitest-Fälle bestanden. Alle neun Maskenfassungen sind synchron. Der lesende vor_push-Check meldet einen älteren Schemakopf. Die vollständige CI und Browserabnahme stehen aus.

Vor Einsatz Migration docflow_reserve_20261214 einspielen, Backend und Frontend gemeinsam bereitstellen. In zwei Fenstern unterschiedliche Nummern prüfen, eine Erfassung abbrechen, die andere speichern und über die Nummer öffnen. Nach Freigabe dieselbe Nummer erwarten.
