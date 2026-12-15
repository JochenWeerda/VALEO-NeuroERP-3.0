-- Vor #338 auf dem Altschema ausführen. Kein Ergebnis ist kein Freigabenachweis.
-- Nur Zählwerte für den bereits autorisierten, in der Sitzung gesetzten Mandanten.
WITH kontext AS (
    SELECT NULLIF(current_setting('app.tenant_id', true), '') AS mandant
), artikel AS (
    SELECT a.einheit_preiseinheit AS original,
           CASE lower(regexp_replace(a.einheit_preiseinheit, '\s+', '', 'g'))
               WHEN '100kg' THEN 'dt' WHEN 'dz' THEN 'dt' WHEN '1000kg' THEN 't' WHEN 'to' THEN 't'
               WHEN 'ltr' THEN 'l' WHEN 'stk' THEN 'st'
               ELSE lower(btrim(a.einheit_preiseinheit)) END AS ziel
    FROM domain_inventory.articles a
    JOIN kontext k ON k.mandant = a.tenant_id
    WHERE btrim(k.mandant) <> ''
), einheiten AS (
    SELECT lower(m.einheit_kuerzel) AS ziel, count(*) AS treffer
    FROM domain_shared.artikel_mengeneinheiten m
    JOIN kontext k ON k.mandant = m.tenant_id
    WHERE m.aktiv
    GROUP BY lower(m.einheit_kuerzel)
), bewertung AS (
    SELECT CASE
        WHEN original IS NULL THEN 'ohne_angabe'
        WHEN original ~ '^\s*$' THEN 'leertext'
        WHEN treffer IS NULL THEN 'unbekannt'
        WHEN treffer > 1 THEN 'mehrdeutig'
        ELSE 'eindeutig'
    END AS befund
    FROM artikel LEFT JOIN einheiten USING (ziel)
)
SELECT count(*) AS gesamt,
       count(*) FILTER (WHERE befund = 'ohne_angabe') AS ohne_angabe,
       count(*) FILTER (WHERE befund = 'leertext') AS leertext,
       count(*) FILTER (WHERE befund = 'eindeutig') AS eindeutig,
       count(*) FILTER (WHERE befund = 'unbekannt') AS unbekannt,
       count(*) FILTER (WHERE befund = 'mehrdeutig') AS mehrdeutig
FROM bewertung
HAVING count(*) > 0;
