/**
 * API Client für eedc Backend
 *
 * Zentraler HTTP-Client mit Error Handling und TypeScript Support.
 * Verwendet relative Pfade für HA Ingress Kompatibilität.
 */

import { entsperrungAnfordern, sperrHeader } from '../lib/sperreSpeicher'
import { abrufBeginnt } from './abrufRuhe'
import { frischGewuenscht, KOPF_FRISCH, KOPF_STAND, standGemeldet } from './vorhalten'

// Relative Basis-URL für HA Ingress Support
// './api' wird relativ zur aktuellen Seite aufgelöst
const API_BASE = './api'

/**
 * Antwort-Code der Einstellungs-Sperre.
 *
 * Bewusst 423 und nicht 403: Ein 403 hat in dieser Anwendung andere Ursachen, und der
 * Entsperr-Dialog soll nur bei genau diesem einen Fall aufgehen.
 */
const GESPERRT = 423

class ApiError extends Error {
  status: number

  constructor(detail: string, status: number) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
  }
}

class ApiClient {
  private baseUrl: string

  constructor(baseUrl: string = API_BASE) {
    this.baseUrl = baseUrl
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {},
    schonWiederholt = false,
  ): Promise<T> {
    // L1 (Ladezeiten Stufe 1): offene sichteigene Abrufe zählen — die Statuszeile wartet, bis keiner mehr offen ist.
    const fertig = abrufBeginnt(endpoint)
    try {
      return await this.anfrage<T>(endpoint, options, schonWiederholt)
    } finally {
      fertig()
    }
  }

  private async anfrage<T>(
    endpoint: string,
    options: RequestInit,
    schonWiederholt: boolean,
  ): Promise<T> {
    const url = `${this.baseUrl}${endpoint}`

    // Die Köpfe entstehen bei JEDEM Versuch neu und werden zuletzt gesetzt — so ersetzt ein
    // `options.headers` sie nicht, und die Wiederholung nach dem Entsperren trägt den frischen
    // Nachweis. Bei FormData setzt der Browser den Content-Type (multipart mit Grenze) selbst.
    const istFormular = typeof FormData !== 'undefined' && options.body instanceof FormData
    // Ladezeiten Stufe 2: «frisch rechnen» statt aus der Ablage (Aktualisieren-Knöpfe, `api/vorhalten.ts`).
    const frisch: Record<string, string> =
      (options.method ?? 'GET') === 'GET' && frischGewuenscht(endpoint) ? { [KOPF_FRISCH]: '1' } : {}
    const config: RequestInit = {
      ...options,
      headers: {
        ...(istFormular ? {} : { 'Content-Type': 'application/json' }),
        ...sperrHeader(),
        ...frisch,
        ...options.headers,
      },
    }

    const response = await fetch(url, config)
    // Ladezeiten Stufe 2: Stand-Uhrzeit einer vorgehaltenen Antwort merken (Anzeige «Stand HH:MM» im Kopf der Sicht).
    const stand = response.headers?.get?.(KOPF_STAND)
    if (response.ok && stand) standGemeldet(endpoint, stand)

    // Einstellungs-Sperre: einmal den Dialog anbieten, dann denselben Aufruf
    // wiederholen. Nur EIN Wiederholungsversuch — sonst dreht sich der Aufruf im
    // Kreis, wenn der Nachweis serverseitig nicht angenommen wird.
    if (response.status === GESPERRT && !schonWiederholt) {
      if (await entsperrungAnfordern()) {
        return this.request<T>(endpoint, options, true)
      }
    }

    if (!response.ok) {
      let detail = 'Ein Fehler ist aufgetreten'

      try {
        const data = await response.json()
        if (typeof data.detail === 'string') {
          detail = data.detail
        } else if (Array.isArray(data.detail)) {
          // FastAPI/Pydantic-Validierungsfehler: lesbare Meldung statt rohem JSON.
          // Jeder Eintrag hat msg + loc (z. B. ["body", "bezeichnung"]).
          const msgs = data.detail
            .map((err: { msg?: string; loc?: (string | number)[] }) => {
              const field = Array.isArray(err.loc) ? err.loc[err.loc.length - 1] : undefined
              return field && field !== 'body' ? `${field}: ${err.msg}` : err.msg
            })
            .filter(Boolean)
          detail = msgs.length > 0 ? msgs.join('; ') : 'Eingabe ungültig'
        } else if (data.detail) {
          detail = JSON.stringify(data.detail)
        }
      } catch {
        // JSON parsing failed, use default error
      }

      throw new ApiError(detail, response.status)
    }

    // Handle 204 No Content
    if (response.status === 204) {
      return undefined as T
    }

    return response.json()
  }

  // GET Request — `frisch`: die Antwort frisch rechnen statt aus der Ablage (Kopf `x-eedc-frisch`, gleicher Schlüssel).
  async get<T>(endpoint: string, options?: { signal?: AbortSignal; frisch?: boolean }): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'GET',
      signal: options?.signal,
      ...(options?.frisch ? { headers: { [KOPF_FRISCH]: '1' } } : {}),
    })
  }

  // POST Request
  async post<T>(endpoint: string, data?: unknown, options?: { signal?: AbortSignal }): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'POST',
      body: data ? JSON.stringify(data) : undefined,
      signal: options?.signal,
    })
  }

  // PUT Request
  async put<T>(endpoint: string, data: unknown): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'PUT',
      body: JSON.stringify(data),
    })
  }

  // DELETE Request
  async delete<T = void>(endpoint: string): Promise<T> {
    return this.request<T>(endpoint, { method: 'DELETE' })
  }

  // PATCH Request
  async patch<T>(endpoint: string, data: unknown): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  }

  // File Upload
  async upload<T>(
    endpoint: string,
    file: File,
    fieldName: string = 'file',
    extraFields?: Record<string, string | undefined | null>,
  ): Promise<T> {
    const formData = new FormData()
    formData.append(fieldName, file)
    if (extraFields) {
      for (const [key, value] of Object.entries(extraFields)) {
        if (value !== undefined && value !== null && value !== '') {
          formData.append(key, value)
        }
      }
    }

    return this.request<T>(endpoint, {
      method: 'POST',
      body: formData,
    })
  }
}

// Singleton instance
export const api = new ApiClient()
export { ApiError }
