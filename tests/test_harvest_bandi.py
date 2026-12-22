"""Contratto del harvest inPA: campi API che non vanno persi."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))

from harvest_bandi import _flatten  # noqa: E402
from schema_drift_check import SCHEMAS  # noqa: E402


@pytest.mark.contract
def test_flatten_conserva_descrizione_completa_link_e_gruppo() -> None:
    item = {
        "id": "abc",
        "titolo": "Concorso test",
        "descrizione": "<p>Testo <b>completo</b> del bando</p>",
        "descrizioneBreve": "<p>Testo breve</p>",
        "linkReindirizzamento": "https://example.test/bandi",
        "tipiProcedureGruppo": ["TITOLI_ESAMI", "ESAMI"],
        "sedi": ["Lombardia", "Liguria", "Milano", "Genova"],
        "entiRiferimento": ["Comune di Prova"],
        "dataPubblicazione": "2026-12-22T14:30:00Z",
        "dataScadenza": "2027-01-21T22:59:00Z",
        "calculatedStatus": "OPEN",
        "numPosti": 2,
    }

    row = _flatten(item)

    assert row["descrizione"] == "Testo breve"
    assert row["descrizione_completa"] == "Testo completo del bando"
    assert row["link_reindirizzamento"] == "https://example.test/bandi"
    assert row["tipi_procedure_gruppo"] == "TITOLI_ESAMI|ESAMI"
    assert row["regione"] == "Liguria|Lombardia"
    assert row["provincia"] == "Genova|Milano"
    assert row["sedi"] == "Lombardia|Liguria|Milano|Genova"


@pytest.mark.contract
def test_sedi_varianti_regione_provincia_senza_regione_e_nazionale() -> None:
    base = {"id": "abc", "titolo": "t"}

    friuli = _flatten({**base, "sedi": ["Friuli Venezia Giulia", "Udine"]})
    assert friuli["regione"] == "Friuli Venezia Giulia"
    assert friuli["provincia"] == "Udine"

    trentino = _flatten({**base, "sedi": ["Trentino-Alto Adige", "Trento"]})
    assert trentino["regione"] == "Trentino Alto Adige"
    assert trentino["provincia"] == "Trento"

    # inPA a volte restituisce solo la provincia: la regione si ricostruisce da lì
    solo_provincia = _flatten({**base, "sedi": ["Roma"]})
    assert solo_provincia["regione"] == "Lazio"
    assert solo_provincia["provincia"] == "Roma"

    nazionale = _flatten({**base, "sedi": ["Nazionale"]})
    assert nazionale["regione"] is None
    assert nazionale["provincia"] is None


@pytest.mark.contract
def test_schema_drift_copre_le_colonne_del_flatten() -> None:
    row = _flatten({"id": "abc", "titolo": "t"})
    schema = SCHEMAS["bandi"]
    known = schema["required"] | schema["optional"]
    assert set(row) <= known, f"campi harvest non dichiarati in schema_drift_check: {set(row) - known}"
    assert schema["required"] <= set(row), "colonne required assenti nel CSV prodotto da harvest"
