"""Contratti e regressioni dei mart inPA su clean sintetico."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pytest
import yaml
from toolkit.clean.validate import validate_clean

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


@pytest.mark.regression
def test_mart_aperti_escludono_bandi_scaduti() -> None:
    """I mart dello snapshot open non devono contare bandi già scaduti.

    Con lo snapshot settimanale lo status OPEN della fonte può essere vecchio:
    il filtro data_scadenza >= CURRENT_DATE evita che finiscano nei conteggi.
    """
    scaduto = "DATE '2020-01-01'"
    futuro = "DATE '2099-01-01'"
    pub = "DATE '2026-01-01'"

    enti = run_mart(
        OPEN_SQL / "mart_enti.sql",
        columns=[
            "data_pubblicazione", "data_scadenza", "is_graduatoria",
            "is_likely_update", "status", "ente", "num_posti", "tipo_procedura",
        ],
        values=(
            f"({pub},{futuro},FALSE,FALSE,'OPEN','Ente A',2,'ESAMI'),"
            f"({pub},{futuro},FALSE,FALSE,'OPEN','Ente A',3,'ESAMI'),"
            f"({pub},{futuro},FALSE,FALSE,'OPEN','Ente A',4,'ESAMI'),"
            f"({pub},{scaduto},FALSE,FALSE,'OPEN','Ente A',10,'ESAMI'),"
            f"({pub},{scaduto},FALSE,FALSE,'OPEN','Ente B',10,'ESAMI'),"
            f"({pub},{scaduto},FALSE,FALSE,'OPEN','Ente B',10,'ESAMI'),"
            f"({pub},{scaduto},FALSE,FALSE,'OPEN','Ente B',10,'ESAMI')"
        ),
    )
    assert [(r["ente"], r["totale_bandi"], r["totale_posti"]) for r in enti] == [
        ("Ente A", 3, 9)
    ]

    geo = run_mart(
        OPEN_SQL / "mart_geografia_bandi.sql",
        columns=[
            "data_scadenza", "status", "is_graduatoria", "is_likely_update",
            "regione", "num_posti", "ente",
        ],
        values=(
            f"({futuro},'OPEN',FALSE,FALSE,'Lombardia',2,'Ente A'),"
            f"({futuro},'OPEN',FALSE,FALSE,'Lombardia',3,'Ente B'),"
            f"({scaduto},'OPEN',FALSE,FALSE,'Lombardia',9,'Ente C'),"
            f"({scaduto},'OPEN',FALSE,FALSE,'Lazio',9,'Ente D')"
        ),
    )
    assert [(r["regione"], r["n_bandi"], r["posti_totali"]) for r in geo] == [
        ("Lombardia", 2, 5)
    ]

    profili = run_mart(
        OPEN_SQL / "mart_profili_ricercati.sql",
        columns=[
            "data_scadenza", "status", "is_graduatoria", "is_likely_update",
            "figura_ricercata", "num_posti", "ente",
        ],
        values=(
            f"({futuro},'OPEN',FALSE,FALSE,'Istruttore amministrativo',2,'Ente A'),"
            f"({scaduto},'OPEN',FALSE,FALSE,'Istruttore amministrativo',9,'Ente B')"
        ),
    )
    assert [(r["profilo"], r["n_bandi"], r["posti_totali"]) for r in profili] == [
        ("Istruttore Amministrativo", 1, 2)
    ]

    procedure = run_mart(
        OPEN_SQL / "mart_tipo_procedura.sql",
        columns=[
            "data_scadenza", "status", "is_graduatoria", "is_likely_update",
            "tipo_procedura", "num_posti", "ente",
        ],
        values=(
            f"({futuro},'OPEN',FALSE,FALSE,'ESAMI',2,'Ente A'),"
            f"({scaduto},'OPEN',FALSE,FALSE,'ESAMI',9,'Ente B'),"
            f"({scaduto},'OPEN',FALSE,FALSE,'TITOLI',9,'Ente C')"
        ),
    )
    assert [(r["tipo_procedura"], r["n_bandi"], r["posti_totali"]) for r in procedure] == [
        ("ESAMI", 1, 2)
    ]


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


@pytest.mark.contract
def test_compose_clean_senza_comunicazioni_non_allarga_il_perimetro(tmp_path: Path) -> None:
    """Senza comunicazioni prima_comunicazione_fonte è NULL: il clean must fail."""
    con = duckdb.connect()
    try:
        bandi = tmp_path / "bandi.parquet"
        com = tmp_path / "com.parquet"
        con.execute(
            f"""
            COPY (
                SELECT 'b1' AS id, 'C1' AS codice, 'Concorso' AS titolo,
                       'fig' AS figura_ricercata, 'desc' AS descrizione,
                       DATE '2026-01-01' AS data_pubblicazione,
                       DATE '2026-02-01' AS data_scadenza,
                       DATE '2026-01-01' AS data_visibilita,
                       'ESAMI' AS tipo_procedura, 1 AS num_posti,
                       FALSE AS is_graduatoria, FALSE AS is_likely_update,
                       'CLOSED' AS status, 'Chiuso' AS status_label,
                       'Concorso' AS categoria, NULL AS settore,
                       'Lombardia' AS regione, 'Milano' AS provincia,
                       'Ente A' AS ente, 'Ente A' AS enti_riferimento,
                       'Concorso' AS categorie, NULL AS settori, 'Lombardia' AS sedi,
                       1000.0 AS salary_min, 2000.0 AS salary_max,
                       'https://example.test' AS link_inpa
            ) TO '{bandi}' (FORMAT PARQUET)
            """
        )
        con.execute(
            f"""
            COPY (
                SELECT NULL::VARCHAR AS concorso_id, NULL::DATE AS data_pubblicazione,
                       NULL::VARCHAR AS categoria WHERE FALSE
            ) TO '{com}' (FORMAT PARQUET)
            """
        )
        sql = (INSIGHT_SQL / "clean.sql").read_text()
        sql = sql.replace("{support.bandi.clean}", str(bandi)).replace(
            "{support.com.clean}", str(com)
        )
        con.execute(f"CREATE TABLE clean_input AS {sql}")
        row = con.execute(
            "SELECT prima_comunicazione_fonte, ha_comunicazioni FROM clean_input"
        ).fetchone()
        assert row == (None, False)
        clean_parquet = tmp_path / "clean.parquet"
        con.execute(f"COPY clean_input TO '{clean_parquet}' (FORMAT PARQUET)")
    finally:
        con.close()

    cfg = yaml.safe_load(
        (REPO_ROOT / "compose" / "inpa-insight" / "dataset.yml").read_text()
    )
    not_null = cfg["clean"]["validate"]["not_null"]
    assert "prima_comunicazione_fonte" in not_null
    result = validate_clean(
        clean_parquet,
        required=cfg["clean"]["required_columns"],
        primary_key=cfg["clean"]["validate"]["primary_key"],
        not_null=not_null,
    )
    assert result.ok is False
    assert any("prima_comunicazione_fonte" in err for err in result.errors)


@pytest.mark.contract
def test_inpa_insight_tempi_escludono_giorni_non_positivi() -> None:
    """Mediane/medie ignorano giorni <=0, i conteggi restano su tutte le righe."""
    base_cols = [
        "data_pubblicazione",
        "prima_comunicazione_fonte",
        "is_graduatoria",
        "is_likely_update",
        "ha_comunicazioni",
        "giorni_prima_comunicazione",
    ]
    base_vals = [
        "(DATE '2026-01-01',DATE '2025-10-30',FALSE,FALSE,TRUE,20)",
        "(DATE '2026-01-02',DATE '2025-10-30',FALSE,FALSE,TRUE,-10)",
        "(DATE '2026-01-03',DATE '2025-10-30',FALSE,FALSE,TRUE,0)",
        "(DATE '2026-01-04',DATE '2025-10-30',FALSE,FALSE,FALSE,NULL)",
    ]
    serie = run_mart(INSIGHT_SQL / "mart_serie_anno.sql", base_cols, ",".join(base_vals))[0]
    assert serie["n_bandi"] == 4
    assert serie["n_con_comunicazioni"] == 3
    assert serie["pct_con_comunicazioni"] == pytest.approx(75.0)
    assert serie["mediana_giorni"] == pytest.approx(20.0)

    proc_cols = ["tipo_procedura", "id", *base_cols]
    proc_vals = [
        "('ESAMI','a',DATE '2026-01-01',DATE '2025-10-30',FALSE,FALSE,TRUE,20)",
        "('ESAMI','b',DATE '2026-01-02',DATE '2025-10-30',FALSE,FALSE,TRUE,-10)",
        "('ESAMI','c',DATE '2026-01-03',DATE '2025-10-30',FALSE,FALSE,TRUE,0)",
        "('ESAMI','d',DATE '2026-01-04',DATE '2025-10-30',FALSE,FALSE,FALSE,NULL)",
    ]
    proc = run_mart(
        INSIGHT_SQL / "mart_tempi_per_procedura.sql", proc_cols, ",".join(proc_vals)
    )[0]
    assert proc["n_bandi_totali"] == 4
    assert proc["n_con_comunicazioni"] == 3
    assert proc["pct_con_comunicazioni"] == pytest.approx(75.0)
    assert proc["media_gg"] == 20
    assert proc["mediana_gg"] == 20


@pytest.mark.contract
def test_mart_tempi_per_ente_filtra_giorni_non_positivi() -> None:
    """Senza il filtro > 0 il conteggio includerebbe i giorni negativi/zero."""
    rows = run_mart(
        INSIGHT_SQL / "mart_tempi_per_ente.sql",
        columns=[
            "ente",
            "data_pubblicazione",
            "prima_comunicazione_fonte",
            "is_graduatoria",
            "is_likely_update",
            "giorni_prima_comunicazione",
        ],
        values=(
            "('Ente A',DATE '2026-01-01',DATE '2025-10-30',FALSE,FALSE,10),"
            "('Ente A',DATE '2026-01-02',DATE '2025-10-30',FALSE,FALSE,20),"
            "('Ente A',DATE '2026-01-03',DATE '2025-10-30',FALSE,FALSE,30),"
            "('Ente A',DATE '2026-01-04',DATE '2025-10-30',FALSE,FALSE,-100),"
            "('Ente A',DATE '2026-01-05',DATE '2025-10-30',FALSE,FALSE,0)"
        ),
    )
    assert len(rows) == 1
    assert rows[0]["n_bandi_con_comunicazioni"] == 3
    assert rows[0]["mediana_giorni"] == 20
    assert rows[0]["min_giorni"] == 10
    assert rows[0]["max_giorni"] == 30


@pytest.mark.contract
def test_mart_ultimo_aggiornamento_data_pubblicazione_massima() -> None:
    rows = run_mart(
        OPEN_SQL / "mart_ultimo_aggiornamento.sql",
        columns=["data_pubblicazione"],
        values=(
            "(DATE '2026-01-01'),"
            "(DATE '2026-03-15'),"
            "(DATE '2026-02-20'),"
            "(NULL)"
        ),
    )
    assert len(rows) == 1
    assert str(rows[0]["data_pubblicazione"]) == "2026-03-15"


@pytest.mark.contract
def test_mart_posti_totali_puo_essere_null_con_gruppo_senza_posti() -> None:
    cases = [
        (
            OPEN_SQL / "mart_geografia_bandi.sql",
            [
                "status", "data_scadenza", "regione", "num_posti", "ente",
                "is_graduatoria", "is_likely_update",
            ],
            "('OPEN',DATE '2099-01-01','Lombardia',NULL,'Ente A',FALSE,FALSE)",
        ),
        (
            OPEN_SQL / "mart_profili_ricercati.sql",
            [
                "figura_ricercata", "num_posti", "ente", "status",
                "data_scadenza", "is_graduatoria", "is_likely_update",
            ],
            "('Istruttore amministrativo',NULL,'Ente A','OPEN',DATE '2099-01-01',FALSE,FALSE)",
        ),
        (
            OPEN_SQL / "mart_tipo_procedura.sql",
            [
                "tipo_procedura", "num_posti", "ente", "status",
                "data_scadenza", "is_graduatoria", "is_likely_update",
            ],
            "('ESAMI',NULL,'Ente A','OPEN',DATE '2099-01-01',FALSE,FALSE)",
        ),
        (
            OPEN_SQL / "mart_trend_anno.sql",
            ["data_pubblicazione", "num_posti", "ente", "is_graduatoria", "is_likely_update"],
            "(DATE '2026-01-01',NULL,'Ente A',FALSE,FALSE)",
        ),
        (
            CLOSED_SQL / "mart_trend_anno.sql",
            ["data_pubblicazione", "num_posti", "ente", "is_graduatoria", "is_likely_update"],
            "(DATE '2026-01-01',NULL,'Ente A',FALSE,FALSE)",
        ),
    ]
    for sql_path, columns, values in cases:
        rows = run_mart(sql_path, columns, values)
        assert len(rows) == 1, sql_path
        assert rows[0]["posti_totali"] is None, sql_path


@pytest.mark.contract
def test_not_null_posti_totali_non_dichiarato_dove_null_e_legittimo() -> None:
    open_cfg = yaml.safe_load(
        (REPO_ROOT / "datasets" / "inpa-bandi-open" / "dataset.yml").read_text()
    )
    closed_cfg = yaml.safe_load(
        (REPO_ROOT / "datasets" / "inpa-bandi-closed" / "dataset.yml").read_text()
    )
    open_rules = open_cfg["mart"]["validate"]["table_rules"]
    closed_rules = closed_cfg["mart"]["validate"]["table_rules"]
    for rules, mart_names in (
        (
            open_rules,
            [
                "mart_trend_anno",
                "mart_profili_ricercati",
                "mart_geografia_bandi",
                "mart_tipo_procedura",
            ],
        ),
        (closed_rules, ["mart_trend_anno"]),
    ):
        for name in mart_names:
            assert "posti_totali" not in rules[name]["not_null"], name


BANDI_RICERCA_COLUMNS = [
    "id", "codice", "titolo", "figura_ricercata", "descrizione",
    "data_pubblicazione", "data_scadenza", "tipo_procedura", "num_posti",
    "is_graduatoria", "status", "categoria", "settore", "regione", "provincia",
    "ente", "enti_riferimento", "salary_min", "salary_max", "link_inpa",
]
COMUNICAZIONI_BANDO_COLUMNS = [
    "id", "concorso_id", "subject", "categoria", "data_pubblicazione", "body",
]


@pytest.mark.contract
def test_mart_bandi_ricerca_proiezione_slim() -> None:
    """20 colonne su 29: serve la ricerca, non duplica l'intero clean."""
    columns = BANDI_RICERCA_COLUMNS + ["descrizione_completa", "is_likely_update"]
    rows = run_mart(
        OPEN_SQL / "mart_bandi_ricerca.sql",
        columns=columns,
        values=(
            "('B1','COD1','Titolo aperto','FIG','descrizione',"
            "DATE '2026-12-01',DATE '2027-03-01','ESAMI',3,FALSE,'OPEN',"
            "'Concorsi','Settore','Lazio','Roma','Comune X','enti riferimento',"
            "1200,1800,'https://inpa/B1','completa',FALSE),"
            "('B2',NULL,'Titolo graduatoria','FIG2','desc2',"
            "DATE '2026-12-02',DATE '2027-06-01','TITOLI_ESAMI',1,TRUE,'OPEN',"
            "'Categorie','Settori','Lombardia','Milano','Ente Y',NULL,"
            "NULL,NULL,'https://inpa/B2',NULL,TRUE)"
        ),
    )
    assert len(rows) == 2
    assert {r["id"] for r in rows} == {"B1", "B2"}
    # proiezione: le colonne fuori dal contratto non passano
    assert set(rows[0]) == set(BANDI_RICERCA_COLUMNS)
    # is_graduatoria deve arrivare intatto: la ricerca filtra su quello
    by_id = {r["id"]: r for r in rows}
    assert by_id["B1"]["is_graduatoria"] is False
    assert by_id["B2"]["is_graduatoria"] is True


@pytest.mark.contract
def test_mart_comunicazioni_bando_proiezione_e_ordine() -> None:
    """6 colonne su 8; ordine per bando e data decrescente (dettaglio)."""
    columns = COMUNICAZIONI_BANDO_COLUMNS + ["concorso_title", "ente"]
    rows = run_mart(
        COM_SQL / "mart_comunicazioni_bando.sql",
        columns=columns,
        values=(
            "('X1','C1','Prima comunicazione','Esiti',DATE '2026-12-01','corpo 1',"
            "'Titolo bando','Ente'),"
            "('X2','C1','Seconda comunicazione','Graduatorie',DATE '2026-12-05','corpo 2',"
            "'Titolo bando','Ente'),"
            "('X3','C2','Altra','Calendari',DATE '2026-11-30','corpo 3',"
            "'Altro bando','Ente 2')"
        ),
    )
    assert len(rows) == 3
    assert set(rows[0]) == set(COMUNICAZIONI_BANDO_COLUMNS)
    assert [(r["concorso_id"], str(r["data_pubblicazione"])) for r in rows] == [
        ("C1", "2026-12-05"), ("C1", "2026-12-01"), ("C2", "2026-11-30"),
    ]


OUT = REPO_ROOT / "out" / "data"


@pytest.mark.skipif(
    not (OUT / "clean").is_dir(),
    reason="out/data assente: parità locale da verificare dopo un run",
)
def test_mart_ricerca_parity_locale_con_clean() -> None:
    """Parità essenziale: le proiezioni coincidono con i clean locali."""
    con = duckdb.connect(":memory:")
    try:
        cases = [
            (
                next((OUT / "clean" / "inpa_bandi_open" / "2026").glob("*_clean.parquet")),
                OUT / "mart" / "inpa_bandi_open" / "2026" / "mart_bandi_ricerca.parquet",
                BANDI_RICERCA_COLUMNS,
            ),
            (
                next((OUT / "clean" / "inpa_comunicazioni" / "2026").glob("*_clean.parquet")),
                OUT / "mart" / "inpa_comunicazioni" / "2026" / "mart_comunicazioni_bando.parquet",
                COMUNICAZIONI_BANDO_COLUMNS,
            ),
        ]
        for clean, mart, cols in cases:
            assert mart.is_file(), f"mart mancante: {mart}"
            sel = ", ".join(cols)
            diff = con.execute(
                f"SELECT (SELECT count(*) FROM ("
                f"  SELECT {sel} FROM read_parquet('{clean}')"
                f"  EXCEPT SELECT {sel} FROM read_parquet('{mart}')"
                f")) + (SELECT count(*) FROM ("
                f"  SELECT {sel} FROM read_parquet('{mart}')"
                f"  EXCEPT SELECT {sel} FROM read_parquet('{clean}')"
                f")) AS diff"
            ).fetchone()[0]
            assert diff == 0, f"{mart.name}: {diff} righe diverse dal clean"
    finally:
        con.close()
