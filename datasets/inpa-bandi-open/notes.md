# Note tecniche — inpa-bandi-open

## Fonte

**Portale inPA** (MEF/DFP) — API pubblica non documentata:
`https://portale.inpa.gov.it/concorsi-smart/api/concorso-public-area/search-better`.
Harvest settimanale con `scripts/harvest_bandi.py --status OPEN` (script source, richiede
`TOOLKIT_ALLOW_SCRIPT_SOURCE=1`; `purpose: api_harvest`).

Copertura: **enti che pubblicano su inPA**. Non include i concorsi pubblicati
solo in Gazzetta Ufficiale, 4ª serie speciale (ASL, università, ecc.). Vedi
Discussion `dataciviclab/dataciviclab#456`.

## Grano e chiave

- Una riga = un bando/avviso con `status = OPEN` (snapshot settimanale).
- `id` è la chiave naturale (UUID inPA), deduplicata con `ROW_NUMBER` in clean.
- `num_posti` azzera le sentinelle della fonte: valori tutti `9` (999/9999/...)
  e valori > 50.000 (graduatorie scolastiche); queste ultime alimentano
  `is_graduatoria = TRUE`.
- `is_likely_update` (regex ampia su titolo: calendari prove, rettifiche,
  graduatorie, scorrimenti, …) marca gli aggiornamenti di procedura che non
  sono nuovi bandi: i mart li escludono dai conteggi.

## Campi catturati e limiti dell'API

- Dal 2026-12-22 il raw conserva anche `descrizione_completa` (testo API
  `descrizione`, distinto da `descrizioneBreve`), `link_reindirizzamento`
  (`linkReindirizzamento`) e `tipi_procedure_gruppo`.
- `sedi` nell'API viva è una **lista piatta di stringhe** (`["Sicilia","Palermo"]`,
  in multi-sede `["Lombardia","Liguria","Milano","Genova"]`), non oggetti
  regione/provincia. Il harvest normalizza le varianti regione
  (`Friuli-Venezia Giulia`/`Friuli Venezia Giulia`, `Trentino-Alto Adige`/
  `Trentino Alto Adige`, accenti dei nomi bilingui) e ricostruisce la regione
  dalla provincia quando l'API restituisce solo quella (`Roma` → `Lazio`,
  mappa ISTAT in `scripts/province_regioni.py`). `Nazionale` non è una regione
  né una provincia: resta NULL. **Non esiste un campo comune**: il comune è
  ricostruibile solo come ente datore (`ente = 'Comune di …'`), non come sede
  del posto.
- `allegatoMediaId` (UUID presente in ~94% dei bandi) non è salvato: senza
  endpoint media non è leggibile. `group`, `importaCandidature`, `options`,
  `tests`, `numCandidaturePending/Submitted`, `procedureStatusLabel`, `status`
  ed `ente` sono null nel campione API.
- `data_pubblicazione` è la data di pubblicazione inPA (`dataPubblicazione`),
  usata come proxy della data di apertura candidature; l'API non espone un
  campo separato «apertura». `data_scadenza` è la scadenza candidature.

## Pulizia clean (qualità fonte)

- date: `data_pubblicazione`, `data_scadenza`, `data_visibilita` tenute solo se
  l'anno è tra 2000 e 2100 (scarta refusi come `2926-11-27`);
- `num_posti` solo se positivo e non sentinella (tutti-`9`, >50.000 → NULL);
- `salary_min`/`salary_max` solo se > 0;
- record di prova della fonte esclusi solo per titoli-placeholder brevi o
  marcatori espliciti (`Test`, `Prova`, `Bando test`, `Prova errore`, `_TEST`,
  “non presentare candidature”): non si filtra la parola `test` dentro titoli
  lunghi (es. “Crash test engineer”, “Test ed ottimizzazione del codice”);
- `is_likely_update` copre anche `convocazione`, `ammessi`, `prova finale`,
  `prove concorsuali`, `pubblicazione … graduatoria`, `graduatoria finale`/
  `definitiva` (calendari, esiti e aggiornamenti con posti gonfiati).

## Mart

- `mart_trend_anno` — serie/KPI per anno di pubblicazione; esclude
  `is_graduatoria` e `is_likely_update`.
- `mart_scadenze_calendario` — bandi aperti per data di scadenza futura
  (`data_scadenza >= CURRENT_DATE`); `posti_totali` può essere NULL se nessun
  bando della data dichiara posti.
- `mart_enti`, `mart_geografia_bandi`, `mart_profili_ricercati`,
  `mart_tipo_procedura` — viste dello snapshot corrente (solo `OPEN`, senza
  aggiornamenti/graduatorie, con `data_scadenza >= CURRENT_DATE` alla data del
  run). Lo snapshot è settimanale: i conteggi riflettono l'ultimo run e
  possono includere bandi scaduti fino al refresh successivo.
  `mart_geografia_bandi` esclude le righe multi-regione e quelle senza regione
  (dichiarato in dashboard).
- `mart_ranking_ente` — nuovo, grano `[anno, ente]`: conteggio bandi validi per
  anno e media posti; include anche enti con bandi senza `num_posti`
  (`posti_totali` somma i valori non null).
- `mart_profili_ricercati` normalizza `figura_ricercata` in bucket larghi; il
  bucket `Altro` raccoglie le figure non mappate.
- `mart_ultimo_aggiornamento` — riga singola con `data_pubblicazione` più
  recente dello snapshot; alimenta la data mostrata nelle pagine della
  dashboard senza leggere il CLEAN.

Tutti i mart escludono gli aggiornamenti (`is_likely_update = FALSE`), e i mart
di ranking/geografia escludono anche `is_graduatoria`. Regole in
`mart.validate.table_rules`.

## Verifiche

- Run completo 2026-12-22 dopo i fix: **1.633 righe** clean, 29 colonne, 7/7
  mart validati, readiness `ready (8/8)`; `regione` NULL solo per 40 righe
  `Nazionale` + 1 senza `sedi`; 86 righe `is_likely_update`; nessuna data
  >2100, nessun `num_posti`/salary non positivo; titoli test filtrati. Trend
  2026: 1.528 bandi / 32.092 posti, 844 enti.
- Test di contratto/harvest in `tests/test_harvest_bandi.py` e
  `tests/test_mart_semantica.py`; warning RAW `date_year_out_of_range` su
  `data_scadenza` 2926 resta visibile in RAW, il CLEAN lo azzera.

## Mart ricerca (2027-01-02)

- Nuovo `mart_bandi_ricerca` (proiezione per la pagina 03_Cerca): **20 colonne
  su 29**, chiave `[id]`, senza filtro `is_likely_update` (la ricerca mostra
  anche calendari/prove, comportamento invariato). Contiene solo i campi di
  ricerca e dettaglio: non è una copia del clean.
- `dashboard/sources.py` non usa più `query_clean`: filtri (OPEN, non
  graduatorie, regione/tipo, testo) in pandas sul mart; la finestra scadenza
  è la maschera pura `logic.in_finestra` (basata su `logic.finestra_scadenza`),
  con test. La ricerca per testo non interpola più SQL (niente quote da
  escapare).
- Test: `tests/test_mart_semantica.py` (proiezione + parità EXCEPT con il
  clean locale) e `tests/test_dashboard_logic.py` (policy: sources/pagina
  senza clean, finestra scadenza).
