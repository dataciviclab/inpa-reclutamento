# Note tecniche — inpa-insight (compose)

## Fonte e supporti

Compose mart-only sul repo `inpa-reclutamento`: support `bandi` =
`datasets/inpa-bandi-closed/dataset.yml`, `com` =
`datasets/inpa-comunicazioni/dataset.yml`. Niente RAW (`raw.enabled: false`):
il run ha bisogno degli output clean dei due support.

- Una riga del clean compose = un bando chiuso con le sue comunicazioni
  aggregate (`n_comunicazioni`, prima/ultima comunicazione,
  `ha_comunicazioni`, `giorni_prima_comunicazione`,
  `prima_comunicazione_fonte` = prima data coperta dalla fonte comunicazioni).
- Chiave: `id` (PK del bando chiuso; il join con le comunicazioni è aggregato
  per `concorso_id`).
- **Perimetro**: i mart dell'insight considerano solo bandi pubblicati da
  `prima_comunicazione_fonte` in poi (nella fonte attuale 2025-10-30), perché
  prima di quella data non esistono comunicazioni nell'API inPA: senza filtro
  gli anni vecchi risultano 0% per costruzione e la trasparenza è fuorviante.

## Mart

- `mart_sintesi` — nuova riga singola: bandi chiusi validi (esclusi
  `is_graduatoria` e `is_likely_update`), enti distinti, bandi con almeno una
  comunicazione e percentuale.
- `mart_serie_anno` — nuovo, grano `[anno]` di pubblicazione: bandi,
  comunicazioni, quota con comunicazioni, mediana dei giorni bando → prima
  comunicazione.
- `mart_trasparenza_ente` — quota di bandi con almeno una comunicazione
  osservata per ente, con `HAVING COUNT(*) >= 5`, solo bandi già scaduti
  (`data_scadenza < CURRENT_DATE`) e validi. Dipende dalla data di esecuzione:
  sul nostro snapshot locale 2026-12-22 il taglio al 22/12 dà 1.289 enti, al
  22/11 (stesso snapshot) 1.178.
- `mart_tempi_per_ente` — mediana giorni bando → prima comunicazione per ente
  (`HAVING >= 3`), solo giorni > 0; `min/max/media` inclusi.
- `mart_serie_anno` — `mediana_giorni` calcolata solo sui giorni > 0; i conteggi
  e la quota restano su tutti i bandi validi del periodo.
- `mart_tempi_per_procedura` — tempi e quota comunicazioni per
  `tipo_procedura`; `media_gg`/`mediana_gg` calcolate solo sui giorni > 0,
  mentre `n_bandi_totali`/`n_con_comunicazioni`/`pct` restano su tutti i bandi
  validi del periodo.
- Denominatore: gli aggiornamenti di procedura non sono bandi nuovi e sono
  esclusi da conteggi e percentuali; i tempi > 0 evitano valori negativi da
  comunicazioni precedenti alla pubblicazione.
- Se la fonte comunicazioni è vuota, `prima_comunicazione_fonte` è NULL e la
  validazione CLEAN (`not_null`) fa fallire esplicitamente il run: non si
  allarga il perimetro a tutti i bandi con un fallback inventato.

## Limiti dell'indicatore (da leggere prima della scheda)

- **`pct_trasparenza` / `pct_con_comunicazioni`** = quota di bandi con almeno
  una comunicazione **osservata sul portale inPA**, non un giudizio sugli enti:
  molti enti a 0% (università, ricerca, ecc.) possono essere semplicemente
  fuori dal canale inPA o pubblicare altrove. La fonte comunicazioni cresce
  molto nel tempo (5 a ott-2025, 214 a nov-2025, oltre 1.000 a nov-2026):
  la quota misura anche la copertura della fonte.
- **2025 è parziale**: copertura dal 30/10 al 31/12 (circa due mesi); il 2026
  è osservato fino alla data dello snapshot (22/12) e solo sui bandi già
  chiusi. Non confrontare i livelli 2025 vs 2026 come se fossero anni omogenei.
- **Tempi**: mediane e medie usano solo bandi con comunicazione già pubblicata
  e con `giorni_prima_comunicazione > 0`; le coorti recenti risultano più
  rapide per costruzione (censura a destra: es. per i bandi di novembre 2026 al
  22/12 la finestra va da 22 giorni (pubblicati il 30/11) a 51 giorni
  (pubblicati l'1/11); mediana 20 gg). In `mart_tempi_per_ente` anche i
  conteggi (`n_bandi_con_comunicazioni`) e min/max riguardano solo i bandi con
  giorni > 0 (HAVING >= 3); in `mart_serie_anno` e `mart_tempi_per_procedura`
  i conteggi restano su tutto il perimetro valido e solo mediane/medie sono
  filtrate.
- **`mart_trasparenza_ente`** dipende da `CURRENT_DATE` (solo bandi scaduti):
  i valori cambiano tra un run e l'altro senza modifiche ai dati.
- Sui bandi con comunicazioni, 6 casi hanno giorni negativi (comunicazione
  datata prima della pubblicazione; 48 righe con giorni <= 0): le mediane li
  escludono (`> 0`), i conteggi li includono.
- Le comunicazioni orfane rispetto a open+closed (concorsi non presenti negli
  snapshot correnti, spesso recenti) restano fuori dal join.

## Regole e verifiche

- `clean.required_columns` + `clean.validate` (not_null/PK/min_rows) dichiarati
  nel `dataset.yml`; `description` aggiunta.
- Regole `table_rules` con `not_null` e `ranges` su percentuali 0-100.
- Test SQL su clean sintetico in `tests/test_mart_semantica.py` (incluso il
  filtro sul periodo coperto).
- Verifica locale 2026-12-22 (closed 22/12 + comunicazioni 22/12): sintesi
  **24.375 bandi** / **5.160 enti**, 2.407 con comunicazioni (9,9%); serie
  2025 (4.591 bandi, 393 con comunicazioni, 8,6%, mediana 41 gg) e 2026
  (19.784, 2.014, 10,2%, mediana 31 gg); trasparenza 1.289 enti (924 a 0%);
  tempi per ente 212, mediana 34,5 gg, max 327 gg; 346 righe comunicazioni
  (166 concorsi) hanno `concorso_id` non presente in open+closed (spesso
  recenti, in attesa del prossimo snapshot closed): restano fuori dal join,
  non inventano righe. Mediane/medie dei tempi escludono i giorni <= 0
  (48 righe, di cui 6 negative: comunicazioni precedenti alla pubblicazione);
  in `mart_tempi_per_ente` sono filtrati anche i conteggi, in `mart_serie_anno`
  e `mart_tempi_per_procedura` i conteggi restano su tutto il perimetro valido.
