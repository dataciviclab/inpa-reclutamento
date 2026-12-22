"""Contratti e regressioni dei mart inPA su clean sintetico."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
OPEN_SQL = REPO_ROOT / "datasets" / "inpa-bandi-open" / "sql"
CLOSED_SQL = REPO_ROOT / "datasets" / "inpa-bandi-closed" / "sql"
COM_SQL = REPO_ROOT / "datasets" / "inpa-comunicazioni" / "sql"
INSIGHT_SQL = REPO_ROOT / "compose" / "inpa-insight" / "sql"


def run_mart(sql_path: Path, columns: list[str], values: str) -> list[dict[str, Any]]:
    con = duckdb.connect()
    try:
        con.execute(
            f"CREATE TABLE clean_input AS SELECT * FROM (VALUES {values}) "
            f"AS t({', '.join(columns)})"
        )
        rel = con.execute(sql_path.read_text())
        names = [desc[0] for desc in rel.description]
        return [dict(zip(names, row, strict=True)) for row in rel.fetchall()]
    finally:
        con.close()


@pytest.mark.contract
def test_mart_ranking_ente_closed_per_anno_ed_esclusioni() -> None:
    rows = run_mart(
        CLOSED_SQL / "mart_ranking_ente.sql",
        columns=["data_pubblicazione", "ente", "num_posti", "is_graduatoria", "is_likely_update"],
        values=(
            "(DATE '2026-01-10','Comune di A',2,FALSE,FALSE),"
            "(DATE '2026-02-10','Comune di A',NULL,FALSE,FALSE),"
            "(DATE '2026-03-10','Comune di A',5,FALSE,TRUE),"
            "(DATE '2026-04-10','Comune di A',3,TRUE,FALSE),"
            "(DATE '2025-05-10','Comune di A',4,FALSE,FALSE),"
            "(DATE '2026-06-10','Ente B',7,FALSE,FALSE)"
        ),
    )
    by_key = {(r["anno"], r["ente"]): r for r in rows}
    assert set(by_key) == {(2025, "Comune di A"), (2026, "Comune di A"), (2026, "Ente B")}
    assert by_key[(2026, "Comune di A")]["n_bandi"] == 2
    assert by_key[(2026, "Comune di A")]["posti_totali"] == 2
    assert by_key[(2026, "Ente B")]["n_bandi"] == 1


@pytest.mark.contract
def test_mart_ranking_regione_esclude_multisede() -> None:
    rows = run_mart(
        CLOSED_SQL / "mart_ranking_regione.sql",
        columns=["data_pubblicazione", "regione", "ente", "num_posti", "is_graduatoria", "is_likely_update"],
        values=(
            "(DATE '2026-01-01','Lombardia','Ente A',5,FALSE,FALSE),"
            "(DATE '2026-02-01','Lombardia','Ente B',3,FALSE,FALSE),"
            "(DATE '2026-03-01','Lombardia|Liguria','Ente C',9,FALSE,FALSE),"
            "(DATE '2026-04-01','Lombardia','Ente D',1,FALSE,TRUE)"
        ),
    )
    assert len(rows) == 1
    row = rows[0]
    assert row["regione"] == "Lombardia"
    assert row["n_bandi"] == 2
    assert row["posti_totali"] == 8
    assert row["enti_diversi"] == 2


@pytest.mark.contract
def test_mart_composizione_categoria_quote_per_anno() -> None:
    rows = run_mart(
        CLOSED_SQL / "mart_composizione_categoria.sql",
        columns=["data_pubblicazione", "categoria", "num_posti", "is_graduatoria", "is_likely_update"],
        values=(
            "(DATE '2026-01-01','Concorso',5,FALSE,FALSE),"
            "(DATE '2026-02-01','Concorso',3,FALSE,FALSE),"
            "(DATE '2026-03-01','Mobilità',2,FALSE,FALSE),"
            "(DATE '2025-01-01','Concorso',1,FALSE,FALSE)"
        ),
    )
    by_key = {(r["anno"], r["categoria"]): r for r in rows}
    assert by_key[(2026, "Concorso")]["n_bandi"] == 2
    assert by_key[(2026, "Concorso")]["quota_pct"] == pytest.approx(66.7)
    assert by_key[(2026, "Mobilità")]["quota_pct"] == pytest.approx(33.3)
    assert by_key[(2025, "Concorso")]["quota_pct"] == pytest.approx(100.0)


@pytest.mark.contract
def test_mart_trend_esclude_graduatorie() -> None:
    for sql_path in (
        OPEN_SQL / "mart_trend_anno.sql",
        CLOSED_SQL / "mart_trend_anno.sql",
    ):
        rows = run_mart(
            sql_path,
            columns=["data_pubblicazione", "num_posti", "ente", "is_graduatoria", "is_likely_update"],
            values=(
                "(DATE '2026-01-01',2,'Ente A',FALSE,FALSE),"
                "(DATE '2026-02-01',3,'Ente A',TRUE,FALSE),"
                "(DATE '2026-03-01',4,'Ente A',FALSE,TRUE)"
            ),
        )
        assert len(rows) == 1, sql_path
        assert rows[0]["anno"] == 2026
        assert rows[0]["num_bandi"] == 1
        assert rows[0]["posti_totali"] == 2


@pytest.mark.contract
def test_mart_comunicazioni_sintesi_e_serie() -> None:
    columns = ["data_pubblicazione", "concorso_id", "ente", "categoria"]
    values = (
        "(DATE '2025-12-01','b1','Ente A','Calendario'),"
        "(DATE '2026-01-01','b1','Ente A','Graduatoria'),"
        "(DATE '2026-02-01','b2','Ente B','Graduatoria'),"
        "(DATE '2026-02-02',NULL,'Ente B','Altro')"
    )
    sintesi = run_mart(COM_SQL / "mart_sintesi.sql", columns, values)[0]
    assert sintesi["n_comunicazioni"] == 4
    assert sintesi["n_concorsi"] == 2
    assert sintesi["enti_distinti"] == 2
    assert sintesi["categorie_distinte"] == 3

    serie = run_mart(COM_SQL / "mart_serie_anno.sql", columns, values)
    by_year = {r["anno"]: r for r in serie}
    assert by_year[2025]["n_comunicazioni"] == 1
    assert by_year[2026]["n_comunicazioni"] == 3
    assert by_year[2026]["n_concorsi"] == 2


@pytest.mark.contract
def test_inpa_insight_serie_e_trasparenza() -> None:
    columns = [
        "data_pubblicazione",
        "prima_comunicazione_fonte",
        "is_graduatoria",
        "is_likely_update",
        "ha_comunicazioni",
        "giorni_prima_comunicazione",
        "ente",
    ]
    values = (
        # fuori dal periodo coperto dalle comunicazioni: va escluso
        "(DATE '2024-01-01',DATE '2025-10-30',FALSE,FALSE,TRUE,5,'Ente A'),"
        "(DATE '2026-01-01',DATE '2025-10-30',FALSE,FALSE,TRUE,5,'Ente A'),"
        "(DATE '2026-02-01',DATE '2025-10-30',FALSE,FALSE,TRUE,15,'Ente B'),"
        "(DATE '2026-03-01',DATE '2025-10-30',FALSE,FALSE,FALSE,NULL,'Ente A'),"
        "(DATE '2026-04-01',DATE '2025-10-30',FALSE,TRUE,FALSE,NULL,'Ente A'),"
        "(DATE '2026-05-01',DATE '2025-10-30',TRUE,FALSE,TRUE,1,'Ente A')"
    )
    serie = run_mart(INSIGHT_SQL / "mart_serie_anno.sql", columns, values)
    assert len(serie) == 1
    assert serie[0]["anno"] == 2026
    assert serie[0]["n_bandi"] == 3
    assert serie[0]["n_con_comunicazioni"] == 2
    assert serie[0]["pct_con_comunicazioni"] == pytest.approx(66.7)
    assert serie[0]["mediana_giorni"] == pytest.approx(10.0)

    sintesi = run_mart(INSIGHT_SQL / "mart_sintesi.sql", columns, values)[0]
    assert sintesi["n_bandi"] == 3
    assert sintesi["n_con_comunicazioni"] == 2
