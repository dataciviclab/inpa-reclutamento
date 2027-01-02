"""Smoke della pagina 03_Cerca sui MART: ricerca e dettaglio.

Richiede l'out locale (i due mart costruiti da un run): senza out i test
saltano. `st.page_link` è patchato durante l'esecuzione perché AppTest su
singolo file non ha il contesto multipage (`KeyError url_pathname`):
limitazione dell'ambiente di test, non della pagina.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

DASHBOARD = Path(__file__).resolve().parent.parent
REPO = DASHBOARD.parent
OUT = REPO / "out" / "data"
PAGINA = DASHBOARD / "pages" / "03_Cerca.py"

MART_BANDI = OUT / "mart" / "inpa_bandi_open" / "2026" / "mart_bandi_ricerca.parquet"
MART_COMUNICAZIONI = (
    OUT / "mart" / "inpa_comunicazioni" / "2026" / "mart_comunicazioni_bando.parquet"
)

pytestmark = pytest.mark.smoke

HAS_OUT = MART_BANDI.is_file() and MART_COMUNICAZIONI.is_file()


def _run(at: AppTest) -> AppTest:
    orig = st.page_link
    st.page_link = lambda *_a, **_k: None
    try:
        at.run()
    finally:
        st.page_link = orig
    return at


def _bando_con_comunicazioni() -> str:
    con = duckdb.connect()
    try:
        row = con.execute(
            "SELECT b.id FROM read_parquet(?) b "
            "JOIN (SELECT DISTINCT concorso_id FROM read_parquet(?)) x "
            "ON x.concorso_id = b.id LIMIT 1",
            [str(MART_BANDI), str(MART_COMUNICAZIONI)],
        ).fetchone()
    finally:
        con.close()
    assert row, "nessun bando open con comunicazioni nel mart locale"
    return str(row[0])


@pytest.mark.skipif(not HAS_OUT, reason="out/data assente: eseguire la pipeline")
def test_ricerca_default_e_testo() -> None:
    at = _run(AppTest.from_file(str(PAGINA), default_timeout=120))
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.metric and at.metric[0].label == "Risultati"

    at.text_input[0].set_value("infermiere")
    at = _run(at)
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.metric[0].value != "0", "la ricerca per testo non trova nulla"


@pytest.mark.skipif(not HAS_OUT, reason="out/data assente: eseguire la pipeline")
def test_dettaglio_bando_con_comunicazioni() -> None:
    at = AppTest.from_file(str(PAGINA), default_timeout=120)
    at.query_params["id"] = _bando_con_comunicazioni()
    at = _run(at)
    assert not at.exception, [str(e.value) for e in at.exception]
    subheaders = [str(s.value) for s in at.subheader]
    assert any("Descrizione" in s for s in subheaders), subheaders
    assert any("Comunicazioni" in s for s in subheaders), subheaders
    labels = {m.label for m in at.metric}
    assert {"Posti", "Scadenza", "Tipo", "Categoria"} <= labels, labels
