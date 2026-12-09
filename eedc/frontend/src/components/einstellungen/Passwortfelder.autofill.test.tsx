/**
 * Passwortfelder der Einstellungen — Kennzeichnung gegen gespeicherte Zugangsdaten.
 *
 * Anlass: JayJayX (simon42 T89667 #481, 1.12.2026), wie zuvor Radiocarbonat (#316/#319) —
 * Firefox setzt beim Wechsel in die Einstellungen den HA-Benutzernamen in die Suche, die
 * Liste ist leer. eedc läuft im HA-Ingress unter der Adresse von Home Assistant; steht ein
 * Passwortfeld auf der Seite, füllt der Login-Manager dort das Passwort ein und den
 * Benutzernamen in das Textfeld davor (erschlossen, im Browser nicht gemessen). Der
 * Riegel sitzt deshalb am Passwortfeld: der SoT `ui/Input` setzt für `type="password"`
 * den Standard `new-password` — auch im Entsperr-Dialog (Gernot 4.12.2026: als
 * `current-password` schrieb Firefox dort weiter den Benutzernamen in die Suche und das
 * HA-Passwort ins PIN-Feld; gemessen am Lab, `opus-berichte/MESSUNG-FIREFOX-AUTOFILL-2026-12-04.md`).
 *
 * ⚠ Gemessen wird das gerenderte Attribut an jeder Stelle, die ein Passwortfeld zeigt —
 * nicht, ob ein bestimmter Browser sich daran hält. Die Probe in echtem Firefox macht
 * Gernot im Lab. Die Passwortfelder des Erst-Setups prüft `IntegrationStep.test.tsx`.
 */
import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent, act } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

vi.mock('../../api/sperre', () => ({
  sperreApi: {
    status: vi.fn().mockResolvedValue({ pin_gesetzt: true, entsperrt: false }),
    setzePin: vi.fn(), entfernePin: vi.fn(), entsperren: vi.fn(), sperren: vi.fn(),
  },
}))
vi.mock('../../api/liveDashboard', () => ({
  liveDashboardApi: {
    getMqttSettings: vi.fn().mockResolvedValue({
      enabled: true, host: 'localhost', port: 1883, username: '', password: '', quelle: 'db',
    }),
    getMqttStatus: vi.fn().mockResolvedValue(null),
  },
}))
vi.mock('../../api/haRemote', () => ({
  haRemoteApi: {
    getSettings: vi.fn().mockResolvedValue({
      supervisor_verfuegbar: false, enabled: true, base_url: '', token: '',
    }),
  },
}))
vi.mock('../../api/anlagen', () => ({ anlagenApi: { list: vi.fn().mockResolvedValue([]) } }))
vi.mock('../../api/investitionen', () => ({ investitionenApi: { list: vi.fn().mockResolvedValue([]) } }))
vi.mock('../../api/connector', () => ({
  connectorApi: { getConnectors: vi.fn().mockResolvedValue([]), getStatus: vi.fn() },
}))
vi.mock('../../api/cloudImport', () => ({
  cloudImportApi: {
    getProviders: vi.fn().mockResolvedValue([{
      id: 'probe', name: 'Probe-Cloud', hersteller: 'Probe', beschreibung: 'Probe',
      anleitung: '', getestet: true,
      credential_fields: [
        { id: 'user', label: 'Benutzer', type: 'text', placeholder: '', required: true, options: [] },
        { id: 'pw', label: 'Kennwort', type: 'password', placeholder: '', required: true, options: [] },
      ],
    }]),
  },
}))

import SperreEinstellung from './SperreEinstellung'
import MqttBrokerForm from '../live/MqttBrokerForm'
import HaVerbindungForm from '../live/HaVerbindungForm'
import ConnectorSetupWizard from '../../pages/ConnectorSetupWizard'
import CloudImportWizard from '../../pages/CloudImportWizard'
import { SperreProvider } from '../../context/SperreContext'
import { entsperrungAnfordern } from '../../lib/sperreSpeicher'
import { liveDashboardApi } from '../../api/liveDashboard'

/**
 * Feld unter seiner sichtbaren Beschriftung. `ui/Input`/`ui/Select` verbinden Label und Feld nur
 * über `id`/`name`; diese Felder tragen keins — deshalb über den gemeinsamen Container.
 */
function feldZu(text: string | RegExp, tag: 'input' | 'select' = 'input'): HTMLElement {
  const label = screen.getByText(text, { selector: 'label' })
  const feld = label.parentElement?.querySelector(tag)
  if (!feld) throw new Error(`kein ${tag} unter «${String(text)}»`)
  return feld
}

const ROUTER_FUTURE = { v7_startTransition: true, v7_relativeSplatPath: true }

/** Alle Passwortfelder im gerenderten DOM (auch ohne Label). */
function passwortfelder(): HTMLInputElement[] {
  return Array.from(document.querySelectorAll<HTMLInputElement>('input[type="password"]'))
}

describe('Passwortfelder der Einstellungen — autocomplete', () => {
  it('Anlage → Einstellungs-PIN: «PIN» und «Wiederholen» tragen new-password', () => {
    render(<SperreEinstellung />)
    expect(feldZu('PIN')).toHaveAttribute('autocomplete', 'new-password')
    expect(feldZu('Wiederholen')).toHaveAttribute('autocomplete', 'new-password')
    expect(passwortfelder()).toHaveLength(2)
  })

  it('MQTT-Broker-Verbindung: «Passwort» trägt new-password (vorher off)', async () => {
    render(<MqttBrokerForm />)
    await screen.findByText('Passwort', { selector: 'label' })
    const feld = feldZu('Passwort')
    expect(feld).toHaveAttribute('autocomplete', 'new-password')
    expect(passwortfelder()).toHaveLength(1)
  })

  it('HA-Verbindung (Standalone): «Long-Lived-Token» trägt new-password (vorher off)', async () => {
    render(<HaVerbindungForm />)
    await screen.findByText(/Long-Lived-Token/, { selector: 'label' })
    const feld = feldZu(/Long-Lived-Token/)
    expect(feld).toHaveAttribute('autocomplete', 'new-password')
    expect(passwortfelder()).toHaveLength(1)
  })

  it('Import-Assistenten → Geräte-Connector: «Passwort» trägt new-password', async () => {
    render(<MemoryRouter future={ROUTER_FUTURE}><ConnectorSetupWizard /></MemoryRouter>)
    await screen.findByText('Passwort', { selector: 'label' })
    const feld = feldZu('Passwort')
    expect(feld).toHaveAttribute('autocomplete', 'new-password')
    expect(passwortfelder()).toHaveLength(1)
  })

  it('Import-Assistenten → Cloud-Import: das Passwortfeld des Anbieters trägt new-password, das Textfeld bleibt ohne', async () => {
    render(<MemoryRouter future={ROUTER_FUTURE}><CloudImportWizard /></MemoryRouter>)
    // Der Typ kommt vom Anbieter (`credential_fields[].type`) — erst nach der Wahl im DOM.
    await screen.findByRole('option', { name: /Probe-Cloud/ })
    fireEvent.change(feldZu('Cloud-Provider', 'select'), { target: { value: 'probe' } })
    await screen.findByText(/Kennwort/, { selector: 'label' })
    const feld = feldZu(/Kennwort/)
    expect(feld).toHaveAttribute('type', 'password')
    expect(feld).toHaveAttribute('autocomplete', 'new-password')
    expect(feldZu(/Benutzer/)).not.toHaveAttribute('autocomplete')
    expect(passwortfelder()).toHaveLength(1)
  })

  it('Entsperr-Dialog «Einstellungen entsperren»: PIN-Feld trägt new-password wie jedes Passwortfeld', async () => {
    render(<SperreProvider><div /></SperreProvider>)
    // Vor dem Öffnen steht kein Passwortfeld im DOM (Modal rendert geschlossen nichts).
    expect(passwortfelder()).toHaveLength(0)
    await act(async () => { void entsperrungAnfordern() })
    const feld = await screen.findByPlaceholderText('PIN')
    expect(feld).toHaveAttribute('autocomplete', 'new-password')
    expect(passwortfelder()).toHaveLength(1)
  })
})

describe('MQTT-Broker-Verbindung — Verbindungszeile (N-849)', () => {
  it('«Verbunden mit …» nur bei lebender Verbindung, sonst «Nicht verbunden mit …» (Broker lehnt ab)', async () => {
    const status = vi.mocked(liveDashboardApi.getMqttStatus)
    status.mockResolvedValueOnce({
      verfuegbar: true, subscriber_aktiv: true, verbunden: false, broker: 'broker.lan:1883', empfangene_nachrichten: 0,
    })
    const { unmount } = render(<MqttBrokerForm />)
    expect(await screen.findByText('Nicht verbunden mit broker.lan:1883')).toBeInTheDocument()
    expect(screen.queryByText(/^Verbunden mit/)).toBeNull()
    unmount()

    // Gegenprobe: dieselbe Antwort mit lebender Verbindung.
    status.mockResolvedValueOnce({
      verfuegbar: true, subscriber_aktiv: true, verbunden: true, broker: 'broker.lan:1883', empfangene_nachrichten: 42,
    })
    render(<MqttBrokerForm />)
    expect(await screen.findByText('Verbunden mit broker.lan:1883 · 42 Nachrichten empfangen')).toBeInTheDocument()
    expect(screen.queryByText(/Nicht verbunden/)).toBeNull()
  })
})
