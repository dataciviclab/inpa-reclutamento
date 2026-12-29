"""Regole pure della dashboard (senza Streamlit), testabili offline."""

from __future__ import annotations

from datetime import date, datetime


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
