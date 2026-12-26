# M4 · VK-05 Gruppen vorab prüfen

Der in #542 gemeldete Befund blieb nach dessen Merge bestehen. Der Fakturierungslauf prüft jetzt die vollständige Gruppenliste auf doppelte Kunden-/Währungspaare, bevor er einen Einzellauf startet.

Die PostgreSQL-Gegenprobe nutzt frische offene Lieferscheine im vorhandenen Test-Fixture. Nach der Ablehnung bleiben null Rechnungen und alle ursprünglichen Kandidaten erhalten. Anschließend prüft derselbe Test den gültigen Lauf, Teilerfolg und Wiederholung. Nächster Schritt ist der PostgreSQL-Nachweis in PR-CI.
