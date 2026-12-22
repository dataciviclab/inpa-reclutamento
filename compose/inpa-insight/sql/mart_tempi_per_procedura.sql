-- Mart tempi per procedura: tempo medio bando → prima comunicazione per tipo.
-- Medie/mediane solo su bandi con comunicazione già pubblicata e giorni > 0:
-- le coorti recenti risultano più rapide per costruzione (censura a destra).
-- I conteggi (n_bandi_totali, n_con_comunicazioni, pct) restano su tutti i
-- bandi validi del periodo.
SELECT
    tipo_procedura,
    COUNT(DISTINCT id) AS n_bandi_totali,
    SUM(ha_comunicazioni) AS n_con_comunicazioni,
    ROUND(100.0 * SUM(ha_comunicazioni) / COUNT(*), 1) AS pct_con_comunicazioni,
    CAST(
        AVG(giorni_prima_comunicazione) FILTER (WHERE giorni_prima_comunicazione > 0) AS INTEGER
    ) AS media_gg,
    CAST(
        MEDIAN(giorni_prima_comunicazione) FILTER (WHERE giorni_prima_comunicazione > 0) AS INTEGER
    ) AS mediana_gg
FROM clean_input
WHERE data_pubblicazione >= prima_comunicazione_fonte
  AND NOT is_graduatoria
  AND NOT is_likely_update
GROUP BY 1
ORDER BY 6 DESC
