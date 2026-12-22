-- Mart sintesi trasparenza: totali e quota bandi con almeno una comunicazione
-- OSSERVATA sul portale (non un giudizio sugli enti: molti enti a 0% possono
-- essere fuori dal canale inPA). Riga singola, nessuna PK naturale; esclusi
-- update di procedura e graduatorie. Il perimetro parte da prima_comunicazione_fonte.
SELECT
    COUNT(*) AS n_bandi,
    COUNT(DISTINCT ente) AS n_enti,
    COALESCE(SUM(CASE WHEN ha_comunicazioni THEN 1 ELSE 0 END), 0) AS n_con_comunicazioni,
    ROUND(
        100.0 * COALESCE(SUM(CASE WHEN ha_comunicazioni THEN 1 ELSE 0 END), 0) / NULLIF(COUNT(*), 0),
        1
    ) AS pct_con_comunicazioni
FROM clean_input
WHERE data_pubblicazione >= prima_comunicazione_fonte
  AND NOT is_graduatoria
  AND NOT is_likely_update
