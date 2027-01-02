-- Mart ricerca bandi: proiezione record-level per la pagina 03_Cerca.
--
-- Grano: `id` (chiave del clean). Contiene solo le colonne usate da ricerca
-- e dettaglio (20 su 29): è un lookup, non un aggregato, ma non duplica
-- l'intero clean. Nessun filtro su `is_likely_update`: la ricerca attuale
-- mostra anche calendari/prove (comportamento invariato).
SELECT
    id,
    codice,
    titolo,
    figura_ricercata,
    descrizione,
    data_pubblicazione,
    data_scadenza,
    tipo_procedura,
    num_posti,
    is_graduatoria,
    status,
    categoria,
    settore,
    regione,
    provincia,
    ente,
    enti_riferimento,
    salary_min,
    salary_max,
    link_inpa
FROM clean_input
ORDER BY id
