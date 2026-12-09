/**
 * WelcomeStep - Willkommens-Bildschirm des Setup-Wizards
 *
 * Vollbackup S6 (Entscheide Gernot 8.12.2026): «Aus Vollbackup wiederherstellen» (nur das Ganze, auch ein Vollbackup aller
 * Anlagen) statt des entfallenen JSON-Imports; der Schritt spricht «du» wie der Rest von eedc und wie die Sätze im Dialog.
 * Nach dem Zurückspielen startet eedc neu und lädt *Einstellungen → System → Backup* mit dem Ergebnis. Ist es nicht gelungen
 * (zurückgezogen, verfallen, gescheitert …), hat die Installation weiter keine Anlage und zeigt wieder diesen Schritt — dann steht
 * der Satz des Backends (`GET /api/vollbackup/ergebnis`) über «Aus Vollbackup wiederherstellen» (K4, CV1 9.12.2026), und der
 * gemerkte Auftrag ist verbraucht (die Backup-Seite zeigt ihn später nicht noch einmal als Dialog).
 */

import { useEffect, useState } from 'react'
import { Sun, TrendingUp, PiggyBank, BarChart3, ArrowRight, Play, Upload } from 'lucide-react'
import { Button } from '../../ui'
import WiederherstellenDialog from '../../backup/WiederherstellenDialog'
import { ErgebnisHinweis } from '../../backup/VollbackupErgebnis'
import { nimmAuftrag } from '../../backup/ergebnisNachStart'
import { vollbackupApi, type ErgebnisAntwort } from '../../../api/vollbackup'

interface WelcomeStepProps {
  onNext: () => void
  onLoadDemo?: () => Promise<void>
}

export default function WelcomeStep({ onNext, onLoadDemo }: WelcomeStepProps) {
  const [demoLoading, setDemoLoading] = useState(false)
  const [demoError, setDemoError] = useState<string | null>(null)
  const [wiederherstellen, setWiederherstellen] = useState(false)
  const [letztes, setLetztes] = useState<NonNullable<ErgebnisAntwort['ergebnis']> | null>(null)

  useEffect(() => {
    nimmAuftrag()
    vollbackupApi.ergebnis()
      .then((e) => setLetztes(e.ergebnis && e.ergebnis.zustand !== 'uebernommen' ? e.ergebnis : null))
      .catch(() => setLetztes(null))
  }, [])

  const handleLoadDemo = async () => {
    if (!onLoadDemo) return
    setDemoLoading(true)
    setDemoError(null)
    try {
      await onLoadDemo()
    } catch (e) {
      setDemoError(e instanceof Error ? e.message : 'Fehler beim Laden der Demo-Daten')
      setDemoLoading(false)
    }
  }

  return (
    <div className="p-5 sm:p-8 md:p-12">
      {/* Hero */}
      <div className="text-center mb-6 sm:mb-10 md:mb-12">
        <div className="inline-flex items-center justify-center w-14 h-14 sm:w-20 sm:h-20 bg-gradient-to-br from-amber-400 to-orange-500 rounded-2xl shadow-xl mb-3 sm:mb-6">
          <Sun className="w-7 h-7 sm:w-10 sm:h-10 text-white" />
        </div>
        <h1 className="text-2xl sm:text-3xl md:text-4xl font-bold text-gray-900 dark:text-white mb-2 sm:mb-4">
          Willkommen bei eedc
        </h1>
        <p className="text-sm sm:text-base md:text-lg text-gray-600 dark:text-gray-300 max-w-2xl mx-auto">
          Dein persönliches Energie Effizienz Data Center für die Analyse
          und Optimierung deiner PV-Anlage.
        </p>
      </div>

      {/* Features */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 sm:gap-6 mb-6 sm:mb-10 md:mb-12">
        <FeatureCard
          icon={<BarChart3 className="w-6 h-6" />}
          title="Auswertungen"
          description="Detaillierte Analysen zu Erzeugung, Verbrauch und Autarkie"
        />
        <FeatureCard
          icon={<PiggyBank className="w-6 h-6" />}
          title="Wirtschaftlichkeit"
          description="ROI-Berechnungen für alle deine Energie-Investitionen"
        />
        <FeatureCard
          icon={<TrendingUp className="w-6 h-6" />}
          title="Prognosen"
          description="Wetterbasierte Vorhersagen und PVGIS-Vergleiche"
        />
      </div>

      {/* Was wird eingerichtet */}
      <div className="bg-gray-50 dark:bg-gray-700/50 rounded-xl p-4 sm:p-6 mb-6 sm:mb-8">
        <h2 className="text-base sm:text-lg font-semibold text-gray-900 dark:text-white mb-3 sm:mb-4">
          In wenigen Schritten eingerichtet:
        </h2>
        <ul className="space-y-2 sm:space-y-3">
          <SetupItem number={1} text="PV-Anlage mit Leistung und Standort anlegen" />
          <SetupItem number={2} text="Stromtarif konfigurieren (mit Vorschlägen)" />
          <SetupItem number={3} text="Wechselrichter und PV-Module erfassen" />
          <SetupItem number={4} text="Optional: Speicher, Wärmepumpe, E-Auto hinzufügen" />
        </ul>
      </div>

      {/* CTA */}
      <div className="text-center space-y-3 sm:space-y-4">
        <Button variant="amber" size="lg" onClick={onNext}>
          Einrichtung starten
          <ArrowRight className="w-5 h-5 ml-2" />
        </Button>
        <p className="text-sm text-gray-500 dark:text-gray-400">
          Die Einrichtung dauert etwa 2-3 Minuten
        </p>

        {/* Vollbackup wiederherstellen (nur das Ganze) */}
        <div className="pt-6 border-t border-gray-200 dark:border-gray-700 mt-6">
          <p className="text-sm text-gray-600 dark:text-gray-400 mb-3">
            Hast du ein Vollbackup von eedc? Stelle deine Anlagen daraus wieder her:
          </p>
          {letztes && <div className="mb-3 text-left max-w-2xl mx-auto"><ErgebnisHinweis ergebnis={letztes} mitZeit /></div>}
          <Button variant="secondary" onClick={() => setWiederherstellen(true)}>
            <Upload className="w-4 h-4 mr-2 max-sm:hidden" />
            Aus Vollbackup wiederherstellen
          </Button>
          <p className="mt-2 text-xs text-gray-400 dark:text-gray-500">
            Spielt Anlagen, Geräte, Monats-, Tages- und Stundenwerte, Infothek und Einstellungen aus der Vollbackup-Datei (.zip)
            zurück — auch ein Vollbackup aller Anlagen.
          </p>
          <WiederherstellenDialog isOpen={wiederherstellen} onClose={() => setWiederherstellen(false)} nurGanzes />
        </div>

        {/* Demo-Daten Option */}
        {onLoadDemo && (
          <div className="pt-4">
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-3">
              Oder erkunde die App mit vorbereiteten Demo-Daten:
            </p>
            <Button variant="secondary" onClick={handleLoadDemo} loading={demoLoading}>
              {demoLoading ? (
                'Demo wird geladen...'
              ) : (
                <>
                  <Play className="w-4 h-4 mr-2 max-sm:hidden" />
                  Demo-Anlage laden
                </>
              )}
            </Button>
            {demoError && (
              <p className="mt-2 text-sm text-red-500">{demoError}</p>
            )}
            <p className="mt-2 text-xs text-gray-400 dark:text-gray-500">
              Enthält 24 Monate Beispieldaten, Wechselrichter, PV-Module, Speicher, Wärmepumpe u.v.m.
            </p>
          </div>
        )}
      </div>
    </div>
  )
}

function FeatureCard({
  icon,
  title,
  description,
}: {
  icon: React.ReactNode
  title: string
  description: string
}) {
  return (
    <div className="bg-gray-50 dark:bg-gray-700/50 rounded-xl p-4 sm:p-6 text-center">
      <div className="inline-flex items-center justify-center w-10 h-10 sm:w-12 sm:h-12 bg-amber-100 dark:bg-amber-900/30 text-amber-600 dark:text-amber-400 rounded-xl mb-2 sm:mb-4">
        {icon}
      </div>
      <h3 className="font-semibold text-gray-900 dark:text-white mb-2">
        {title}
      </h3>
      <p className="text-sm text-gray-600 dark:text-gray-400">
        {description}
      </p>
    </div>
  )
}

function SetupItem({ number, text }: { number: number; text: string }) {
  return (
    <li className="flex items-center gap-3">
      <span className="flex-shrink-0 w-6 h-6 bg-amber-500 text-white text-sm font-medium rounded-full flex items-center justify-center">
        {number}
      </span>
      <span className="text-gray-700 dark:text-gray-300">{text}</span>
    </li>
  )
}
