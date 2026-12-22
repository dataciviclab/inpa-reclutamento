-- Mart composizione categoria per anno: quota dei bandi per tipo di avviso
SELECT
    EXTRACT(YEAR FROM data_pubblicazione) AS anno,
    categoria,
    COUNT(*) AS n_bandi,
    SUM(num_posti) AS posti_totali,
    ROUND(
        100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY EXTRACT(YEAR FROM data_pubblicazione)),
        1
    ) AS quota_pct
FROM clean_input
WHERE data_pubblicazione IS NOT NULL
  AND NOT is_graduatoria
  AND is_likely_update = FALSE
  AND categoria IS NOT NULL
GROUP BY 1, 2
ORDER BY 1, 3 DESC, 2
