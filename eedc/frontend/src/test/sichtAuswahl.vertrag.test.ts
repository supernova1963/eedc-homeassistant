/**
 * Vertrag «Sicht-Auswahl» (N-834 Nachtrag): was Cockpit → Tag, Monat, Jahr und Auswertungen → ROI beim ersten Öffnen aus
 * ihren ersten Antworten wählen. Dieselben Fälle (`sichtAuswahlFaelle.json`) prüft das Backend gegen den Füll-Lauf
 * (`backend/tests/test_vorhalten.py`) — ändert sich hier eine Wahl, müssen die Fälle und `vorhalten_auswahl.py` folgen,
 * sonst rechnet der erste Besuch nach einem Neustart diese Sicht frisch.
 */
import { describe, expect, it, vi } from 'vitest'
import faelle from './sichtAuswahlFaelle.json'
import { neuesterTagDerLeiste, neuestesJahr } from '../v4/sichtAuswahl'
import { waehleDefaultMonat } from '../v4/CockpitMonatV4'
import { verschiebeIsoTage } from '../lib'

const gefragt: string[] = []
vi.mock('../api/client', () => ({
  api: { get: vi.fn((url: string) => { gefragt.push(url); return Promise.resolve({}) }) },
}))

import { investitionenApi } from '../api/investitionen'

interface Fall {
  name: string
  heute: string
  fenster: { datum: string }[]
  streng: { jahr: number; monat: number }[]
  verfuegbar: { jahr: number; monat: number }[]
  voll: { jahr: number; monat: number }[]
  strompreis: { netzbezug_arbeitspreis_cent_kwh: number; einspeiseverguetung_cent_kwh: number } | null
  erwartet: { tag: string; monat: { jahr: number; monat: number } | null; jahr: number | null; roi: string | null }
}

describe('Vertrag Sicht-Auswahl (Frontend-Seite)', () => {
  for (const f of (faelle as { faelle: Fall[] }).faelle) {
    it(f.name, async () => {
      // Tag: neuester Tag der Leiste, sonst gestern (CockpitTagV4).
      expect(neuesterTagDerLeiste(f.fenster, f.heute) ?? verschiebeIsoTage(f.heute, -1)).toBe(f.erwartet.tag)
      // Monat: Default-Vorwahl (das Backend hält beide Kandidaten bereit, zwischen denen sie wählt).
      const heute = new Date(`${f.heute}T12:00:00`)
      const monat = waehleDefaultMonat(f.streng, f.verfuegbar, f.voll, heute)
      expect(monat).toEqual(f.erwartet.monat)
      // Jahr: neuestes Jahr der vollen Liste.
      expect(neuestesJahr(f.voll)).toBe(f.erwartet.jahr)
      // ROI: Adresse mit den Preisen des aktuellen Tarifs (AuswertungenRoiV4 → getROIDashboard).
      gefragt.length = 0
      await investitionenApi.getROIDashboard(1, f.strompreis?.netzbezug_arbeitspreis_cent_kwh,
        f.strompreis?.einspeiseverguetung_cent_kwh)
      const query = gefragt[0].split('?')[1] ?? null
      expect(query).toBe(f.erwartet.roi)
    })
  }
})
