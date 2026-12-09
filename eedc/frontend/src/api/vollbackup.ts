/**
 * Vollbackup (Bauplan «Vollbackup» 7.12.2026, Stufe S6 «Oberfläche») — die Aufrufe der Routen `api/routes/vollbackup.py`.
 *
 * Alle Texte für Anwender kommen fertig aus dem Backend (Felder `text`, `*_text`); der Client zeigt sie und rechnet nichts.
 * Schreibende Aufrufe und das Bereitstellen (bei gesetzter PIN gesperrt, `core/sperre.py::LESEND_GESPERRT`) gehen über
 * `api/client.ts` — dort sitzt die Entsperr-Abfrage. Heruntergeladen wird über eine Adresse mit Marke (`herunterladenUrl`).
 */
import { api, ApiError } from './client'
import { fetchApi } from './fetchApi'

/** Ablage-Schlüssel beim Herunterladen: Nummer der Anlage, «alle» oder eine Sicherung vor dem Zurückspielen. */
export type VollbackupSchluessel = number | 'alle' | 'sicherung'

export interface VollbackupBereit {
  marke: string
  dateiname: string
  bytes: number
  megabyte: number
  gueltig_s: number
  hinweis: string
}

export interface VollbackupGrund {
  code: string
  text: string
  /** Hinweise zum Abgleich mit Home Assistant: die Anlage des Vollbackups. */
  anlage_id?: number | null
}

export interface Textzeile {
  text?: string | null
}

export interface PruefAntwort {
  status: 'bereit' | 'abgelehnt'
  kennung?: string
  gruende?: VollbackupGrund[]
}

export interface VorschauGanzes {
  kennung: string
  moeglich: boolean
  ablehnungen: VollbackupGrund[]
  bestaetigungen: VollbackupGrund[]
  hinweise: VollbackupGrund[]
  backup: {
    umfang: 'alle' | 'anlage'
    eedc_version: string | null
    installation: 'addon' | 'standalone' | null
    alter_text: string
    anlagen: { id: number; name: string | null }[]
  }
  lage: { code: string; text: string | null; anlage_id: number | null }
  sicherheits_backup_text: string | null
  /** S6 K3: gehen Monatswerte und Infothek in dieser Lage (dieselbe Prüfung wie die Teile)? */
  teile_moeglich: boolean
  /** S6 K2-M2: geht irgendein Teil (auch «Einstellungen» ohne Anlage)? Dann steht «Einzelne Teile zurückholen» da. */
  ein_teil_moeglich: boolean
  ha_abgleich: (Textzeile & { anlage_id: number })[]
  /** Je Feld ein Satz; `label` nennt das Feld (der Satz nicht) — die Oberfläche fasst gleichlautende zusammen (L2 9.12.2026). */
  seit_dem_backup: { felder: (Textzeile & { key: string; anlage_id: number; label?: string | null })[] }
  monate_ohne_monatszeile: Textzeile[]
  ersetzen: {
    geraete_nur_im_ziel: Textzeile[]
    felder_andere_zuordnung: Textzeile[]
    monate: Textzeile[]
    tage: Textzeile
    sonst: Textzeile
  } | null
  zugang: Textzeile[]
  einstellungen_installation: Textzeile[]
  zwilling: Textzeile
}

export type TeilName = 'monatswerte' | 'infothek' | 'einstellungen'

export interface TeilMonat {
  monat: string
  zustand: 'neu' | 'anders' | 'herkunft' | 'gleich'
  felder: Textzeile[]
  text: string
}

export interface TeilVorschau {
  teil: TeilName
  moeglich: boolean
  ablehnungen: VollbackupGrund[]
  backup?: { stand_text?: string }
  nummern_text?: string | null
  sicherheits_backup_text?: string | null
  text?: string
  /** L2 9.12.2026: gibt es etwas zurückzuholen (dieselbe Bedingung wie beim Zurückholen)? `false` ⇒ Knopf gesperrt, kein
   *  Sicherungs-Satz. */
  zu_tun?: boolean
  monate?: TeilMonat[]
  bleiben?: Textzeile[]
  geraete_fehlen?: Textzeile[]
  geraete_nur_hier?: Textzeile[]
  eintraege?: (Textzeile & { zustand: string })[]
  verknuepfungen_entfallen?: Textzeile[]
  foto?: Textzeile
  einstellungen?: (Textzeile & { zustand: string })[]
}

export interface TeilErgebnis {
  status: 'zurueckgeholt' | 'nichts_zu_tun' | 'abgelehnt' | 'gescheitert'
  text?: string
  gruende?: VollbackupGrund[]
  /** Teil «Einstellungen»: der Neustart danach (`erfolg` ⇒ ausgelöst; eine Ablehnung nennt danach `GET /ergebnis` unter
   *  `kennung`, L2 9.12.2026). */
  neustart?: { erfolg: boolean; kennung?: string }
  sicherheits_backup?: { name: string; bytes: number } | null
}

export interface ZuordnungFeld {
  key: string
  text: string
  gleich: boolean
  link: string | null
  knopf: string | null
}

export interface Zuordnungen {
  anlagen: { anlage_id: number; name: string | null; text: string; felder: ZuordnungFeld[] }[]
  text: string
}

export interface BestaetigenAntwort {
  status: 'neustart' | 'abgelehnt' | 'bestaetigung_fehlt'
  auftrag?: string
  bestaetigt?: string
  text?: string
  gruende?: VollbackupGrund[]
}

export interface Nachfuellen {
  anlage_id: number
  von: string
  bis: string
  link: string
  knopf: string
  text: string
  /** K4 (Z-B1): «Tag neu aggregieren» für den Tag des Vollbackups — Tag, Sprung in die Werkbank, Knopf (ältere Ergebnisse ohne). */
  tag?: string
  tag_link?: string
  tag_knopf?: string
}

export interface Sicherung {
  name: string
  bytes: number
  megabyte: number
  text: string
}

export interface ErgebnisAntwort {
  gestartet_am: string | null
  auftrag_offen: boolean
  ergebnis: {
    auftrag?: string
    zustand: string
    text: string
    zeit?: string
    bestaetigt?: string
    sicherheits_backup?: { name: string; bytes: number }
    nachfuellen?: Nachfuellen[]
  } | null
  sicherungen: Sicherung[]
  /** L2 9.12.2026: der Neustart nach dem Teil «Einstellungen» wurde abgelehnt (`kennung` aus dessen Antwort). */
  teil_neustart_abgelehnt?: { kennung: string; text: string } | null
}

const BASIS = '/vollbackup'

/** S6 K6: eine Antwort ohne JSON beim Hochladen (etwa eine Grenze auf dem Weg zu eedc) — mit eigenem Satz statt Rohtext. */
export const TEXT_UPLOAD_OHNE_ANTWORT =
  'eedc hat auf das Hochladen keine lesbare Antwort gegeben — die Datei ist vermutlich nicht vollständig angekommen. Lade sie ' +
  'erneut hoch; scheitert es wieder, versuche es am Computer im Browser.'

export class UploadFehler extends Error {
  status: number
  constructor(status: number) {
    super(`${TEXT_UPLOAD_OHNE_ANTWORT} (Antwort ${status})`)
    this.name = 'UploadFehler'
    this.status = status
  }
}

async function hochladen(datei: File): Promise<PruefAntwort> {
  const form = new FormData()
  form.append('datei', datei)
  const res = await fetchApi(`./api${BASIS}/pruefen`, { method: 'POST', body: form })
  const typ = res.headers?.get?.('content-type') ?? ''
  if (!typ.includes('json')) throw new UploadFehler(res.status)
  const daten = await res.json()
  if (!res.ok) throw new ApiError(typeof daten?.detail === 'string' ? daten.detail : `HTTP ${res.status}`, res.status)
  return daten as PruefAntwort
}

/** Adresse der bereitgestellten Datei (relativ wie `api/client.ts`, damit Ingress greift). */
export function herunterladenUrl(schluessel: VollbackupSchluessel, marke: string): string {
  return `./api${BASIS}/herunterladen?anlage=${encodeURIComponent(String(schluessel))}&marke=${encodeURIComponent(marke)}`
}

/** Prüfabruf: `null` ⇒ nicht mehr bereit (404); sonst die Zahl der vollständigen Auslieferungen. */
export async function herunterladenPruefen(schluessel: VollbackupSchluessel, marke: string): Promise<number | null> {
  const res = await fetch(`${herunterladenUrl(schluessel, marke)}&pruefen=1`)
  if (res.status === 404) return null
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return ((await res.json()) as { ausgeliefert: number }).ausgeliefert
}

function teilQuery(anlageId?: number | null, monate?: string[] | null): string {
  const teile: string[] = []
  if (anlageId != null) teile.push(`anlage_id=${anlageId}`)
  for (const m of monate ?? []) teile.push(`monate=${encodeURIComponent(m)}`)
  return teile.length ? `?${teile.join('&')}` : ''
}

export const vollbackupApi = {
  bereitstellen(umfang: number | 'alle'): Promise<VollbackupBereit> {
    return api.get<VollbackupBereit>(`${BASIS}/bereitstellen?anlage=${encodeURIComponent(String(umfang))}`)
  },
  sicherungBereitstellen(name: string): Promise<VollbackupBereit> {
    return api.get<VollbackupBereit>(`${BASIS}/sicherung/bereitstellen?name=${encodeURIComponent(name)}`)
  },
  pruefen(datei: File): Promise<PruefAntwort> {
    return hochladen(datei)
  },
  vorschau(kennung: string): Promise<VorschauGanzes> {
    return api.get<VorschauGanzes>(`${BASIS}/vorschau/${encodeURIComponent(kennung)}`)
  },
  bestaetigen(kennung: string, bestaetigt: string[]): Promise<BestaetigenAntwort> {
    return api.post<BestaetigenAntwort>(`${BASIS}/bestaetigen`, { kennung, bestaetigt })
  },
  ergebnis(): Promise<ErgebnisAntwort> {
    return api.get<ErgebnisAntwort>(`${BASIS}/ergebnis`)
  },
  teilVorschau(teil: TeilName, kennung: string, anlageId?: number | null, monate?: string[] | null): Promise<TeilVorschau> {
    return api.get<TeilVorschau>(`${BASIS}/teil/${teil}/${encodeURIComponent(kennung)}${teilQuery(anlageId, monate)}`)
  },
  teilZurueckholen(teil: TeilName, kennung: string, anlageId?: number | null, monate?: string[] | null): Promise<TeilErgebnis> {
    return api.post<TeilErgebnis>(`${BASIS}/teil/${teil}`, { kennung, anlage_id: anlageId ?? null, monate: monate ?? null })
  },
  zuordnungen(kennung: string, anlageId?: number | null): Promise<Zuordnungen> {
    return api.get<Zuordnungen>(`${BASIS}/zuordnungen/${encodeURIComponent(kennung)}${teilQuery(anlageId)}`)
  },
}
