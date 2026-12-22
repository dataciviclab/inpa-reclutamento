-- Mart serie trasparenza per anno: quota bandi con comunicazioni osservate e
-- mediana dei giorni bando -> prima comunicazione (solo giorni > 0: le
-- comunicazioni prima della pubblicazione non entrano nella mediana; i
-- conteggi restano su tutti i bandi validi). 2025 è parziale (dal 30/10).
SELECT
    EXTRACT(YEAR FROM data_pubblicazione) AS anno,
    COUNT(*) AS n_bandi,
    COALESCE(SUM(CASE WHEN ha_comunicazioni THEN 1 ELSE 0 END), 0) AS n_con_comunicazioni,
    ROUND(
        100.0 * COALESCE(SUM(CASE WHEN ha_comunicazioni THEN 1 ELSE 0 END), 0) / NULLIF(COUNT(*), 0),
        1
    ) AS pct_con_comunicazioni,
    ROUND(
        MEDIAN(giorni_prima_comunicazione) FILTER (WHERE giorni_prima_comunicazione > 0),
        1
    ) AS mediana_giorni
FROM clean_input
WHERE data_pubblicazione IS NOT NULL
  AND data_pubblicazione >= prima_comunicazione_fonte
  AND NOT is_graduatoria
  AND NOT is_likely_update
GROUP BY 1
ORDER BY 1
