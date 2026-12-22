"""Contratti di qualità del CLEAN inPA: date, posti, salary, test e stato."""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pytest
import toolkit

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))

from harvest_bandi import _flatten  # noqa: E402

MACROS = Path(toolkit.__file__).resolve().parent / "sql" / "macros.sql"


def _base_row(**overrides: object) -> dict[str, object]:
    row = _flatten(
        {
            "id": "x",
            "titolo": "t",
            "dataPubblicazione": "2026-01-01T00:00:00Z",
            "dataScadenza": "2027-01-01T00:00:00Z",
            "calculatedStatus": "OPEN",
            "numPosti": 2,
            "salaryMin": 1000,
            "salaryMax": 2000,
        }
    )
    row.update(overrides)
    return row


def _run_clean(config_dir: str, rows: list[dict[str, object]]) -> list[dict[str, object]]:
    con = duckdb.connect()
    try:
        con.execute(MACROS.read_text())
        columns = list(rows[0].keys())
        con.execute(
            "CREATE TABLE raw_input (" + ", ".join(f'"{c}" VARCHAR' for c in columns) + ")"
        )
        placeholders = ",".join("?" for _ in columns)
        for row in rows:
            con.execute(
                f"INSERT INTO raw_input VALUES ({placeholders})",
                [row.get(c) for c in columns],
            )
        rel = con.execute((BASE / "datasets" / config_dir / "sql" / "clean.sql").read_text())
        names = [desc[0] for desc in rel.description]
        return [dict(zip(names, vals, strict=True)) for vals in rel.fetchall()]
    finally:
        con.close()


@pytest.mark.policy
@pytest.mark.parametrize(
    ("config_dir", "status"),
    [("inpa-bandi-open", "OPEN"), ("inpa-bandi-closed", "CLOSED")],
)
def test_clean_filtra_test_date_sentinel_salary_e_stato(
    config_dir: str, status: str
) -> None:
    rows = [
        _base_row(
            id="valido",
            titolo="Concorso valido",
            status=status,
            data_scadenza="2926-11-27T22:59:00Z",
            num_posti="5",
            salary_min="1500",
            salary_max="2500",
        ),
        _base_row(id="test", titolo="Test da eliminare", status=status),
        _base_row(id="test-brevissimo", titolo="Bando di test", status=status),
        _base_row(
            id="keep-crash-test",
            titolo="Avviso di selezione pubblica per 1 Crash test engineer",
            status=status,
        ),
        _base_row(
            id="keep-terralba",
            titolo="CONCORSO PUBBLICO, CON TEST AMMISSIONE E PROVA PRATICA",
            status=status,
        ),
        _base_row(
            id="update",
            titolo="Convocazione prova orale",
            status=status,
            data_scadenza="5000-02-01T00:00:00Z",
            num_posti="-5",
            salary_min="0",
            salary_max="-1",
        ),
        _base_row(
            id="altro-stato",
            titolo="Concorso chiuso",
            status="CLOSED" if status == "OPEN" else "OPEN",
        ),
    ]
    out = {row["id"]: row for row in _run_clean(config_dir, rows)}

    assert set(out) == {"valido", "keep-crash-test", "keep-terralba", "update"}
    assert out["keep-crash-test"]["is_likely_update"] is False
    assert out["keep-terralba"]["is_likely_update"] is False
    assert out["valido"]["data_scadenza"] is None
    assert out["valido"]["num_posti"] == 5
    assert out["valido"]["salary_min"] == 1500
    assert out["valido"]["salary_max"] == 2500
    assert out["valido"]["is_likely_update"] is False
    assert out["update"]["is_likely_update"] is True
    assert out["update"]["data_scadenza"] is None
    assert out["update"]["num_posti"] is None
    assert out["update"]["salary_min"] is None
    assert out["update"]["salary_max"] is None


@pytest.mark.policy
def test_clean_procedural_updates_senza_falsi_positivi_su_interpello() -> None:
    """`risultati.*prova` non deve attraversare un interpello con 'risultati idonei ... prova'."""
    rows = [
        _base_row(
            id="interpello",
            titolo=(
                "INTERPELLO PER LA COPERTURA DI N. 1 POSTO RIVOLTO AI CANDIDATI "
                "RISULTATI IDONEI NELL'ELENCO APPROVATO DALL'UNIONE, CON PROVA ORALE"
            ),
            status="CLOSED",
        ),
        _base_row(
            id="risultati-prova",
            titolo="USR Abruzzo - Concorso docenti - Risultati prova orale",
            status="CLOSED",
        ),
        _base_row(
            id="graduatorie-classe",
            titolo="Graduatorie A018 - DDG 2939/2025",
            status="CLOSED",
        ),
        _base_row(
            id="integrazione-graduatorie",
            titolo="AVVISO INTEGRAZIONE GRADUATORIE DI MERITO CON ELENCHI IDONEI",
            status="CLOSED",
        ),
        _base_row(
            id="consultazione-esiti",
            titolo="USR Toscana - CONSULTAZIONE ESITI PROVA ORALE",
            status="CLOSED",
        ),
    ]
    out = {row["id"]: row for row in _run_clean("inpa-bandi-closed", rows)}

    assert out["interpello"]["is_likely_update"] is False
    assert out["risultati-prova"]["is_likely_update"] is True
    assert out["graduatorie-classe"]["is_likely_update"] is True
    assert out["integrazione-graduatorie"]["is_likely_update"] is True
    assert out["consultazione-esiti"]["is_likely_update"] is True
