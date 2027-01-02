"""Regole pure della dashboard (senza Streamlit), testabili offline."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pandas as pd


def finestra_scadenza(max_giorni: int, oggi: date | None = None) -> tuple[date, date]:
    """Finestra `[oggi, oggi + max_giorni]` per i bandi ancora aperti.

    La ricerca usava `data_scadenza >= CURRENT_DATE AND <= CURRENT_DATE +
    INTERVAL 'n days'` in SQL: con lo snapshot settimanale la finestra
    esclude gli scaduti e i troppo lontani. Ora è pura e testabile.
    """
    base = oggi or date.today()
    return base, base + timedelta(days=int(max_giorni))


def in_finestra(scadenze, max_giorni: int, oggi: date | None = None):
    """Mask booleano: scadenze dentro la finestra (None/NaT fuori).

    Confronta in `datetime64`: confrontare una colonna `datetime64[us]` con un
    `date` di Python solleva `InvalidComparison` in pandas.
    """
    lo, hi = finestra_scadenza(max_giorni, oggi)
    s = pd.to_datetime(scadenze)
    return (s >= pd.Timestamp(lo)) & (s <= pd.Timestamp(hi))


def stato_effettivo(status, data_scadenza, oggi: date | None = None) -> str:
    """Stato da mostrare: uno snapshot settimanale può avere OPEN già scaduti.

    Se la fonte marcava `OPEN` ma la data di scadenza è passata, il bando va
    mostrato come `SCADUTO` invece che aperto.
    """
    if not isinstance(status, str) or not status:
        return "?"
    if status != "OPEN":
        return status
    if data_scadenza is None or (isinstance(data_scadenza, float) and data_scadenza != data_scadenza):
        return "OPEN"
    try:
        if isinstance(data_scadenza, datetime):
            scadenza = data_scadenza.date()
        elif isinstance(data_scadenza, date):
            scadenza = data_scadenza
        else:
            scadenza = date.fromisoformat(str(data_scadenza)[:10])
    except (TypeError, ValueError):
        return "OPEN"
    return "SCADUTO" if scadenza < (oggi or date.today()) else "OPEN"
