/**
 * Anlagen — geteilte Teile (Tabelle aller Anlagen + Anlegen/Bearbeiten/Löschen +
 * Export + Dokumente-Dialog).
 *
 * EINE Code-Wahrheit für IST (`pages/Anlagen.tsx`, dünner Komposer) und IA-V4
 * (Einstellungen-Katalog-Block „Anlage", `config/einstellungenKatalog.tsx`).
 * Gernot-Entscheid 2026-07-01: der Stammdaten→Anlage-Block ist – wie Strompreise –
 * eine Tabelle mit Bearbeiten-Modal (auch bei einer Anlage), statt eines inline
 * eingebetteten Voll-Formulars. Der Aufrufer wickelt: V3 = Seiten-Layout,
 * V4 = BlockShell-Block. Zahlen de-DE (`fmtZahl`).
 */
import { useEffect, useState } from 'react'
import { Plus, Edit, Trash2, Sun, MapPin, Download, FolderOpen } from 'lucide-react'
import { Button, Card, Modal, EmptyState, LoadingSpinner, Alert, DestructiveActionDialog } from '../components/ui'
import { Table, TableHead, TableBody, TableRow, TableHeader, TableCell } from '../components/ui'
import AnlageForm from '../components/forms/AnlageForm'
import DokumentationsDialog from '../components/DokumentationsDialog'
import { useAnlagen, useSelectedAnlage } from '../hooks'
import { useSprungParameter } from '../hooks/useSprungParameter'
import { SprungFeldKontext, feldSelektor, useAufFeldSpringen } from '../lib/sprungFeld'
import { fmtZahl } from '../lib'
import VollbackupHerunterladen from '../components/backup/VollbackupHerunterladen'
import type { Anlage, AnlageCreate } from '../types'

/** Aktions-Leiste einer Anlage — EINE Wahrheit für Tabellen-Zeile und Kachel. */
function AnlageAktionen({ anlage, onDokumente, onVollbackup, onEdit, onDelete }: {
  anlage: Anlage
  onDokumente: (a: Anlage) => void
  /** Vollbackup S6 (Frage 4): der frühere Export-Knopf öffnet «Vollbackup herunterladen» für diese Anlage. */
  onVollbackup: (a: Anlage) => void
  onEdit: (a: Anlage) => void
  onDelete: (a: Anlage) => void
}) {
  return (
    <div className="flex justify-end gap-2">
      <Button
        variant="ghost"
        size="sm"
        onClick={() => onDokumente(anlage)}
        title="Dokumente (Jahresbericht, Infothek, Anlagendokumentation, Finanzbericht, Monatsbericht)"
      >
        <FolderOpen className="h-4 w-4 text-orange-500" />
      </Button>
      <Button
        variant="ghost"
        size="sm"
        onClick={() => onVollbackup(anlage)}
        title="Vollbackup herunterladen"
      >
        <Download className="h-4 w-4 text-blue-500" />
      </Button>
      <Button variant="ghost" size="sm" onClick={() => onEdit(anlage)} title="Bearbeiten">
        <Edit className="h-4 w-4" />
      </Button>
      <Button variant="ghost" size="sm" onClick={() => onDelete(anlage)} title="Löschen">
        <Trash2 className="h-4 w-4 text-red-500" />
      </Button>
    </div>
  )
}

/** Sprung-Parameter des Anlage-Blocks (E4, W-5): das Feld der gewählten Anlage. */
const ANLAGE_SPRUNG = ['feld'] as const

/**
 * Voller Anlagen-Manager (Liste ALLER Anlagen). Wird von der IST-Seite (V3-Hülle)
 * und dem V4-Stammdaten-Block geteilt.
 */
export function AnlagenVerwaltung() {
  const { anlagen, loading, error, createAnlage, updateAnlage, deleteAnlage } = useAnlagen()
  const [showForm, setShowForm] = useState(false)
  const [editingAnlage, setEditingAnlage] = useState<Anlage | null>(null)
  const [deleteConfirm, setDeleteConfirm] = useState<Anlage | null>(null)
  const [dokumenteAnlage, setDokumenteAnlage] = useState<Anlage | null>(null)
  const [vollbackupAnlage, setVollbackupAnlage] = useState<Anlage | null>(null)
  // E4 (Daten-Checker «Sprung aufs Feld»): `?block=anlage&feld=<spalte>` öffnet die gewählte Anlage zum Bearbeiten und
  // springt auf das Feld. Eine Lesestelle; der Parameter verschwindet danach.
  const { selectedAnlageId } = useSelectedAnlage()
  const [sprung, sprungFertig] = useSprungParameter(ANLAGE_SPRUNG, !loading, 'anlage')
  useEffect(() => {
    if (!sprung?.feld) return
    const ziel = anlagen.find((a) => a.id === selectedAnlageId) ?? anlagen[0]
    if (ziel) setEditingAnlage(ziel)
    else sprungFertig()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sprung])
  const sprungSelektor = sprung?.feld ? feldSelektor(sprung.feld) : null
  useAufFeldSpringen(sprungSelektor, sprungFertig)

  const handleCreate = async (data: AnlageCreate) => {
    await createAnlage(data)
    setShowForm(false)
  }

  const handleUpdate = async (data: AnlageCreate) => {
    if (editingAnlage) {
      await updateAnlage(editingAnlage.id, data)
      setEditingAnlage(null)
    }
  }

  const handleDelete = async () => {
    if (deleteConfirm) {
      await deleteAnlage(deleteConfirm.id)
      setDeleteConfirm(null)
    }
  }

  if (loading) {
    return <LoadingSpinner text="Lade Anlagen..." />
  }

  // Nach Anlagen-Nr (id = laufende Nummer) aufsteigend (Gernot 2026-07-01).
  const anlagenSortiert = [...anlagen].sort((a, b) => a.id - b.id)

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-end">
        <Button onClick={() => setShowForm(true)}>
          <Plus className="h-5 w-5 mr-2" />
          Neue Anlage
        </Button>
      </div>

      {error && <Alert type="error">{error}</Alert>}

      {anlagen.length === 0 ? (
        <Card>
          <EmptyState
            icon={Sun}
            title="Keine Anlagen vorhanden"
            description="Lege deine erste PV-Anlage an, um mit der Datenerfassung zu beginnen."
            action={
              <Button onClick={() => setShowForm(true)}>
                Erste Anlage anlegen
              </Button>
            }
          />
        </Card>
      ) : (
        <>
        {/* Abnahme-Fund R14 (Gernot 2026-07-03): < lg Kachel-Darstellung statt
            gequetschter Tabelle (Muster wie Monats-Bilanz mobil). */}
        <div className="lg:hidden space-y-3">
          {anlagenSortiert.map((anlage) => (
            <Card key={anlage.id} padding="sm">
              <div className="flex items-center gap-2">
                <Sun className="h-5 w-5 text-energy-solar shrink-0" />
                <span className="font-medium text-gray-900 dark:text-white truncate">{anlage.anlagenname}</span>
                <span className="font-mono text-xs text-gray-500 dark:text-gray-400">Nr. {anlage.id}</span>
              </div>
              <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
                <div><span className="text-gray-500 dark:text-gray-400">Leistung</span><br /><span className="font-mono">{fmtZahl(anlage.leistung_kwp, 1)}</span> kWp</div>
                <div><span className="text-gray-500 dark:text-gray-400">Installation</span><br />{anlage.installationsdatum ? new Date(anlage.installationsdatum).toLocaleDateString('de-DE') : '—'}</div>
                <div className="col-span-2"><span className="text-gray-500 dark:text-gray-400">Standort</span><br />{anlage.standort_ort ? `${anlage.standort_plz ?? ''} ${anlage.standort_ort}`.trim() : '—'}</div>
              </div>
              <div className="mt-2 border-t border-gray-100 dark:border-gray-700 pt-1">
                <AnlageAktionen
                  anlage={anlage}
                  onDokumente={setDokumenteAnlage}
                  onVollbackup={setVollbackupAnlage}
                  onEdit={setEditingAnlage}
                  onDelete={setDeleteConfirm}
                />
              </div>
            </Card>
          ))}
        </div>
        <Card padding="none" className="overflow-hidden hidden lg:block">
          <Table>
            <TableHead>
              <TableRow>
                <TableHeader>Anlagen-Nr</TableHeader>
                <TableHeader>Name</TableHeader>
                <TableHeader>Leistung</TableHeader>
                <TableHeader>Standort</TableHeader>
                <TableHeader>Installation</TableHeader>
                <TableHeader className="text-right">Aktionen</TableHeader>
              </TableRow>
            </TableHead>
            <TableBody>
              {anlagenSortiert.map((anlage) => (
                <TableRow key={anlage.id}>
                  <TableCell>
                    {/* Anlagen-Nr = id (Nicht-Menge → kein fmtZahl). */}
                    <span className="font-mono text-gray-500 dark:text-gray-400">{anlage.id}</span>
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <Sun className="h-5 w-5 text-energy-solar" />
                      <span className="font-medium">{anlage.anlagenname}</span>
                    </div>
                  </TableCell>
                  <TableCell>
                    <span className="font-mono">{fmtZahl(anlage.leistung_kwp, 1)}</span> kWp
                  </TableCell>
                  <TableCell>
                    {anlage.standort_ort ? (
                      <div className="flex items-center gap-1 text-gray-500">
                        <MapPin className="h-4 w-4" />
                        {anlage.standort_plz} {anlage.standort_ort}
                      </div>
                    ) : (
                      <span className="text-gray-400 dark:text-gray-500">-</span>
                    )}
                  </TableCell>
                  <TableCell>
                    {anlage.installationsdatum
                      ? new Date(anlage.installationsdatum).toLocaleDateString('de-DE')
                      : <span className="text-gray-400 dark:text-gray-500">-</span>
                    }
                  </TableCell>
                  <TableCell className="text-right">
                    <AnlageAktionen
                      anlage={anlage}
                      onDokumente={setDokumenteAnlage}
                      onVollbackup={setVollbackupAnlage}
                      onEdit={setEditingAnlage}
                      onDelete={setDeleteConfirm}
                    />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
        </>
      )}

      {/* Create Modal */}
      <Modal
        isOpen={showForm}
        onClose={() => setShowForm(false)}
        title="Neue Anlage erstellen"
        size="lg"
      >
        <AnlageForm
          onSubmit={handleCreate}
          onCancel={() => setShowForm(false)}
        />
      </Modal>

      {/* Edit Modal */}
      <Modal
        isOpen={!!editingAnlage}
        onClose={() => setEditingAnlage(null)}
        title="Anlage bearbeiten"
        size="lg"
      >
        {editingAnlage && (
          <SprungFeldKontext.Provider value={sprungSelektor}>
          <AnlageForm
            anlage={editingAnlage}
            onSubmit={handleUpdate}
            onCancel={() => setEditingAnlage(null)}
          />
          </SprungFeldKontext.Provider>
        )}
      </Modal>

      {/* Delete Confirmation mit Backup-Angebot */}
      <DestructiveActionDialog
        isOpen={!!deleteConfirm}
        onClose={() => setDeleteConfirm(null)}
        onConfirm={handleDelete}
        title="Anlage löschen"
        itemLabel={<>Anlage „{deleteConfirm?.anlagenname}" wird unwiderruflich gelöscht.</>}
        warningMessage="Alle zugehörigen Monatsdaten, Investitionen, Strompreise, Datenquellen-Zuordnungen und Prognosen gehen verloren. Ist der MQTT-Export nach Home Assistant eingerichtet, verschwinden dort auch die Sensoren dieser Anlage."
        anlageId={deleteConfirm?.id}
        anlageName={deleteConfirm?.anlagenname || ''}
      />

      <Modal isOpen={!!vollbackupAnlage} onClose={() => setVollbackupAnlage(null)} title="Vollbackup herunterladen" size="md">
        {vollbackupAnlage && <VollbackupHerunterladen anlageId={vollbackupAnlage.id} anlagenname={vollbackupAnlage.anlagenname} nurDieseAnlage />}
      </Modal>

      {/* Dokumente-Dialog (Phase 4 Beta) */}
      <DokumentationsDialog
        anlage={dokumenteAnlage}
        onClose={() => setDokumenteAnlage(null)}
      />
    </div>
  )
}
