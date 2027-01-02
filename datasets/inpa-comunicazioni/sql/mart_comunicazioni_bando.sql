-- Mart comunicazioni per bando: proiezione per il dettaglio in 03_Cerca.
--
-- Grano: `id` (chiave del clean); 6 colonne su 8, lette via `concorso_id`.
SELECT
    id,
    concorso_id,
    subject,
    categoria,
    data_pubblicazione,
    body
FROM clean_input
ORDER BY concorso_id, data_pubblicazione DESC, id
