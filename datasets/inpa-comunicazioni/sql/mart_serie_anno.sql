-- Mart serie comunicazioni per anno: quante comunicazioni di procedura pubblicate
SELECT
    EXTRACT(YEAR FROM data_pubblicazione) AS anno,
    COUNT(*) AS n_comunicazioni,
    COUNT(DISTINCT concorso_id) AS n_concorsi,
    COUNT(DISTINCT ente) AS enti_distinti
FROM clean_input
WHERE data_pubblicazione IS NOT NULL
GROUP BY 1
ORDER BY 1
