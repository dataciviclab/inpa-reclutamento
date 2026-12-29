# Note tecniche — inpa-bandi-closed

## Fonte

**Portale inPA** (MEF/DFP) — API pubblica non documentata:
`https://portale.inpa.gov.it/concorsi-smart/api/concorso-public-area/search-better`.
Harvest settimanale con `scripts/harvest_bandi.py --status CLOSED` (script source,
`purpose: api_harvest`; `workers=3`, timeout alto perché l'API è lenta sulle
pagine profonde).

Copertura: **enti che pubblicano su inPA**, bandi nello stato CLOSED. Restano
fuori i concorsi pubblicati solo in Gazzetta Ufficiale, 4ª serie speciale
(Discussion `dataciviclab/dataciviclab#456`).

## Grano e chiave

- Una riga = un bando/avviso chiuso; `id` (UUID inPA) è la chiave naturale,
  deduplicata in clean.
- `num_posti` azzera sentinelle tutti-`9` e valori > 50.000; `is_graduatoria`
  marca le graduatorie scolastiche; `is_likely_update` marca gli aggiornamenti
  di procedura (regex ampia, tradeoff dichiarato nel clean).
- I mart escludono `is_graduatoria` e `is_likely_update` dai conteggi.

## Campi catturati e limiti dell'API

- Dal 2026-12-22 il raw conserva `descrizione_completa` (testo completo),
  `link_reindirizzamento` e `tipi_procedure_gruppo`, oltre a `descrizione`
  (breve).
- `sedi` è una lista piatta di stringhe nell'API viva (regioni e province;
  es. `["Lombardia","Liguria","Milano","Genova"]`), senza comune né mapping
  univoco provincia→regione nelle righe multi-sede. `regione`/`provincia` in
  clean sono insiemi ordinati separati.
- **Nessun campo comune di sede**: il comune è l'ente datore (`ente`), es.
  `Comune di Vicenza`; non tutti i bandi sono di un Comune.
- `data_pubblicazione` = data di pubblicazione inPA (`dataPubblicazione`), usata
  come proxy dell'apertura candidature; l'API non espone un campo «apertura»
  separato. `data_scadenza` = scadenza delle domande.
- `allegatoMediaId` e campi interni null/vuoti non sono salvati nel clean.
- 5.123 righe del clean non hanno `sedi` (snapshot 2026-12-22); 1.545 righe
  hanno più regioni e 1.581 più province (multi-sede); 7.685 righe sono senza
  regione/provincia (5.123 senza sedi + `Nazionale`, dopo la normalizzazione).

## Pulizia clean (qualità fonte)

- stesse regole di `inpa-bandi-open`: alias regioni e provincia→regione,
  date 2000-2100, `num_posti > 0`, `salary_* > 0`, esclusione di soli
  titoli-placeholder brevi/marcatori espliciti (non la parola `test` in titoli
  lunghi),
  `is_likely_update` esteso a `convocazione`/`ammessi`/`prova finale`/
  `pubblicazione graduatoria`/`graduatoria finale`;
- il dataset tiene solo `status = 'CLOSED'` (l'API CLOSED può restituire
  occasionalmente righe cambiate a OPEN tra una pagina e l'altra);
- `Nazionale` non è regione/provincia (NULL).

## Mart

- `mart_trend_anno` — serie/KPI per anno di pubblicazione (esclude
  `is_graduatoria` e `is_likely_update`).
- `mart_ranking_ente` — nuovo, grano `[anno, ente]`: numero bandi validi,
  posti totali (somma non-null) e media posti; include i Comuni come ente
  datore. È il mart da usare per «quanti concorsi ha bandito il Comune X nel
  2026». `n_bandi` conta anche bandi senza `num_posti` (snapshot: 1.005 righe
  valide senza posti; `media_posti_per_bando` è sulla sola base non nulla).
  Attenzione: 23 bandi sopra 5.000 posti valgono 251.157 dei 670.661 posti
  validi (37,4%), quindi `posti_totali` è fortemente dominato da pochi bandi
  nazionali/scolastici; una parte di questi valori può includere albi/roster e
  non solo posti a concorso.
- `mart_ranking_regione` — nuovo, grano `[anno, regione]`; solo bandi con una
  singola regione (le righe multi-sede restano fuori). Copertura snapshot
  2026-12-22 sul perimetro valido: 67.386/75.239 bandi (89,6%) e
  213.752/670.661 posti (31,9%); restano fuori 6.943 righe con regione NULL e
  910 multi-regione (inclusi 13 bandi validi con tutte le 17 regioni, 15 nel
  clean, che pesano molto sui posti): il ranking non è rappresentativo
  dell’intero universo, soprattutto per posti.
- `mart_composizione_categoria` — nuovo, grano `[anno, categoria]` con
  `quota_pct` calcolata sui bandi validi dell'anno (somma ~100 per anno,
  arrotondamenti).
- Regole in `mart.validate.table_rules`; `notes.md` e test in
  `tests/test_mart_semantica.py`.

## Verifiche

- Run completo 2026-12-22 dopo i fix: raw 80.231 → clean **80.173 righe**
  (29 colonne, drop 0,07%), 4/4 mart validati, readiness `ready (8/8)`;
  7.738 enti.
- `status` = CLOSED su tutte le righe; 4.925 `is_likely_update`, 21
  `is_graduatoria`; 7.685 righe senza regione/provincia (di cui 5.123 senza
  `sedi`, il resto `Nazionale`); nessun `prov_no_reg`.
- Per anno (validi = esclusi `is_graduatoria`/`is_likely_update` e
  `data_pubblicazione` non NULL): 2023 12.271 bandi / 100.225 posti, 2024
  20.420 / 181.642, 2025 21.805 / 248.411, 2026 19.784 / 126.012.
  `data_pubblicazione` NULL 2 (refusi anno 0002/0202), `ente` NULL 8,
  `categoria` NULL 5; nessuna data >2100, nessun `num_posti`/salary non
  positivo, nessun titolo test.
- Fonte: restano righe con date scadenza lontane (2099) e qualche `data_scadenza`
  < `data_pubblicazione` nella fonte; il clean non le inventa, le tiene come
  arrivate (salvo anni fuori 2000-2100).
