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
- `mart_trasparenza_ente` — quota di bandi con comunicazioni per ente, con
  `HAVING COUNT(*) >= 5`, solo bandi già scaduti (`data_scadenza < CURRENT_DATE`)
  e validi.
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

## Regole e verifiche

- `clean.required_columns` + `clean.validate` (not_null/PK/min_rows) dichiarati
  nel `dataset.yml`; `description` aggiunta.
- Regole `table_rules` con `not_null` e `ranges` su percentuali 0-100.
- Test SQL su clean sintetico in `tests/test_mart_semantica.py` (incluso il
  filtro sul periodo coperto).
- Verifica locale 2026-12-22 (closed 22/12 + comunicazioni 22/12): sintesi
  **24.385 bandi** / **5.158 enti**, 2.407 con comunicazioni (9,9%); serie
  2025 (4.590 bandi, 393 con comunicazioni, 8,6%, mediana 41 gg) e 2026
  (19.795, 2.014, 10,2%, mediana 31 gg); trasparenza 1.289 enti (924 a 0%);
  tempi per ente 212, mediana 34,5 gg, max 327 gg; 346 righe comunicazioni
  (166 concorsi) hanno `concorso_id` non presente in open+closed (spesso
  recenti, in attesa del prossimo snapshot closed): restano fuori dal join,
  non inventano righe. Mediane/medie dei tempi escludono i giorni <= 0
  (comunicazioni precedenti alla pubblicazione); i conteggi restano su tutto
  il perimetro.
