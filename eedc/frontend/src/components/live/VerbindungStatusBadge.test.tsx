/**
 * Status-Marke «MQTT-Broker-Verbindung» (N-849): lehnt der Broker ab, läuft der Dienst weiter
 * (`subscriber_aktiv`), verbunden ist er nicht — die Marke liest `verbunden`.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'

vi.mock('../../api/liveDashboard', () => ({
  liveDashboardApi: {
    getMqttSettings: vi.fn().mockResolvedValue({ enabled: true }),
    getMqttStatus: vi.fn(),
  },
}))
vi.mock('../../api/ha', () => ({
  haApi: { getMqttConfig: vi.fn().mockResolvedValue({ broker_konfiguriert: true, auto_publish: false }) },
}))
vi.mock('../../api/haRemote', () => ({ haRemoteApi: { getSettings: vi.fn() } }))

import VerbindungStatusBadge from './VerbindungStatusBadge'
import { liveDashboardApi } from '../../api/liveDashboard'

describe('VerbindungStatusBadge mqtt', () => {
  beforeEach(() => vi.mocked(liveDashboardApi.getMqttStatus).mockReset())

  it('Dienst läuft, Broker lehnt ab ⇒ «Import an · nicht verbunden»; verbunden ⇒ «verbunden · Import an»', async () => {
    const status = vi.mocked(liveDashboardApi.getMqttStatus)
    status.mockResolvedValueOnce({ verfuegbar: true, subscriber_aktiv: true, verbunden: false })
    const { unmount } = render(<VerbindungStatusBadge kind="mqtt" />)
    expect(await screen.findByText('Import an · nicht verbunden')).toBeInTheDocument()
    unmount()

    // Gegenprobe: lebende Verbindung.
    status.mockResolvedValueOnce({ verfuegbar: true, subscriber_aktiv: true, verbunden: true })
    render(<VerbindungStatusBadge kind="mqtt" />)
    expect(await screen.findByText('verbunden · Import an')).toBeInTheDocument()
  })
})
