"""Regole dashboard testabili senza Streamlit: stato effettivo e filtro scaduti."""

from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "dashboard"))

from logic import finestra_scadenza, in_finestra, stato_effettivo  # noqa: E402


@pytest.mark.pure_unit
def test_open_futuro_resta_open():
    assert stato_effettivo("OPEN", date(2027, 1, 10), date(2026, 12, 29)) == "OPEN"


@pytest.mark.pure_unit
def test_open_scaduto_diventa_scaduto():
    assert stato_effettivo("OPEN", date(2026, 12, 20), date(2026, 12, 29)) == "SCADUTO"


@pytest.mark.pure_unit
def test_scadenza_range_e_datetime():
    assert stato_effettivo("OPEN", datetime(2026, 12, 30, 23, 59), date(2026, 12, 29)) == "OPEN"
    assert stato_effettivo("OPEN", "2026-12-20", date(2026, 12, 29)) == "SCADUTO"


@pytest.mark.pure_unit
def test_stati_non_open_e_valori_mancanti():
    assert stato_effettivo("CLOSED", date(2026, 12, 20), date(2026, 12, 29)) == "CLOSED"
    assert stato_effettivo(None, None, date(2026, 12, 29)) == "?"
    assert stato_effettivo("OPEN", None, date(2026, 12, 29)) == "OPEN"


@pytest.mark.pure_unit
def test_finestra_scadenza():
    lo, hi = finestra_scadenza(60, oggi=date(2027, 1, 2))
    assert (lo, hi) == (date(2027, 1, 2), date(2027, 3, 3))
    lo, hi = finestra_scadenza(7, oggi=date(2027, 1, 2))
    assert hi == date(2027, 1, 9)


@pytest.mark.regression
def test_in_finestra_esclude_scaduti_lontani_e_null():
    """Colonne `datetime64` vs `date`: il confronto deve girare in pandas.

    Regressione vista in AppTest: `Invalid comparison between
    dtype=datetime64[us] and date` faceva crashare la ricerca.
    """
    import pandas as pd

    mask = in_finestra(
        pd.Series([pd.Timestamp("2027-01-05"), pd.Timestamp("2026-12-01"),
                   pd.Timestamp("2027-06-01"), pd.NaT]),
        max_giorni=60,
        oggi=date(2027, 1, 2),
    )
    assert list(mask) == [True, False, False, False]


@pytest.mark.policy
def test_ricerca_dashboard_esclude_bandi_scaduti():
    """La ricerca non legge il clean e usa la finestra scadenza pura."""
    src = (BASE / "dashboard" / "sources.py").read_text()
    assert "in_finestra" in src
    assert "query_clean" not in src
    assert "CURRENT_DATE" not in src
    page = (BASE / "dashboard" / "pages" / "03_Cerca.py").read_text()
    assert "query_clean" not in page
    assert "clean_input" not in page
