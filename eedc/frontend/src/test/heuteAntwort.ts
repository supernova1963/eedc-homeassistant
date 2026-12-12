/**
 * Probe-Antwort der Route `GET /aussichten/heute/{id}` («App: Prognose-Seiten», Stufe C4, O-1 · O-2 · O-3) für die
 * Vitest-Fälle der drei Bausteine und der Sicht. Jede Zahl ist absichtlich verschieden, damit ein Fall sieht, aus
 * welchem Feld eine angezeigte Zahl stammt (eine Zahl, die der Client selbst bildete, stünde in keinem Feld).
 *
 * Die Datums-Werte sind feste Kalendertage ohne Bezug zur Uhr der Probe (die Bausteine formatieren sie nur).
 */
import type { HeuteAntwort, HeuteSlot } from '../api/aussichten'

/** 24 Slots: Ist bis Slot 13 (Messgrenze), Erwartung danach, Morgen-Profil und Band über den Tag. */
function slots(): HeuteSlot[] {
  return Array.from({ length: 24 }, (_, h) => {
    const tag = h >= 8 && h <= 17
    return {
      slot: h,
      zeit: `${String(h).padStart(2, '0')}:00`,
      ist_kwh: tag && h <= 13 ? 1 + h / 100 : null,
      prognose_kwh: tag ? 1.5 + h / 100 : null,
      erwartung_kwh: tag && h > 13 ? 1.2 + h / 100 : null,
      morgen_kwh: tag ? 1.4 + h / 100 : null,
      band_unten_kwh: tag ? 0.7 + h / 100 : null,
      band_oben_kwh: tag ? 2.1 + h / 100 : null,
    }
  })
}

export function heuteAntwort(over: Partial<HeuteAntwort> = {}, kopf: Partial<NonNullable<HeuteAntwort['kopf']>> = {}): HeuteAntwort {
  return {
    anlage_id: 1,
    verfuegbar: true,
    grund: null,
    stand: '2026-12-11T13:20',
    ohne_pv_stunden: false,
    kopf: {
      quelle: 'eedc',
      quelle_hinweis: null,
      prognose_heute_kwh: 19.7,
      erwartet_heute_kwh: 18.4,
      bis_jetzt_kwh: 9.3,
      bis_jetzt_gemessen_kwh: 9.3,
      messgrenze_slot: 13,
      rest_heute_kwh: 8.6,
      nachfuehr_faktor: 0.94,
      morgen_kwh: 14.2,
      morgen_quelle: 'eedc',
      morgen_wetter_symbol: 'partly_cloudy',
      morgen_stand_kwh: 17.9,
      morgen_stand_stunde: 7,
      spanne_heute: {
        quelle: 'eedc', unten_kwh: 12.1, oben_kwh: 22.6, tage: 90,
        stunden_unten_kwh: null, stunden_oben_kwh: null,
      },
      spanne_morgen: { quelle: 'eedc', unten_kwh: 8.8, oben_kwh: 17.3, tage: 64 },
      spanne_bezug: 'der letzten 90 Tage',
      lage_satz: {
        quelle: 'eedc', satz: 'heller', grund: null, ist_kwh: 9.3, soll_kwh: 7.6, bis_slot: 13,
        morgen_stand_kwh: 17.9, morgen_stand_stunde: 7,
      },
      ...kopf,
    },
    tagesverlauf: slots(),
    quellen_linien: [
      { quelle: 'solcast', stand_stunde: 12, kwh: 16.3, stundenprofil: Array.from({ length: 24 }, (_, h) => (h >= 9 && h <= 16 ? 1.9 : 0)) },
    ],
    naechste_tage: [
      { datum: '2026-12-12', kwh: 14.2, quelle: 'eedc', rueckfall: false, wetter_symbol: 'partly_cloudy' },
      { datum: '2026-12-13', kwh: 6.4, quelle: 'eedc', rueckfall: false, wetter_symbol: 'rainy' },
      // Ohne Symbol (Route: der Kanon trägt den Tag nicht oder kennt kein Wetter) — kein vorgetäuschtes Wetter.
      { datum: '2026-12-14', kwh: 11.8, quelle: 'eedc', rueckfall: false, wetter_symbol: null },
    ],
    quellen_nicht_gezaehlt: [],
    grundmenge: {},
    ...over,
  }
}
