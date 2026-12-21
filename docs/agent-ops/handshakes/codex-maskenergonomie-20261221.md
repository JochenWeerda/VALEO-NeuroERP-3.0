# M2 Ergonomie – Übergabe

Der Nutzerbericht vom 21.12. ist unter docs/architecture/uix/maskenergonomie-20261221.md abgelegt.
Lokaler Benutzerpfad entfernt. Kapitel 15 liegt zusätzlich als JSON vor. Abschnitt 18 verweist auf PR #459.
Die Messwerte der Bildauswertung stammen aus dem Bericht. Sie wurden hier nicht neu erhoben.
Claude betreut weiterhin Saatgut und die lokale Laufzeit.

Aus packages/frontend-web den Befehl `node scripts/check-mask-density.mjs` mit Playwright Chromium ausführen.
Vorher fehlte expertDense die lokale CSS-Zuordnung. Nachher bestehen alle sechs Kombinationen.
Die virtuelle Tabelle folgt der Compilerhöhe und nutzt andere Höhen als die allgemeine CSS-Tabelle.
Die Messung verwendet den echten Compiler und VirtualDataTable in einer isolierten Testseite.
Als Nächstes vollständige Meridian-Masken mit beiden Rollen kalibrieren. Weitere Phasen aus Kapitel 13 bleiben offen.
