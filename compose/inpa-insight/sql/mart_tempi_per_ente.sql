-- Mart tempi: tempo medio bando → prima comunicazione per ente.
-- Solo bandi con comunicazione già pubblicata e giorni > 0: le coorti recenti
-- risultano più rapide per costruzione (censura a destra).
SELECT
    ente,
    COUNT(*) AS n_bandi_con_comunicazioni,
    AVG(giorni_prima_comunicazione)::INT AS media_giorni,
    MEDIAN(giorni_prima_comunicazione)::INT AS mediana_giorni,
    MIN(giorni_prima_comunicazione) AS min_giorni,
    MAX(giorni_prima_comunicazione) AS max_giorni
FROM clean_input
WHERE data_pubblicazione >= prima_comunicazione_fonte
  AND giorni_prima_comunicazione > 0
  AND NOT is_graduatoria
  AND NOT is_likely_update
  AND ente IS NOT NULL
GROUP BY ente
HAVING COUNT(*) >= 3
ORDER BY mediana_giorni DESC
