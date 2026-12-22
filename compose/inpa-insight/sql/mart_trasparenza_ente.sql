-- Mart trasparenza: % bandi con comunicazioni osservate per ente.
-- Non è un giudizio sugli enti: misura la quota di bandi con almeno una
-- comunicazione pubblicata sul portale inPA (molti enti a 0% possono essere
-- fuori dal canale). Dipende da CURRENT_DATE (data_scadenza < oggi).
-- Gli aggiornamenti di procedura (calendari, rideterminazioni…) non sono
-- bandi nuovi: esclusi dal denominatore, altrimenti la % viene diluita.
SELECT
    ente,
    COUNT(*) AS totale_bandi_chiusi,
    SUM(ha_comunicazioni) AS bandi_con_comunicazioni,
    ROUND(100.0 * SUM(ha_comunicazioni) / COUNT(*), 1) AS pct_trasparenza
FROM clean_input
WHERE data_pubblicazione >= prima_comunicazione_fonte
  AND NOT is_graduatoria
  AND NOT is_likely_update
  AND ente IS NOT NULL
  AND data_scadenza < CURRENT_DATE
GROUP BY ente
HAVING COUNT(*) >= 5
ORDER BY pct_trasparenza ASC
