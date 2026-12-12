/**
 * Die Demo-Lage für «Heute steuern» (Tagesleiste, 12.12.2026): die Antwort der Route `GET /aussichten/heute/4/steuern`
 * am Lab-Kandidaten rc73 (Demo-Anlage, 12.12.2026 07:26), wörtlich übernommen — Datei
 * `ha-bauform-werkzeug/prognose-darstellung/c5/heute-steuern-tagesleiste/lab/steuern-anlage4-rc73.json`. Dazu das Feld
 * `tagesachse`, das die Route seit diesem Bau trägt (Plätze 1 … 24 des 12.12., Backward: Platz s = Stunde s−1 bis s).
 * Die Demo-Anlage hat keinen Ladestand in den Stundenwerten — die Gruppe `speicher` ist leer.
 */
import type { SteuernAntwort } from '../api/aussichten'

export function steuernDemo(): SteuernAntwort {
  return structuredClone(DEMO)
}

const DEMO: SteuernAntwort = {
  "anlage_id": 4,
  "stand": "2026-12-12T07:26:20",
  "export_aktiviert": true,
  "speicher": [],
  "ueberschuss": [
    {
      "sensor": {
        "key": "eedc_ueberschuss_heute_kwh",
        "name": "Überschuss heute",
        "value": 0,
        "unit": "kWh",
        "icon": "mdi:solar-power-variant",
        "category": "steuerung",
        "formel": "Σ max(0; Erzeugung − Verbrauch) je Stunde, heute bis jetzt — die Zahl von Cockpit → Tag; Defizit als Attribut",
        "berechnung": "Σ der Stundenüberschüsse heute, die Zahl von Cockpit → Tag",
        "device_class": "energy",
        "state_class": "total_increasing",
        "hinweis": null,
        "attribute": {
          "defizit_heute_kwh": 10.969,
          "stand": "07:00"
        }
      },
      "modell": null,
      "an_home_assistant": true
    },
    {
      "sensor": {
        "key": "eedc_ueberschuss_jetzt_kw",
        "name": "Überschuss letzte Stunde",
        "value": -2.53,
        "unit": "kW",
        "icon": "mdi:flash",
        "category": "steuerung",
        "formel": "Überschuss der letzten vollständigen Stundenzeile (Stundenmittel); negativ = Defizit",
        "berechnung": "Stundenmittel der Stunde 06:00–07:00 — kein Live-Wert",
        "device_class": "power",
        "state_class": "measurement",
        "hinweis": null,
        "attribute": {
          "stunde_von": "06:00",
          "stunde_bis": "07:00",
          "defizit_kw": 2.528
        }
      },
      "modell": null,
      "an_home_assistant": false
    },
    {
      "sensor": {
        "key": "eedc_ueberschuss_verfuegbar",
        "name": "Überschuss verfügbar",
        "value": false,
        "unit": "",
        "icon": "mdi:solar-power",
        "category": "steuerung",
        "formel": "AN, wenn der Überschuss der letzten vollen Stunde über 0 liegt",
        "berechnung": null,
        "device_class": "power",
        "state_class": null,
        "hinweis": null,
        "attribute": {}
      },
      "modell": null,
      "an_home_assistant": false
    },
    {
      "sensor": {
        "key": "eedc_ueberschuss_prognose_heute_kwh",
        "name": "Überschuss-Prognose heute",
        "value": 2,
        "unit": "kWh",
        "icon": "mdi:chart-areaspline",
        "category": "steuerung",
        "formel": "Σ max(0; PV-Prognose − Verbrauchsprognose) je Stunde heute; Stundenreihen und Überschuss-Blöcke als Attribut",
        "berechnung": "Σ max(0; PV-Prognose − Verbrauchsprognose) je Stunde (Modell A)",
        "device_class": null,
        "state_class": "measurement",
        "hinweis": null,
        "attribute": {
          "stundenprofil_kwh": [
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.81,
            1.54,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0
          ],
          "defizit_stundenprofil_kwh": [
            1.18,
            1.19,
            1.21,
            1.23,
            1.23,
            1.22,
            1.22,
            3.12,
            2.01,
            1.26,
            0.4,
            0.0,
            0.0,
            0.51,
            1.34,
            0.58,
            1.25,
            1.38,
            1.73,
            3.98,
            3.19,
            2.54,
            2.05,
            1.48
          ],
          "fenster": [
            {
              "ab": "2026-12-12T10:00:00+01:00",
              "bis": "2026-12-12T12:00:00+01:00",
              "stunden": 2,
              "min_kw": 0.81,
              "summe_kwh": 2.35
            }
          ],
          "profil_typ": "individuell_wochenende",
          "profil_tage": 2
        }
      },
      "modell": "A",
      "an_home_assistant": false
    },
    {
      "sensor": {
        "key": "eedc_bestes_fenster_ab",
        "name": "Bestes Fenster ab",
        "value": "2026-12-12T10:00:00+01:00",
        "unit": "",
        "icon": "mdi:calendar-clock",
        "category": "steuerung",
        "formel": "Beginn des günstigsten 2-Stunden-Fensters ab jetzt; die Dauern 1/2/3/4 h und das Kostenprofil je kWh als Attribut",
        "berechnung": "Günstigstes zusammenhängendes 2-Stunden-Fenster ab jetzt — Kosten je kWh, in Überschuss-Stunden um den Überschussanteil gemindert",
        "device_class": "timestamp",
        "state_class": null,
        "hinweis": null,
        "attribute": {
          "dauer_1h": {
            "ab": "2026-12-12T11:00:00+01:00",
            "bis": "2026-12-12T12:00:00+01:00",
            "stunden": 1,
            "kosten_cent_kwh": 0.0,
            "delta_cent_kwh_vs_jetzt": -30.0
          },
          "dauer_2h": {
            "ab": "2026-12-12T10:00:00+01:00",
            "bis": "2026-12-12T12:00:00+01:00",
            "stunden": 2,
            "kosten_cent_kwh": 2.85,
            "delta_cent_kwh_vs_jetzt": -27.15
          },
          "dauer_3h": {
            "ab": "2026-12-12T09:00:00+01:00",
            "bis": "2026-12-12T12:00:00+01:00",
            "stunden": 3,
            "kosten_cent_kwh": 11.9,
            "delta_cent_kwh_vs_jetzt": -18.1
          },
          "dauer_4h": {
            "ab": "2026-12-12T08:00:00+01:00",
            "bis": "2026-12-12T12:00:00+01:00",
            "stunden": 4,
            "kosten_cent_kwh": 16.43,
            "delta_cent_kwh_vs_jetzt": -13.57
          },
          "kosten_profil_cent_kwh": [
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            5.7,
            0.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0
          ],
          "preis_profil_cent_kwh": [
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0,
            30.0
          ],
          "frist": "2026-12-13T00:00:00+01:00",
          "preisquelle": "vertrag",
          "profil_typ": "individuell_wochenende",
          "profil_tage": 2
        }
      },
      "modell": "A",
      "an_home_assistant": false
    }
  ],
  "abweichung": [
    {
      "sensor": {
        "key": "eedc_prognose_auffaellig",
        "name": "Prognose-Abweichung auffällig",
        "value": false,
        "unit": "",
        "icon": "mdi:alert-outline",
        "category": "steuerung",
        "formel": "AN, wenn die Tagesabweichung über dem Doppelten des mittleren Fehlers der letzten 30 Tage liegt — frühestens nach 3 vollen Sonnenstunden",
        "berechnung": null,
        "device_class": "problem",
        "state_class": null,
        "hinweis": "noch keine 3 vollen Sonnenstunden (0) — die Abweichung ist noch nicht aussagekräftig",
        "attribute": {
          "schwelle_prozent": 74.0,
          "mae_30_tage_prozent": 37.0,
          "mae_tage": 8,
          "sonnenstunden_bisher": 0,
          "grund": "noch keine 3 vollen Sonnenstunden (0) — die Abweichung ist noch nicht aussagekräftig"
        }
      },
      "modell": null,
      "an_home_assistant": false
    }
  ],
  "ueberschuss_vor_dem_auto_kwh": 2.8,
  "erwarteter_ueberschuss_aus": "ueberschuss_vor_dem_auto_kwh",
  "nichts_zu_verschieben": false,
  "nichts_zu_verschieben_schwelle_kwh": 3.0,
  "fenster": [
    {
      "investition_id": 28,
      "bezeichnung": "Daikin Altherma 3 H HT",
      "typ": "waermepumpe",
      "fenster": [
        {
          "wert": {
            "sensor": {
              "key": "wp_heizfenster_stunden",
              "name": "Günstige Heizstunden heute",
              "value": 10,
              "unit": "h",
              "icon": "mdi:radiator",
              "category": "waermepumpe",
              "formel": "Anzahl der Stunden innerhalb der erwarteten Heizzeit, in die sich das Heizprofil günstiger verschieben ließe; erwartetes Heizstrom-Stundenprofil als Attribut",
              "berechnung": "10 von 16 Stunden der erwarteten Heizzeit — Verschiebung der gleichen Menge in die günstigsten davon",
              "device_class": null,
              "state_class": "measurement",
              "hinweis": null,
              "attribute": {
                "heizstrom_stundenprofil_kwh": [
                  0.81,
                  0.81,
                  0.83,
                  0.84,
                  0.84,
                  0.84,
                  0.81,
                  2.29,
                  0.75,
                  1.27,
                  1.14,
                  1.0,
                  1.34,
                  1.41,
                  1.5,
                  1.51,
                  1.3,
                  0.94,
                  0.92,
                  2.36,
                  1.52,
                  1.61,
                  1.59,
                  1.1,
                  0.0
                ],
                "guenstige_heizstunden": [
                  "07:00",
                  "08:00",
                  "09:00",
                  "10:00",
                  "11:00",
                  "12:00",
                  "13:00",
                  "14:00",
                  "15:00",
                  "16:00"
                ],
                "ersparnis_cent_vs_profil": 64,
                "heizzeit_stunden": 16,
                "preisquelle": "vertrag",
                "profil_typ": "individuell_wochenende",
                "profil_tage": 2
              }
            },
            "modell": "A",
            "an_home_assistant": false
          },
          "kosten_cent": null,
          "ersparnis_cent": 64.0,
          "ersparnis_attribut": "ersparnis_cent_vs_profil"
        }
      ]
    },
    {
      "investition_id": 29,
      "bezeichnung": "Bosch Climate 5000 Multisplit",
      "typ": "waermepumpe",
      "fenster": [
        {
          "wert": {
            "sensor": {
              "key": "wp_heizfenster_stunden",
              "name": "Günstige Heizstunden heute",
              "value": 10,
              "unit": "h",
              "icon": "mdi:radiator",
              "category": "waermepumpe",
              "formel": "Anzahl der Stunden innerhalb der erwarteten Heizzeit, in die sich das Heizprofil günstiger verschieben ließe; erwartetes Heizstrom-Stundenprofil als Attribut",
              "berechnung": "10 von 16 Stunden der erwarteten Heizzeit — Verschiebung der gleichen Menge in die günstigsten davon",
              "device_class": null,
              "state_class": "measurement",
              "hinweis": null,
              "attribute": {
                "heizstrom_stundenprofil_kwh": [
                  0.81,
                  0.81,
                  0.83,
                  0.84,
                  0.84,
                  0.84,
                  0.81,
                  2.29,
                  0.75,
                  1.27,
                  1.14,
                  1.0,
                  1.34,
                  1.41,
                  1.5,
                  1.51,
                  1.3,
                  0.94,
                  0.92,
                  2.36,
                  1.52,
                  1.61,
                  1.59,
                  1.1,
                  0.0
                ],
                "guenstige_heizstunden": [
                  "07:00",
                  "08:00",
                  "09:00",
                  "10:00",
                  "11:00",
                  "12:00",
                  "13:00",
                  "14:00",
                  "15:00",
                  "16:00"
                ],
                "ersparnis_cent_vs_profil": 64,
                "heizzeit_stunden": 16,
                "preisquelle": "vertrag",
                "profil_typ": "individuell_wochenende",
                "profil_tage": 2
              }
            },
            "modell": "A",
            "an_home_assistant": false
          },
          "kosten_cent": null,
          "ersparnis_cent": 64.0,
          "ersparnis_attribut": "ersparnis_cent_vs_profil"
        }
      ]
    }
  ],
  "modelle": {
    "A": "7-Tage-Profil der Live-Kachel (Überschuss, Fenster)",
    "B": "8-Wochen-Profil der Speicher-Simulation (voll um, leer um, reicht bis Mitternacht)"
  },
  "tagesachse": [
    {
      "platz": 1,
      "ab": "2026-12-12T00:00:00+01:00",
      "bis": "2026-12-12T01:00:00+01:00"
    },
    {
      "platz": 2,
      "ab": "2026-12-12T01:00:00+01:00",
      "bis": "2026-12-12T02:00:00+01:00"
    },
    {
      "platz": 3,
      "ab": "2026-12-12T02:00:00+01:00",
      "bis": "2026-12-12T03:00:00+01:00"
    },
    {
      "platz": 4,
      "ab": "2026-12-12T03:00:00+01:00",
      "bis": "2026-12-12T04:00:00+01:00"
    },
    {
      "platz": 5,
      "ab": "2026-12-12T04:00:00+01:00",
      "bis": "2026-12-12T05:00:00+01:00"
    },
    {
      "platz": 6,
      "ab": "2026-12-12T05:00:00+01:00",
      "bis": "2026-12-12T06:00:00+01:00"
    },
    {
      "platz": 7,
      "ab": "2026-12-12T06:00:00+01:00",
      "bis": "2026-12-12T07:00:00+01:00"
    },
    {
      "platz": 8,
      "ab": "2026-12-12T07:00:00+01:00",
      "bis": "2026-12-12T08:00:00+01:00"
    },
    {
      "platz": 9,
      "ab": "2026-12-12T08:00:00+01:00",
      "bis": "2026-12-12T09:00:00+01:00"
    },
    {
      "platz": 10,
      "ab": "2026-12-12T09:00:00+01:00",
      "bis": "2026-12-12T10:00:00+01:00"
    },
    {
      "platz": 11,
      "ab": "2026-12-12T10:00:00+01:00",
      "bis": "2026-12-12T11:00:00+01:00"
    },
    {
      "platz": 12,
      "ab": "2026-12-12T11:00:00+01:00",
      "bis": "2026-12-12T12:00:00+01:00"
    },
    {
      "platz": 13,
      "ab": "2026-12-12T12:00:00+01:00",
      "bis": "2026-12-12T13:00:00+01:00"
    },
    {
      "platz": 14,
      "ab": "2026-12-12T13:00:00+01:00",
      "bis": "2026-12-12T14:00:00+01:00"
    },
    {
      "platz": 15,
      "ab": "2026-12-12T14:00:00+01:00",
      "bis": "2026-12-12T15:00:00+01:00"
    },
    {
      "platz": 16,
      "ab": "2026-12-12T15:00:00+01:00",
      "bis": "2026-12-12T16:00:00+01:00"
    },
    {
      "platz": 17,
      "ab": "2026-12-12T16:00:00+01:00",
      "bis": "2026-12-12T17:00:00+01:00"
    },
    {
      "platz": 18,
      "ab": "2026-12-12T17:00:00+01:00",
      "bis": "2026-12-12T18:00:00+01:00"
    },
    {
      "platz": 19,
      "ab": "2026-12-12T18:00:00+01:00",
      "bis": "2026-12-12T19:00:00+01:00"
    },
    {
      "platz": 20,
      "ab": "2026-12-12T19:00:00+01:00",
      "bis": "2026-12-12T20:00:00+01:00"
    },
    {
      "platz": 21,
      "ab": "2026-12-12T20:00:00+01:00",
      "bis": "2026-12-12T21:00:00+01:00"
    },
    {
      "platz": 22,
      "ab": "2026-12-12T21:00:00+01:00",
      "bis": "2026-12-12T22:00:00+01:00"
    },
    {
      "platz": 23,
      "ab": "2026-12-12T22:00:00+01:00",
      "bis": "2026-12-12T23:00:00+01:00"
    },
    {
      "platz": 24,
      "ab": "2026-12-12T23:00:00+01:00",
      "bis": "2026-12-13T00:00:00+01:00"
    }
  ]
}
