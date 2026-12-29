"""Regole dashboard testabili senza Streamlit: stato effettivo e filtro scaduti."""

from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "dashboard"))

from logic import stato_effettivo  # noqa: E402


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


@pytest.mark.policy
def test_ricerca_dashboard_esclude_bandi_scaduti():
    src = (BASE / "dashboard" / "sources.py").read_text()
    assert "data_scadenza >= CURRENT_DATE" in src
