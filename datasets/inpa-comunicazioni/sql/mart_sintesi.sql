-- Mart sintesi comunicazioni: totali di periodo (riga singola, nessuna PK naturale)
SELECT
    COUNT(*) AS n_comunicazioni,
    COUNT(DISTINCT concorso_id) AS n_concorsi,
    COUNT(DISTINCT ente) AS enti_distinti,
    COUNT(DISTINCT categoria) AS categorie_distinte,
    MIN(data_pubblicazione) AS prima_data,
    MAX(data_pubblicazione) AS ultima_data
FROM clean_input
