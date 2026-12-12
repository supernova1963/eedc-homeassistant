/**
 * Probe-Antwort der Route `GET /aussichten/heute/{id}/steuern` («App: Prognose-Seiten», Stufe C4, O-4) für die Vitest-Fälle
 * des Bausteins «Heute steuern» und der Sicht. Form wie an der Produktiv-Kopie gemessen (Sitzung 3, Uhr 05.12.2026 13:20);
 * jede Zahl absichtlich verschieden, damit ein Fall sieht, aus welchem Feld eine angezeigte Zahl stammt. Dazu vier
 * Geräte-Fenster (die keine Kopie an der Uhr trägt): Warmwasser mit Kosten und Ersparnis, Heizfenster mit Ersparnis
 * gegenüber dem Profil, Kühlfenster ohne Betrag, sonstiges Fenster mit Ersparnis 0. Seit der Tagesleiste (12.12.2026)
 * dazu die Stundenreihen der Sensoren (Überschuss, Kosten, Heizstrom), «Speicher leer um» und die `tagesachse`.
 */
import type { SteuerFenster, SteuernAntwort, SteuerWert } from '../api/aussichten'

function wert(key: string, name: string, value: unknown, over: Partial<SteuerWert['sensor']> = {}, modell: SteuerWert['modell'] = null,
  an = false): SteuerWert {
  return {
    sensor: {
      key, name, value: value as SteuerWert['sensor']['value'], unit: '', icon: 'mdi:x', category: 'steuerung',
      formel: `Formel ${name}`, berechnung: `Berechnung ${name}`, device_class: null, state_class: null, hinweis: null, attribute: {},
      ...over,
    },
    modell,
    an_home_assistant: an,
  }
}

function fenster(key: string, name: string, attribute: Record<string, unknown>, kosten: number | null, ersparnis: number | null,
  attr: SteuerFenster['ersparnis_attribut'], over: Partial<SteuerWert['sensor']> = {}): SteuerFenster {
  return {
    wert: wert(key, name, '2026-12-05T14:00:00+01:00', { device_class: 'timestamp', attribute, ...over }, 'A'),
    kosten_cent: kosten, ersparnis_cent: ersparnis, ersparnis_attribut: attr,
  }
}

export function steuernAntwort(over: Partial<SteuernAntwort> = {}): SteuernAntwort {
  return {
    anlage_id: 1,
    stand: '2026-12-05T13:20:00',
    export_aktiviert: true,
    speicher: [
      wert('eedc_speicher_soc_prozent', 'Ladestand', 41.5, { unit: '%' }),
      wert('eedc_speicher_voll_um_ts', 'Speicher voll um (Zeitstempel)', '2026-12-05T15:00:00+01:00', { device_class: 'timestamp' }, 'B', true),
      wert('eedc_speicher_leer_um_ts', 'Speicher leer um', '2026-12-05T22:00:00+01:00', { device_class: 'timestamp' }, 'B'),
      wert('eedc_speicher_reicht_bis_mitternacht', 'Speicher reicht bis Mitternacht', false, {}, 'B'),
    ],
    ueberschuss: [
      wert('eedc_ueberschuss_heute_kwh', 'Überschuss heute', 9, { unit: 'kWh', attribute: { stand: '13:00', defizit_heute_kwh: 5.575 } }, null, true),
      wert('eedc_ueberschuss_jetzt_kw', 'Überschuss letzte Stunde', 3.18, { unit: 'kW', attribute: { stunde_von: '12:00', stunde_bis: '13:00' } }),
      wert('eedc_ueberschuss_prognose_heute_kwh', 'Überschuss-Prognose heute', 6, { unit: 'kWh', attribute: {
        // Tagesleiste: Platz 12 … 14 = 11–14 Uhr (Backward), der Block nennt dieselben Stunden.
        stundenprofil_kwh: Array.from({ length: 24 }, (_, i) => ({ 12: 1.25, 13: 2.5, 14: 2.4 } as Record<number, number>)[i] ?? 0),
        fenster: [{ ab: '2026-12-05T11:00:00+01:00', bis: '2026-12-05T14:00:00+01:00', stunden: 3, min_kw: 1.25, summe_kwh: 6.15 }],
      } }, 'A'),
      wert('eedc_bestes_fenster_ab', 'Bestes Fenster ab', '2026-12-06T09:00:00+01:00', { device_class: 'timestamp', attribute: {
        // Das günstigste Fenster liegt morgen — auf der Achse von heute kein Rahmen.
        dauer_2h: { ab: '2026-12-06T09:00:00+01:00', bis: '2026-12-06T11:00:00+01:00', stunden: 2, kosten_cent_kwh: 11.5, delta_cent_kwh_vs_jetzt: -16.25 },
        dauer_1h: { ab: '2026-12-06T10:00:00+01:00', bis: '2026-12-06T11:00:00+01:00', stunden: 1, kosten_cent_kwh: 9.75, delta_cent_kwh_vs_jetzt: -18 },
        kosten_profil_cent_kwh: Array.from({ length: 25 }, (_, i) => (i >= 12 && i <= 14 ? 18.4 : 27.75)),
        preis_profil_cent_kwh: Array.from({ length: 25 }, () => 27.75),
      } }, 'A'),
    ],
    abweichung: [
      wert('eedc_prognose_abweichung_heute_prozent', 'Prognose-Abweichung heute', 18.3, { unit: '%', attribute: { bis_stunde: '13:00' } }),
    ],
    ueberschuss_vor_dem_auto_kwh: 10.4,
    erwarteter_ueberschuss_aus: 'ueberschuss_vor_dem_auto_kwh',
    nichts_zu_verschieben: false,
    nichts_zu_verschieben_schwelle_kwh: 3,
    fenster: [
      {
        investition_id: 7, bezeichnung: 'Wärmepumpe Keller', typ: 'waermepumpe',
        fenster: [
          fenster('wp_warmwasser_fenster_ab', 'Warmwasser-Fenster ab',
            { ab: '2026-12-05T14:00:00+01:00', bis: '2026-12-05T16:00:00+01:00' }, 41, 12, 'ersparnis_cent_vs_jetzt'),
          {
            // Das Heizfenster trägt die Zahl der günstigen Stunden (h), die Stunden als Attribut.
            wert: wert('wp_heizfenster_stunden', 'Günstige Heizstunden heute', 3,
              { unit: 'h', attribute: {
                guenstige_heizstunden: ['14:00', '15:00', '22:00'], heizzeit_stunden: 9,
                heizstrom_stundenprofil_kwh: Array.from({ length: 25 }, (_, i) => (i >= 15 ? 0.65 : 0)),
              } }, 'A'),
            kosten_cent: null, ersparnis_cent: 7, ersparnis_attribut: 'ersparnis_cent_vs_profil',
          },
          fenster('wp_kuehlfenster_ab', 'Kühlfenster ab',
            { ab: '2026-12-05T13:00:00+01:00', bis: '2026-12-05T15:00:00+01:00', kosten_cent_kwh: 3.21 }, null, null, null),
        ],
      },
      {
        investition_id: 9, bezeichnung: 'Trockner', typ: 'sonstiges',
        fenster: [
          fenster('sonstiges_fenster_ab', 'Fenster ab',
            { ab: '2026-12-05T19:00:00+01:00', bis: '2026-12-05T21:00:00+01:00' }, null, 0, 'ersparnis_cent_vs_jetzt'),
        ],
      },
    ],
    // Plätze 1 … 24 des 05.12. (Backward: Platz s = Stunde s−1 bis s), wie die Route sie trägt.
    tagesachse: Array.from({ length: 24 }, (_, i) => ({
      platz: i + 1,
      ab: `2026-12-05T${String(i).padStart(2, '0')}:00:00+01:00`,
      bis: i === 23 ? '2026-12-06T00:00:00+01:00' : `2026-12-05T${String(i + 1).padStart(2, '0')}:00:00+01:00`,
    })),
    modelle: {
      A: '7-Tage-Profil der Live-Kachel (Überschuss, Fenster)',
      B: '8-Wochen-Profil der Speicher-Simulation (voll um, leer um, reicht bis Mitternacht)',
    },
    ...over,
  }
}
