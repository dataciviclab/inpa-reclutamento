-- Mart ranking regione per anno (solo bandi con una singola regione indicata:
-- le righe multi-sede o senza regione restano fuori dalla vista geografica).
SELECT
    EXTRACT(YEAR FROM data_pubblicazione) AS anno,
    regione,
    COUNT(*) AS n_bandi,
    SUM(num_posti) AS posti_totali,
    COUNT(DISTINCT ente) AS enti_diversi
FROM clean_input
WHERE data_pubblicazione IS NOT NULL
  AND NOT is_graduatoria
  AND is_likely_update = FALSE
  AND regione IS NOT NULL
  AND regione NOT LIKE '%|%'
GROUP BY 1, 2
ORDER BY 1, 3 DESC, 2
