"""Namen der Regionen — Bundesländer und Länder (Vorhaben «Monatstext und Monatskarte», Entscheid M8, 6.12.2026).

Reine Daten, keine Importe aus dem Paket. Das Kürzel einer Anlage liefert ``services/community_service.get_region_from_plz``
(PLZ → Bundesland über ``services/plz_to_state.PLZ_TO_STATE``; AT/CH/IT direkt); hier steht nur, wie es heißt.

Spiegel im Client: ``frontend/src/lib/constants.ts::REGION_NAMEN`` (16 Bundesländer, AT, CH) — geprüft von
``frontend/scripts/check-spiegel-backend.mjs`` (Spiegel 4). Italien fehlt im Client (nur Community-Sichten, nicht
Teil dieses Vorhabens).
"""

from typing import Optional

#: Die 16 Kürzel wie in ``PLZ_TO_STATE`` → Name wie ``REGION_NAMEN`` im Client.
BUNDESLAND_NAMEN: dict[str, str] = {
    "BW": "Baden-Württemberg",
    "BY": "Bayern",
    "BE": "Berlin",
    "BB": "Brandenburg",
    "HB": "Bremen",
    "HH": "Hamburg",
    "HE": "Hessen",
    "MV": "Mecklenburg-Vorpommern",
    "NI": "Niedersachsen",
    "NW": "Nordrhein-Westfalen",
    "RP": "Rheinland-Pfalz",
    "SL": "Saarland",
    "SN": "Sachsen",
    "ST": "Sachsen-Anhalt",
    "SH": "Schleswig-Holstein",
    "TH": "Thüringen",
}

#: Anzeigename je Länderkennung — Spiegel von `LAND_OPTIONEN`
#: (`frontend/src/components/forms/AnlageForm.tsx`). Bis 6.12.2026 in `api/routes/wetter.py`.
LAND_NAMEN = {
    "DE": "Deutschland",
    "AT": "Österreich",
    "CH": "Schweiz",
    "IT": "Italien",
}


def region_name(kuerzel: Optional[str]) -> Optional[str]:
    """Name eines Bundeslands oder (AT/CH/IT) eines Landes; ``None`` für DE, ein unbekanntes Kürzel und ``None``.

    «Deutschland» ist kein Regionsname: eine deutsche Anlage ohne auflösbare PLZ nennt keine Region.
    """
    if not kuerzel:
        return None
    if kuerzel in BUNDESLAND_NAMEN:
        return BUNDESLAND_NAMEN[kuerzel]
    if kuerzel == "DE":
        return None
    return LAND_NAMEN.get(kuerzel)
