-- Mart ultimo aggiornamento: data di pubblicazione più recente nello snapshot
-- Riga singola; sostituisce la lettura diretta del CLEAN nella dashboard.
SELECT
    MAX(data_pubblicazione) AS data_pubblicazione
FROM clean_input
