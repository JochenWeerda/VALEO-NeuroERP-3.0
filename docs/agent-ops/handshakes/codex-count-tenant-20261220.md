# M4 Inventurdifferenzen unter der Anwendungsrolle

Basis 8689ec1f nach #448 mit elf grünen PR-Prüfungen. Backend-Job 156024015731
führte die drei bisherigen Fälle in test_inventory_count_sheet_postgres.py aus.
Der vierte Fall prüft die Ablehnung einer fremden Inventur sowie die einmalige
Buchung der eigenen Differenz trotz Wiederholung. Die Schlussprüfung umfasst
beide synthetischen Zählzeilen in der bestehenden rückrollbaren Transaktion.

55 lokale Tests grün. Vier PostgreSQL-Tests gesammelt, Ausführung über CI.
DB-freier Preflight grün. Nächster Schritt ist der Nachweis der vier Fälle im
Backend-Job und die Prüfung des Stornos. CRM auf Port 3001 bleibt unerreichbar.
