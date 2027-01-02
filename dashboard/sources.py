"""Data access layer — delega a lab-connectors.

MART-first: ricerca e dettaglio dei bandi (`mart_bandi_ricerca`) e
comunicazioni (`mart_comunicazioni_bando`) leggono i mart record-level;
nessuna query sul clean. Solo la pagina SQL usa il clean per design.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st
from lab_connectors.duckdb.queries import load_mart_table
from lab_connectors.formatters import fmt_num, fmt_pct  # noqa: F401 — re-export for pages
from lab_connectors.registry import load_registry
from logic import in_finestra

_REPO = Path(__file__).parent.parent
PREFIX = "inpa-reclutamento/"
YEAR = 2026
SLUG_BANDI = "inpa_bandi_open"
SLUG_COMUNICAZIONI = "inpa_comunicazioni"
SLUG_INSIGHT = "inpa_insight"

_registry = load_registry(_REPO / "registry" / "registry.json")


def get_registry():
    return _registry


@st.cache_data(ttl=300, show_spinner=False)
def load_mart(table: str, slug: str = SLUG_BANDI):
    """Carica un mart; restituisce un DataFrame vuoto se l'artifact non esiste.

    Solo per la dashboard: se il compose non è runnato in locale, le pagine
    mostrano un messaggio invece di crashare. La pipeline toolkit non passa
    da qui — lì un artefatto mancante resta un errore (corretto).
    """
    try:
        return load_mart_table(slug, table, YEAR, prefix=PREFIX)
    except Exception:
        return pd.DataFrame()


# -- Ricerca bandi (mart_bandi_ricerca) ---------------------------------------


@st.cache_data(ttl=300, show_spinner=False)
def _bandi() -> pd.DataFrame:
    """Mart record-level dei bandi (una riga per bando)."""
    return load_mart("mart_bandi_ricerca", SLUG_BANDI)


def _bandi_attivi() -> pd.DataFrame:
    """Filtri di base della ricerca: OPEN e non graduatorie (come prima)."""
    df = _bandi()
    if df.empty:
        return df
    # NOT is_graduatoria: le righe con NULL escono anche in SQL (NOT NULL = NULL)
    return df[(df["status"] == "OPEN") & df["is_graduatoria"].eq(False)]


def _filtra_bandi(
    search: str = "", regione: str | None = None, tipo: str | None = None,
    max_giorni: int = 180,
) -> pd.DataFrame:
    """Stessa semantica della vecchia `_search_where` in SQL, in pandas.

    Vantaggi: niente interpolazione di stringhe (il testo di ricerca non può
    rompere la query) e la finestra scadenza è una funzione pura testabile.
    """
    df = _bandi_attivi()
    if df.empty:
        return df
    df = df[df["data_scadenza"].notna()]
    df = df[in_finestra(df["data_scadenza"], max_giorni)]
    if search:
        mask = (
            df["titolo"].str.contains(search, case=False, na=False, regex=False)
            | df["ente"].str.contains(search, case=False, na=False, regex=False)
            | df["figura_ricercata"].str.contains(search, case=False, na=False, regex=False)
        )
        df = df[mask]
    if regione and regione != "Tutte":
        df = df[df["regione"] == regione]
    if tipo and tipo != "Tutti":
        df = df[df["tipo_procedura"] == tipo]
    return df


@st.cache_data(ttl=300, show_spinner=False)
def load_regioni():
    df = _bandi_attivi()
    if df.empty:
        return []
    r = df["regione"]
    mask = r.notna() & ~r.str.contains("|", regex=False, na=False)
    return sorted(r[mask].dropna().unique().tolist())


@st.cache_data(ttl=300, show_spinner=False)
def search_bandi(search="", regione=None, tipo=None, max_giorni=180, limit=200):
    df = _filtra_bandi(search, regione, tipo, max_giorni).copy()
    if df.empty:
        return pd.DataFrame(
            columns=[
                "id", "titolo", "figura_ricercata", "ente", "regione",
                "data_scadenza", "posti", "tipo_procedura",
            ]
        )
    df["posti"] = pd.to_numeric(df["num_posti"], errors="coerce").astype("Int64")
    out = df[
        ["id", "titolo", "figura_ricercata", "ente", "regione",
         "data_scadenza", "posti", "tipo_procedura"]
    ]
    return (
        out.sort_values("data_scadenza", na_position="last")
        .head(int(limit))
        .reset_index(drop=True)
    )


@st.cache_data(ttl=300, show_spinner=False)
def count_bandi(search="", regione=None, tipo=None, max_giorni=180):
    """Totale reale dei risultati (indipendente dal LIMIT di pagina)."""
    return int(len(_filtra_bandi(search, regione, tipo, max_giorni)))


@st.cache_data(ttl=300, show_spinner=False)
def ultimo_aggiornamento() -> str | None:
    """Data di pubblicazione più recente nello snapshot dei bandi aperti."""
    df = load_mart("mart_ultimo_aggiornamento")
    if df.empty or "data_pubblicazione" not in df.columns:
        return None
    val = df["data_pubblicazione"].iloc[0]
    if val is None or val != val:
        return None
    try:
        return date.fromisoformat(str(val)[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return str(val)[:10]


# -- Dettaglio (mart record-level) --------------------------------------------


@st.cache_data(ttl=300, show_spinner=False)
def load_bando(bando_id: str) -> pd.DataFrame:
    df = _bandi()
    if df.empty:
        return df
    return df[df["id"] == bando_id].reset_index(drop=True)


@st.cache_data(ttl=300, show_spinner=False)
def load_comunicazioni_bando(bando_id: str) -> pd.DataFrame:
    df = load_mart("mart_comunicazioni_bando", SLUG_COMUNICAZIONI)
    if df.empty:
        return df
    out = df[df["concorso_id"] == bando_id].copy()
    return out.sort_values(
        "data_pubblicazione", ascending=False, na_position="last"
    ).reset_index(drop=True)
