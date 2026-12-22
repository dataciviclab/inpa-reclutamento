-- Mart ranking ente per anno: quanti concorsi banditi da ciascun ente
-- Risponde a: quali enti (e quali comuni come ente datore) bandiscono più concorsi?
SELECT
    EXTRACT(YEAR FROM data_pubblicazione) AS anno,
    ente,
    COUNT(*) AS n_bandi,
    SUM(num_posti) AS posti_totali,
    ROUND(AVG(num_posti), 1) AS media_posti_per_bando
FROM clean_input
WHERE data_pubblicazione IS NOT NULL
  AND NOT is_graduatoria
  AND is_likely_update = FALSE
  AND ente IS NOT NULL
GROUP BY 1, 2
ORDER BY 1, 3 DESC, 2
