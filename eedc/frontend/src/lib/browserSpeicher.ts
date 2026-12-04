/**
 * browserSpeicher — der geschützte Zugang zum Browser-Speicher (`localStorage`), N-834 (4.12.2026).
 *
 * In einem Rahmen ohne Speicher (Sandbox ohne `allow-same-origin`, vom Browser gesperrter Speicher, manche
 * WebViews) **wirft** schon der Zugriff auf `localStorage`. Beim Start — `ThemeProvider` liegt außerhalb der
 * Fehlergrenze (`main.tsx`) — hieß das eine weiße Seite, in der Anlagenwahl ein «Neu laden» im Kreis. Hier fängt
 * jeder Zugriff den Fehler: lesen ergibt `null`, schreiben und löschen entfallen still; eedc läuft dann mit den
 * Vorgaben (Thema «System», erste Anlage, Start auf Live).
 *
 * Persistenz-SoT (Style-Guide C4, `scripts/check-persistenz.mjs`): Schlüssel nach dem Schema `eedc-<bereich>[:<zweck>]`
 * (Bestandsschlüssel behalten ihren Namen).
 */

/** Wert zum Schlüssel, `null` wenn keiner da ist oder der Speicher nicht lesbar ist. */
export function liesSpeicher(schluessel: string): string | null {
  try {
    return window.localStorage.getItem(schluessel)
  } catch {
    return null
  }
}

/** Wert ablegen; ohne Speicher still nichts. */
export function schreibeSpeicher(schluessel: string, wert: string): void {
  try {
    window.localStorage.setItem(schluessel, wert)
  } catch {
    /* Speicher nicht verfügbar — die Wahl gilt nur bis zum Neuladen */
  }
}

/** Schlüssel entfernen; ohne Speicher still nichts. */
export function entferneSpeicher(schluessel: string): void {
  try {
    window.localStorage.removeItem(schluessel)
  } catch {
    /* Speicher nicht verfügbar */
  }
}
