"""Die Ausgabe-Schlüssel der Tages-Sichten aus den Kanal-Δ eines Tags — ``kanal_werte_je_inv`` und
``detail_aus_kanaelen`` (aus ``kanal_stunden.py`` herausgezogen, Bauform RF-1, Etappe 1 «HA-Parität» Lauf 2).

Leser: ``kanal_stunden.tages_eingaenge`` (``tag-detail``, ``waerme-verlauf-stunden``, ``waerme-verteilung?sicht=tag``),
``kanal_stunden.wp_werte_der_kanal_tage`` (Wärme-Verlauf, N-757). ``kanal_stunden`` führt beide Namen weiter.

Schwesterdateien: ``services/energie_profil/kanal_stunden.py`` (Tages-Eingänge, Mischung), ``services/snapshot/aggregator.py``
(``get_tagesdetail_kwh``, ``TAGESDETAIL_AUSGABE``).
"""

from __future__ import annotations

import dataclasses
from datetime import date
from typing import Any, Mapping

from backend.core.tageswert_grund import GRUND_KEINE_ZAEHLERSTAENDE


def kanal_werte_je_inv(delta: Mapping[str, float], invs_by_id: Mapping[str, Any], datum: date, typen: frozenset[str],
                       wallbox_deckt: bool,
                       ) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, dict[str, float]]], set[str]]:
    """Die Ausgabe-Schlüssel der Gerätetypen ``typen`` je Gerät aus den Kanal-Δ ``delta`` — ``({out: {inv_id: kWh}},
    {out: {inv_id: {feld: kWh}}}, ohne_wert)``, dieselbe Auswahl wie ``get_tagesdetail_kwh`` (``TAGESDETAIL_AUSGABE``,
    ``geraetefeld_oder_innengeraete``, E-Auto mit Parent bzw. unter einer Wallbox mit Zähler fällt heraus). Die eine Stelle
    für ``detail_aus_kanaelen`` (Tages-Sichten) und ``wp_werte_der_kanal_tage`` (Wärme-Verlauf, N-757).

    ``ohne_wert``: die Ausgabe-Schlüssel, für die ein Gerät Kanäle im Δ hat, deren Tag aber keine Zeile führt (alle
    ``None``, HP-1, docs/HA-PARITAET.md)."""
    from backend.core.berechnungen.betriebsart_gemessen import geraetefeld_oder_innengeraete
    from backend.services.snapshot.aggregator import TAGESDETAIL_AUSGABE
    from backend.services.snapshot.keys import innengeraet_felder

    neu: dict[str, dict[str, float]] = {}
    felder_neu: dict[str, dict[str, dict[str, float]]] = {}
    ohne_wert: set[str] = set()
    for inv_id, inv in invs_by_id.items():
        typ = getattr(inv, "typ", None)
        if typ not in typen or not inv.ist_aktiv_an(datum):
            continue
        if typ == "e-auto" and (getattr(inv, "parent_investition_id", None) is not None or wallbox_deckt):
            continue
        praefix = f"inv:{inv_id}:"
        kandidaten = {k[len(praefix):] for k in delta if k.startswith(praefix)}
        for (t, feld), out in TAGESDETAIL_AUSGABE.items():
            if t != typ:
                continue
            felder = [k for k in (feld, *innengeraet_felder(feld, kandidaten)) if praefix + k in delta]
            werte_geraet = {k: delta[praefix + k] for k in felder if delta[praefix + k] is not None}
            if felder and not werte_geraet:
                ohne_wert.add(out)                                                  # HP-1: Kanal ohne Zeile am Tag
            d = geraetefeld_oder_innengeraete(werte_geraet, feld)
            if d is None:
                continue
            neu.setdefault(out, {})[inv_id] = neu.get(out, {}).get(inv_id, 0.0) + d
            felder_neu.setdefault(out, {}).setdefault(inv_id, {}).update(werte_geraet)
    return neu, felder_neu, ohne_wert - set(neu)


def detail_aus_kanaelen(detail, delta: Mapping[str, float], invs_by_id: Mapping[str, Any], datum: date,
                        typen: frozenset[str], wallbox_deckt: bool):
    """``TagesDetail`` mit den Ausgabe-Schlüsseln der Gerätetypen ``typen`` aus den Kanal-Δ ``delta``
    (``kanal_werte_je_inv``). Ein Schlüssel, für den kein Gerät einen Kanal im Δ hat, behält den Bestandswert (Zähler ohne
    Kanal). Ein Schlüssel, dessen Kanäle am Tag keine Zeile führen, hat keinen Wert — auch nicht aus den eigenen
    Zählerständen des Bestands (HP-1, docs/HA-PARITAET.md; Harte Regel Nr. 4) — und trägt den Grund «Zähler zugeordnet,
    für diesen Tag keine Zählerstände» (``GRUND_KEINE_ZAEHLERSTAENDE``)."""
    neu, felder_neu, ohne_wert = kanal_werte_je_inv(delta, invs_by_id, datum, typen, wallbox_deckt)
    if not neu and not ohne_wert:
        return detail

    def _ohne(m: Mapping) -> dict:
        return {k: v for k, v in m.items() if k not in ohne_wert}

    werte = {**_ohne(detail.werte), **{out: sum(v.values()) for out, v in neu.items()}}
    gruende = {k: g for k, g in detail.grund_je_feld.items() if k not in werte}
    return dataclasses.replace(
        detail, werte=werte, werte_je_inv={**_ohne(detail.werte_je_inv), **neu},
        felder_je_inv={**_ohne(detail.felder_je_inv), **felder_neu},
        grund_je_feld={**gruende, **{out: GRUND_KEINE_ZAEHLERSTAENDE for out in ohne_wert}},
    )


__all__ = ["detail_aus_kanaelen", "kanal_werte_je_inv"]
