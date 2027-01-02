# Note tecniche — inpa-comunicazioni

## Fonte

**Portale inPA** (MEF/DFP) — API pubblica non documentata:
`https://portale.inpa.gov.it/concorsi-smart/api/communication/user/public-area/search`.
Harvest settimanale con `scripts/harvest_comunicazioni.py` (script source,
`purpose: api_harvest`).

Le comunicazioni sono il ciclo di vita dei concorsi: calendari prove,
graduatorie, proroghe, commissioni; sono collegate al bando tramite
`concorso_id` (UUID del bando).

## Grano e chiave

- Una riga = una comunicazione di procedura; `id` è la chiave naturale,
  deduplicata in clean con `ROW_NUMBER` (tiene la data di pubblicazione più
  recente).
- `data_pubblicazione` è `dateFirstPublish` convertita in DATE; `body` è il testo
  HTML ripulito; `subject` e `concorso_title` restano testo sorgente.
- L'API restituisce anche `dateConfirmReceipt`, `mediaDTOList` e `private`: nel
  campione 2026-12-22 sono rispettivamente vuoti, vuoti e sempre `false`; non
  vengono catturati nel raw/clean.

## Mart

- `mart_sintesi` — nuova tabella a riga singola (nessuna PK naturale, deroga):
  numero comunicazioni, concorsi distinti, enti e categorie distinte, prima e
  ultima data.
- `mart_serie_anno` — nuovo, grano `[anno]`: comunicazioni, concorsi ed enti
  distinti per anno di pubblicazione.
- `mart_esiti_per_categoria`, `mart_esiti_per_ente` — ranking per categoria ed
  ente (comunicazioni complessive).
- Regole in `mart.validate.table_rules`; test in `tests/test_mart_semantica.py`.

## Verifiche

- Snapshot GCS del 2026-12-21: clean 8.176 righe, 1.456 enti, pubblicazioni
  2025-10-30 → 2026-12-22; API viva del 2026-12-22: 8.178 comunicazioni.
- I conteggi possono differire di poche unità per il décalage tra ultimo run e
  API viva e per la deduplica su `id`.

## Mart comunicazioni per bando (2027-01-02)

- Nuovo `mart_comunicazioni_bando` (proiezione per il dettaglio in 03_Cerca):
  **6 colonne su 8** (`id`, `concorso_id`, `subject`, `categoria`,
  `data_pubblicazione`, `body`), chiave `[id]`, ordinato per bando e data
  decrescente. Legge le comunicazioni di un bando senza query sul clean.
- Test: `tests/test_mart_semantica.py` (proiezione/ordine + parità EXCEPT con
  il clean locale).
