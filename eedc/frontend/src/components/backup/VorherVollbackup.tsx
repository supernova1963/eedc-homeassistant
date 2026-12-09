/**
 * «Vorher Vollbackup herunterladen» (Vollbackup S6, Frage 7) — neben einem Schritt, den nur ein Vollbackup von vorher
 * zurückholt («Daten vor der Änderung löschen», Werkbank «Werte … verwerfen»). Klappt die Komponente «Vollbackup
 * herunterladen» für die gewählte Anlage auf; ändert am Schritt selbst nichts.
 */
import { useState } from 'react'
import { Download } from 'lucide-react'
import { Button } from '../ui'
import { useSelectedAnlage } from '../../hooks'
import VollbackupHerunterladen from './VollbackupHerunterladen'

export const KNOPF_VORHER = 'Vorher Vollbackup herunterladen'

export default function VorherVollbackup({ anlageId }: { anlageId?: number }) {
  const { selectedAnlageId } = useSelectedAnlage()
  const [offen, setOffen] = useState(false)
  const id = anlageId ?? selectedAnlageId
  if (id == null) return null
  return (
    <div className="space-y-2" data-vorher-vollbackup>
      {!offen && (
        <Button type="button" size="sm" variant="secondary" onClick={() => setOffen(true)}>
          <Download className="h-4 w-4 mr-2" />{KNOPF_VORHER}
        </Button>
      )}
      {offen && <VollbackupHerunterladen anlageId={id} nurDieseAnlage />}
    </div>
  )
}
