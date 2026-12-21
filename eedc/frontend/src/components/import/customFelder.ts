import type { SelectItem } from '../ui/Select'
import type { AnalyzeResult } from '../../api/customImport'

/**
 * Zielfeld-Optionen für die Spalten-Zuordnung im CustomImportWizard (Schritt 2).
 * Ausgelagert aus dem Wizard, damit die große statische Optgroup-Liste den
 * Wizard-Shell nicht aufbläht und der SoT-`Select` sie direkt konsumieren kann.
 *
 * „Jahr"/„Monat" werden deaktiviert, sobald sie in einer anderen Spalte belegt
 * sind (nur einmal zuweisbar); die dynamischen Investitions-Felder kommen aus
 * `analysis.investitions_felder`, gruppiert nach Investitionstyp.
 */

const INV_GROUP_LABELS: Record<string, string> = {
  inv_pv: 'PV-Module (einzeln)',
  inv_speicher: 'Speicher (einzeln)',
  inv_eauto: 'E-Autos (einzeln)',
  inv_wallbox: 'Wallboxen (einzeln)',
  inv_wp: 'Wärmepumpen (einzeln)',
  inv_bkw: 'Balkonkraftwerke (einzeln)',
  inv_sonstiges: 'Sonstiges (einzeln)',
}

/**
 * Erklärtext zum gewählten Zielfeld — oder `null`, wenn es keinen gibt.
 *
 * Er kommt aus dem Felddefinitions-SoT (`field_definitions.INVESTITION_FELDER`)
 * und sagt bei den Energiefeldern, ob eine **elektrische** oder eine
 * **thermische** Größe erwartet wird. Bis 01.09.2026 endete er am Backend: die
 * Zuordnungs-Option wurde nur aus Label und Einheit gebaut, und die Fläche zeigte
 * dem Anwender nirgends, welche Größe hinter dem Feld steht.
 *
 * Nur die **dynamischen Investitionsfelder** führen einen Hinweis; die statischen
 * Anlagenfelder oben (Einspeisung, Netzbezug …) benennen ihre Größe im Label
 * selbst und bekommen bewusst keinen erfundenen dazu.
 */
export function zielfeldHinweis(
  analysis: AnalyzeResult,
  zielfeld: string,
): string | null {
  if (!zielfeld) return null
  const treffer = (analysis.investitions_felder ?? []).find((f) => f.id === zielfeld)
  return treffer?.hinweis ?? null
}

export function mappingZielOptionen(
  analysis: AnalyzeResult,
  mappings: Record<string, string>,
  currentMapping: string,
): SelectItem[] {
  const jahrBelegt = Object.values(mappings).includes('jahr') && currentMapping !== 'jahr'
  const monatBelegt = Object.values(mappings).includes('monat') && currentMapping !== 'monat'

  const items: SelectItem[] = [
    {
      label: 'Zeit',
      options: [
        { value: 'jahr', label: 'Jahr', disabled: jahrBelegt },
        { value: 'monat', label: 'Monat', disabled: monatBelegt },
      ],
    },
    {
      label: 'Energie (Anlage gesamt)',
      options: [
        { value: 'pv_erzeugung_kwh', label: 'PV-Erzeugung gesamt (kWh)' },
        { value: 'einspeisung_kwh', label: 'Einspeisung (kWh)' },
        { value: 'netzbezug_kwh', label: 'Netzbezug (kWh)' },
        { value: 'eigenverbrauch_kwh', label: 'Eigenverbrauch (kWh)' },
      ],
    },
    {
      label: 'Batterie (Anlage gesamt)',
      options: [
        { value: 'batterie_ladung_kwh', label: 'Batterie Ladung gesamt (kWh)' },
        { value: 'batterie_entladung_kwh', label: 'Batterie Entladung gesamt (kWh)' },
      ],
    },
    {
      label: 'Wallbox / E-Auto (Anlage gesamt)',
      options: [
        { value: 'wallbox_ladung_kwh', label: 'Wallbox Ladung (kWh)' },
        { value: 'wallbox_ladung_pv_kwh', label: 'Wallbox PV-Ladung (kWh)' },
        { value: 'wallbox_ladevorgaenge', label: 'Wallbox Ladevorgänge' },
        { value: 'eauto_km_gefahren', label: 'E-Auto Gefahrene km' },
      ],
    },
  ]

  const invFelder = analysis.investitions_felder ?? []
  if (invFelder.length > 0) {
    const groups: Record<string, typeof invFelder> = {}
    for (const f of invFelder) {
      if (!groups[f.group]) groups[f.group] = []
      groups[f.group].push(f)
    }
    for (const [group, felder] of Object.entries(groups)) {
      items.push({
        label: INV_GROUP_LABELS[group] ?? group,
        options: felder.map((f) => ({ value: f.id, label: f.label })),
      })
    }
  }

  return items
}

/**
 * Eine gespeicherte Vorlage auf die gewählte Anlage zuschneiden (N-705).
 *
 * Vorlagen sind global (ohne Anlagen-Bezug), und das Löschen einer Investition räumt
 * sie nicht auf. Bis N-883 vergab SQLite freie IDs neu; seitdem kommt eine Nummer nicht
 * wieder (`core/nummernvergabe.py`), eine Zuordnung kann aber weiter auf eine gelöschte
 * oder eine andere Anlage zeigen. Eine `inv:<id>:<feld>`-Zuordnung,
 * die diese Anlage nicht anbietet (`analysis.investitions_felder`), zeigte die
 * Auswahl als „– Ignorieren –" an, blieb aber im Zustand — und der Import schrieb
 * damit in eine fremde Anlage. Jetzt fällt sie beim Laden heraus, und der Wizard
 * nennt die betroffenen Spalten. Der Import prüft dieselbe Regel noch einmal.
 */
export function vorlageFuerAnlage(
  mappings: Record<string, string>,
  analysis: AnalyzeResult,
): { mappings: Record<string, string>; entfernt: string[] } {
  const angeboten = new Set((analysis.investitions_felder ?? []).map((f) => f.id))
  const behalten: Record<string, string> = {}
  const entfernt: string[] = []
  for (const [spalte, feld] of Object.entries(mappings)) {
    if (feld.startsWith('inv:') && !angeboten.has(feld)) {
      entfernt.push(spalte)
      continue
    }
    behalten[spalte] = feld
  }
  return { mappings: behalten, entfernt }
}
