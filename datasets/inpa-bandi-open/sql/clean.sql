-- Clean: tipizzazione + normalizzazione del CSV flat prodotto da harvest_bandi.py
-- Input: raw_input (CSV da scripts/harvest_bandi.py --status OPEN)
-- Output: parquet normalizzato, una riga = un bando inPA

WITH typed AS (
    SELECT
        normalize_string(id)                                                    AS id,
        normalize_string(codice)                                                AS codice,
        normalize_string(titolo)                                                AS titolo,
        normalize_string(figura_ricercata)                                      AS figura_ricercata,
        TRY_CAST(normalize_string(descrizione) AS VARCHAR)                      AS descrizione,
        TRY_CAST(normalize_string(descrizione_completa) AS VARCHAR)             AS descrizione_completa,
        CASE WHEN EXTRACT(YEAR FROM TRY_CAST(data_pubblicazione AS DATE)) BETWEEN 2000 AND 2100
             THEN TRY_CAST(data_pubblicazione AS DATE) END                      AS data_pubblicazione,
        CASE WHEN EXTRACT(YEAR FROM TRY_CAST(data_scadenza AS DATE)) BETWEEN 2000 AND 2100
             THEN TRY_CAST(data_scadenza AS DATE) END                           AS data_scadenza,
        CASE WHEN EXTRACT(YEAR FROM TRY_CAST(data_visibilita AS DATE)) BETWEEN 2000 AND 2100
             THEN TRY_CAST(data_visibilita AS DATE) END                         AS data_visibilita,
        normalize_string(tipo_procedura)                                        AS tipo_procedura,
        normalize_string(tipi_procedure_gruppo)                                 AS tipi_procedure_gruppo,
        -- Sentinelle num_posti: due categorie di valori non reali
        -- 1) Valori "tutti 9" (9999/99999/999999): usati come N/D per gli "Elenchi di Idonei"
        -- 2) Valori > 50.000: graduatorie provinciali MIUR (aggiornamento liste, non bandi reali)
        CASE WHEN cast_int(num_posti) IS NOT NULL
                  AND cast_int(num_posti) > 0
                  AND NOT (regexp_matches(cast_int(num_posti)::VARCHAR, '^9+$') AND cast_int(num_posti) > 99)
                  AND NOT cast_int(num_posti) > 50000
             THEN cast_int(num_posti) END                                    AS num_posti,
        CASE WHEN cast_int(num_posti) IS NOT NULL
                  AND cast_int(num_posti) > 50000
             THEN TRUE ELSE FALSE END                                        AS is_graduatoria,
        -- Aggiornamenti di procedura (calendari, prove, approvazioni graduatorie):
        -- non sono bandi nuovi; trascinano i posti del bando originario nei totali.
        -- I mart li escludono da conteggi e somme; la ricerca può comunque trovarli.
        -- TRADEFF: regex volutamente ampio — preferibili falsi positivi a posti
        -- gonfiati (stesso tradeoff di inpa-bandi-closed).
        CASE WHEN regexp_matches(
                    LOWER(normalize_string(titolo)),
                    'calendario.*(prova|prove)|avviso.*prova|prove orali|prova scritta'
                    '|approvazione graduatoria|rettifica|scorrimento'
                    '|pubblicazione elenco|elenco integrale|elenco.*idonei'
                    '|rideterminazione|aggregazione.*procedur'
                    '|aggiornamento.*graduator|precisazion|contingente'
                    '|convocazione|ammessi|prova finale|prove concorsuali'
                    '|pubblicazione.*graduatoria|graduatoria finale|graduatoria definitiva'
                    '|calendari.*prova|estrazione.*prova|sorteggio.*prova'
                    '|ammissione +(alla +|candidat[oi].*)?prova'
                    '|risultati +(della +|del +|di +)?prova|comunicazione.*prova|^prova orale'
                    '|prova orale suppletiva|^graduatoria|graduatoria del concorso|graduatoria di cui'
                    '|ulteriore integrazione graduatoria|^graduatorie +[a-z]{1,2}[0-9]{2,3}'
                    '|integrazione graduatorie|consultazione.*esiti|esiti +(della +|del +|di +)?prova'
             )
             THEN TRUE ELSE FALSE END                                        AS is_likely_update,
        normalize_string(status)                                                AS status,
        normalize_string(status_label)                                          AS status_label,
        normalize_string(categoria)                                             AS categoria,
        normalize_string(settore)                                               AS settore,
        normalize_string(regione)                                               AS regione,
        normalize_string(provincia)                                             AS provincia,
        normalize_string(ente)                                                  AS ente,
        normalize_string(enti_riferimento)                                      AS enti_riferimento,
        normalize_string(categorie)                                             AS categorie,
        normalize_string(settori)                                               AS settori,
        normalize_string(sedi)                                                  AS sedi,
        CASE WHEN cast_double(salary_min) > 0
             THEN cast_double(salary_min) END                                  AS salary_min,
        CASE WHEN cast_double(salary_max) > 0
             THEN cast_double(salary_max) END                                  AS salary_max,
        normalize_string(link_inpa)                                             AS link_inpa,
        normalize_string(link_reindirizzamento)                                 AS link_reindirizzamento
    FROM raw_input
)
SELECT
    id, codice, titolo, figura_ricercata, descrizione, descrizione_completa,
    data_pubblicazione, data_scadenza, data_visibilita, tipo_procedura,
    tipi_procedure_gruppo, num_posti,
    is_graduatoria, is_likely_update,
    status, status_label, categoria, settore, regione, provincia, ente,
    enti_riferimento, categorie, settori, sedi,
    salary_min, salary_max, link_inpa, link_reindirizzamento
FROM typed
WHERE status = 'OPEN'
  -- Record di prova creati dagli enti: solo titoli-placeholder brevi o
  -- marcatori espliciti. NON filtrare la parola "test" dentro titoli lunghi
  -- (es. "Crash test engineer", "Test ed ottimizzazione del codice").
  AND NOT regexp_matches(
      lower(trim(titolo)),
      '^(test|prova|prova errore|test da eliminare|test +bando +asi'
      '|annullato *- *test|bando[ -]+(di[ -]+)?test|concorso +test|test[ _-]*[0-9]+'
      '|bagno a ripoli test pagamento|istruttore di vigilanza *- *test)$'
      '|_test$|non presentare candidature|non inviare domande'
  )
-- Dedup per PK: la paginazione parallela può duplicare un bando se l'API
-- aggiorna tra due richieste (stesso motivo di inpa-bandi-closed).
QUALIFY ROW_NUMBER() OVER (PARTITION BY id ORDER BY data_pubblicazione, titolo) = 1
