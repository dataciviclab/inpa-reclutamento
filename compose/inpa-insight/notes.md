# Note tecniche — inpa-insight (compose)

## Fonte e supporti

Compose mart-only sul repo `inpa-reclutamento`: support `bandi` =
`datasets/inpa-bandi-closed/dataset.yml`, `com` =
`datasets/inpa-comunicazioni/dataset.yml`. Niente RAW (`raw.enabled: false`):
il run ha bisogno degli output clean dei due support.

- Una riga del clean compose = un bando chiuso con le sue comunicazioni
  aggregate (`n_comunicazioni`, prima/ultima comunicazione,
  `ha_comunicazioni`, `giorni_prima_comunicazione`).
- Chiave: `id` (PK del bando chiuso; il join con le comunicazioni è aggregato
  per `concorso_id`).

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
- `mart_tempi_per_procedura` — tempi e quota comunicazioni per
  `tipo_procedura`.
- Denominatore: gli aggiornamenti di procedura non sono bandi nuovi e sono
  esclusi da conteggi e percentuali; i tempi > 0 evitano valori negativi da
  comunicazioni precedenti alla pubblicazione.

## Regole e verifiche

- `clean.required_columns` + `clean.validate` (not_null/PK/min_rows) dichiarati
  nel `dataset.yml`; `description` aggiunta.
- Regole `table_rules` con `not_null` e `ranges` su percentuali 0-100.
- Test SQL su clean sintetico in `tests/test_mart_semantica.py`.
