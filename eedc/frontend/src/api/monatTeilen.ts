/**
 * Monat teilen — Monatstext und Monatskarte aus *Cockpit → Monat* (Bauplan 6.12.2026, Abschnitte 2.4, 6.6, 9).
 *
 * Text und Bild entstehen fertig im Backend (`api/routes/monat_teilen.py`, Regeln `services/monat_teilen/`); der Client
 * setzt nur die Abfrage-Parameter zusammen und zeigt, was kommt — er rechnet nichts und formatiert keine Zahl.
 */
import { api } from './client'

/** Spiegel von `MonatTeilenText` (Backend, `api/routes/monat_teilen.py`). */
export interface MonatTeilenText {
  verfuegbar: boolean
  /** Warum es keinen Text gibt (Zeilen mit `\n`) — nur bei `verfuegbar=false`. */
  grund: string | null
  /** Der fertige Monatstext — nur bei `verfuegbar=true`. */
  text: string | null
  /** Welche Schalter wirken (alle `false` bei `verfuegbar=false`); der Schalter «Hinweis auf eedc» wirkt immer. */
  bundesland_angeboten: boolean
  community_angeboten: boolean
  euro_angeboten: boolean
  /** «eedc-monatskarte-2026-10.png» — die Endung des Themas hängt die Oberfläche an. */
  bild_dateiname: string
}

/** Die vier Schalter; sie gelten für Text und Bild gemeinsam. */
export interface MonatTeilenSchalter {
  bundesland: boolean
  community: boolean
  hinweis: boolean
  euro: boolean
}

export type MonatskartenThema = 'hell' | 'dunkel'

function abfrage(jahr: number, monat: number, s: MonatTeilenSchalter, thema?: MonatskartenThema): string {
  const p = new URLSearchParams({
    jahr: String(jahr),
    monat: String(monat),
    bundesland: String(s.bundesland),
    community: String(s.community),
    hinweis: String(s.hinweis),
    euro: String(s.euro),
  })
  if (thema) p.set('thema', thema)
  return p.toString()
}

export const monatTeilenApi = {
  getText: (anlageId: number, jahr: number, monat: number, schalter: MonatTeilenSchalter) =>
    api.get<MonatTeilenText>(`/monat-teilen/${anlageId}/text?${abfrage(jahr, monat, schalter)}`),
}

/** Adresse der Monatskarte (PNG) — relativ wie `api/client.ts`, damit Ingress greift; Ziel von `<img>` und «Bild speichern». */
export function monatskarteUrl(
  anlageId: number, jahr: number, monat: number, schalter: MonatTeilenSchalter, thema: MonatskartenThema,
): string {
  return `./api/monat-teilen/${anlageId}/bild?${abfrage(jahr, monat, schalter, thema)}`
}

/** Dateiname des Bilds: `bild_dateiname` der Text-Antwort mit `-hell`/`-dunkel` vor `.png` (wie die Bild-Route ihn sendet). */
export function monatskarteDateiname(bildDateiname: string, thema: MonatskartenThema): string {
  return bildDateiname.replace(/\.png$/, `-${thema}.png`)
}
