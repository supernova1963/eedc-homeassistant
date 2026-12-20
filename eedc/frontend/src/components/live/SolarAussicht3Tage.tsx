/**
 * SolarAussicht3Tage — 3-Tage-Solar-Vorschau (Heute/Morgen/Übermorgen) mit
 * VM/NM-Split + Verbrauchsprognose-Zeile unter „Heute".
 *
 * Aus `pages/LiveDashboard.tsx` extrahiert (IA-V4 A.3) — EINE Code-Wahrheit für
 * IST-Live + `v4/CockpitLiveV4`. Reine Darstellung; `heutePvKwh` (IST-PV heute)
 * fließt in den „verbleibend/übertroffen"-Vergleich der Heute-Zeile ein — ist er
 * `null` (Erzeugung unbekannt), entfällt die Vergleichszeile ganz, statt 0
 * anzunehmen.
 *
 * «App: Prognose-Seiten», Stufe C4, O-9: die Kachel trägt dieselben Felder wie der Kopf «Heute» (Cockpit → Aussicht) —
 * die Spanne der Quelle der Seite (`spanne_heute` an «Heute», `spanne_morgen` an «Morgen», nur wenn sie von derselben
 * Quelle ist wie die Zahl daneben) und den Lage-Satz (`lage_satz`), im selben Wortlaut (`aussicht/aussichtHeuteTexte.ts`,
 * Beschriftung der Spanne nach «Weg 1»: was gemessen ist, keine Zusage für den Tag). Die übrigen Zeilen und Tooltips
 * bleiben; der Titel nennt NoxCast wie SFML und Solcast.
 *
 * Entschlackt (Gernot 11.12.2026: «das zugetextete Feld … Kann man das nicht über Tooltipps … lösen?»): die Zeile
 * «Heute» zeigt sichtbar nur die Zahl mit VM/NM und darunter das Lage-Wort («Wie vorhergesagt»). Prognose vom Morgen,
 * verbleibend mit Abweichung, Spanne, Nachführung des Rests und der Lage-Satz mit seinem Bezug stehen Wort für Wort im
 * einen Tooltip an «Heute ⓘ» (`SimpleTooltip ausfuehrlich`, am Telefon per Antippen), je Angabe mit ihrer Erklärung.
 */
import { Info } from 'lucide-react'
import type { LiveWetterResponse } from '../../api/liveDashboard'
import type { SolarPrognoseTag } from '../../api/wetter'
import { SimpleTooltip } from '../ui/FormelTooltip'
import { fmtZahl, DATENROLLE, PROGNOSE_QUELLEN_NAME, pvErtragKwh, pvVormittagKwh, pvNachmittagKwh, verbrauchsprofilBasis } from '../../lib'
import type { SpanneTag } from '../../api/aussichten'
import { LAGE_ERKLAERUNG, lageBezug, lageText, prognoseHeuteErklaerung, spanneErklaerung, spanneKurz } from '../aussicht/aussichtHeuteTexte'

/** Eine Angabe im Tooltip an «Heute»: die Zeile, wie sie vorher sichtbar stand, und ihre Erklärung darunter. */
interface HeuteAngabe { id: string; zeile: string; erklaerung: string; farbe?: string }

/** Der eine, gegliederte Tooltip an «Heute» — keine Zahl wird hier gerechnet, nur gesetzt. */
function HeuteTipp({ angaben }: { angaben: HeuteAngabe[] }) {
  return (
    <div className="space-y-2 py-1 font-normal text-left" data-testid="aussicht-heute-tipp">
      {angaben.map(a => (
        <div key={a.id}>
          <div className={`font-semibold ${a.farbe ?? ''}`} data-testid={a.id}>{a.zeile}</div>
          <div className="text-gray-300 whitespace-pre-line">{a.erklaerung}</div>
        </div>
      ))}
    </div>
  )
}

/** «Spanne a–b kWh» unter einer Tageszahl, mit der Erklärung nach «Weg 1» im Tooltip. */
function SpanneZeile({ s, tag }: { s: SpanneTag; tag: 'heute' | 'morgen' }) {
  return (
    <SimpleTooltip text={spanneErklaerung(s, null, tag)}>
      <span className="text-[10px] text-gray-500 dark:text-gray-400 cursor-help" data-testid={`aussicht-spanne-${tag}`}>
        Spanne {spanneKurz(s)}
      </span>
    </SimpleTooltip>
  )
}

export default function SolarAussicht3Tage({ prognose3Tage, wetter, heutePvKwh }: {
  prognose3Tage: SolarPrognoseTag[]
  wetter: LiveWetterResponse | null
  heutePvKwh: number | null
}) {
  if (!prognose3Tage || prognose3Tage.length === 0) return null
  // „Heute" folgt der gewählten Prognosequelle (`wetter.pv_prognose_kwh` —
  // Solcast/SFML/eedc); Morgen/Übermorgen kommen immer aus der Solar-Prognose
  // und zeigen dort seit v4.0.1 den eedc-korrigierten Wert (Fallback: OpenMeteo
  // roh). Der Tooltip sagt beides, damit Zahl und Beschriftung zusammenpassen.
  const heuteQuelle = wetter?.prognose_quelle === 'solcast' ? `${PROGNOSE_QUELLEN_NAME.solcast}-Prognose (pur)`
    : wetter?.prognose_quelle === 'sfml' ? `${PROGNOSE_QUELLEN_NAME.sfml} (pur)`
    : wetter?.prognose_quelle === 'noxcast' ? `${PROGNOSE_QUELLEN_NAME.noxcast} (pur, aus Home Assistant)`
    : 'eedc-Prognose (Open-Meteo + Korrektur)'
  const folgetageKanon = prognose3Tage.slice(1).some(t => t.eedc_kwh != null)
    ? 'eedc-Prognose (Open-Meteo + Korrektur)'
    : 'Open-Meteo (ohne Korrektur)'
  // ⭐ 2026-08-30: EINE Quelle für alle Zahlen dieses Blocks (Entscheid Gernot).
  // Vorher folgte nur die Kopfzahl von „Heute" der gewählten Quelle; Rest,
  // VM/NM und die Folgetage kamen immer aus dem eedc-Kanon. Drei Zahlen aus
  // zwei Rechenwegen addierten sich nicht — gemeldet von Burkard (#401) und
  // rapahl (PN 91821). `quelleTage[i]` trägt die Zahl der gewählten Quelle für
  // Tag i, oder `rueckfall: 'eedc'`, wenn sie so weit nicht reicht.
  const quelleTage = wetter?.prognose_quelle_tage ?? null
  const qTag = (i: number) => quelleTage?.[i] ?? null
  // N-689: Trägt die Antwort für einen Folgetag KEINE Zahl der gewählten Quelle
  // (Feld fehlt — bis 11.10.2026 strich das Antwortmodell der Route es immer),
  // steht dort der Kanon. Dann sagt es der Vermerk, statt still eine eedc-Zahl
  // unter der Quellen-Überschrift zu zeigen. Trägt sie den Tag, entscheidet
  // allein dessen `rueckfall`.
  const fremdeQuelle = wetter?.prognose_quelle != null && wetter.prognose_quelle !== 'eedc'
  const rueckfallEedc = (i: number) => {
    const q = qTag(i)
    return q ? q.rueckfall === 'eedc' : fremdeQuelle && i > 0
  }
  // N-695: dieselbe Regel je Teilwert. Hat die gewählte Quelle für einen Tag
  // kein Stundenprofil (Solcast liefert im Live-Pfad nur heute stündlich, SFML
  // ohne `forecast`-Attribut an keinem Tag), stehen VM/NM aus dem eedc-Kanon
  // neben ihrer Tageszahl — und addieren sich nicht zu ihr (#401). Dann steht
  // „eedc" an den Teilwerten. Trägt schon der Tag den Vermerk, gilt er für die
  // ganze Zeile.
  const vmNmEedc = (i: number) => {
    const q = qTag(i)
    const teilwertEedc = q ? q.vm_nm_rueckfall === 'eedc' : fremdeQuelle
    return teilwertEedc && !rueckfallEedc(i)
  }
  // O-9: die Spanne steht nur an einer Zahl derselben Quelle — «Heute» zeigt die gewählte Quelle, «Morgen» die Quelle
  // oder (Rückfall) die eedc-Prognose bzw. Open-Meteo ohne Korrektur.
  const zahlQuelle = (i: number, tag: SolarPrognoseTag): string => {
    const q = qTag(i)
    if (i === 0) return wetter?.prognose_quelle ?? 'eedc'
    if (q && q.rueckfall == null) return wetter?.prognose_quelle ?? 'eedc'
    return tag.eedc_kwh != null ? 'eedc' : 'openmeteo'
  }
  const spanneAn = (i: number, tag: SolarPrognoseTag): SpanneTag | null => {
    const s = i === 0 ? wetter?.spanne_heute : i === 1 ? wetter?.spanne_morgen : null
    return s && s.quelle === zahlQuelle(i, tag) ? s : null
  }
  const lage = wetter?.lage_satz ?? null
  const lageSatz = lageText(lage)
  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">
        Solar-Aussicht{wetter?.prognose_quelle && wetter.prognose_quelle !== 'eedc' && ` (${PROGNOSE_QUELLEN_NAME[wetter.prognose_quelle] ?? wetter.prognose_quelle})`} <SimpleTooltip text={`Zahlen aus der gewählten Quelle: ${heuteQuelle}. Wo sie einen Tag nicht abdeckt, steht „eedc" am Tag; liefert sie für einen Tag keinen Stundenverlauf, kommt die VM/NM-Aufteilung aus der eedc-Prognose und „eedc" steht an VM/NM — die Teile addieren sich dann nicht zur Tageszahl (eedc-Werte: ${folgetageKanon}). „Heute" zeigt den nachgeführten Wert — bisher gemessen plus erwarteter Rest; die Tagesprognose steht im Tooltip an „Heute". VM/NM = Split an Solar Noon.`}><Info className="inline w-3 h-3 text-gray-400 dark:text-gray-500 opacity-50 cursor-help" /></SimpleTooltip>
      </h3>
      {/* N-690 (P4): die eedc-Werte von heute stammen aus einem unvollständigen
          Wetterabruf — der Satz kommt vom Backend, die Zahl bleibt stehen. Bei
          einer Fremdquelle steht hier keine eedc-Zahl für heute (die Kurve im
          Wetter-Widget sagt es dort). */}
      {wetter?.pv_prognose_hinweis && !fremdeQuelle && (
        <p className="text-[10px] text-amber-500 dark:text-amber-400 mb-1">
          {wetter.pv_prognose_hinweis}
        </p>
      )}
      {prognose3Tage.some(t => pvVormittagKwh(t) != null) && (
        <div className="grid grid-cols-[auto_1fr_7rem] px-3 mb-0.5">
          <span />
          <span />
          <span className="text-[10px] text-right">
            <span className="text-amber-500">VM</span>
            <span className="text-gray-400 dark:text-gray-500 mx-0.5">/</span>
            <span className="text-amber-400">NM</span>
          </span>
        </div>
      )}
      <div className="space-y-1.5">
        {prognose3Tage.map((tag, i) => {
          const label = i === 0 ? 'Heute' : i === 1 ? 'Morgen' : 'Übermorgen'
          const q = qTag(i)
          // Die ursprüngliche Tagesprognose der gewählten Quelle — sie bleibt
          // erhalten, sie wandert nur aus der Kopfzeile nach unten.
          const ursprungKwh = i === 0 ? (wetter?.pv_prognose_kwh ?? null) : null
          // ⭐ Kopfzahl von „Heute" ist der NACHGEFÜHRTE Wert (IST bisher +
          // Rest), nicht mehr die Tagesprognose. Damit addieren sich die drei
          // Zahlen des Blocks wieder sichtbar: gemessen + erwartet = Kopfzahl.
          // N-835: die Kopfzahl beginnt an der letzten gemessenen Stunde, nicht an
          // der Uhr — bis die Messung die Uhr einholt, liegt die Prognose der noch
          // nicht gemessenen Stunden zwischen «bisher» und «verbl.».
          // Vorher stand oben eine Zahl, die mit den beiden darunter nichts zu
          // tun hatte — Rainers Tag stand auf „17,6", während 23,5 kWh erzeugt
          // waren und 1,7 noch kommen sollten.
          //
          // ⚠ `heutePvKwh != null` ist Bedingung, aus demselben Grund wie unten
          // bei `abweichungProzent`: ohne bekannte Erzeugung zählt die Kopfzahl
          // nichts Gemessenes (der Kanon liefert `ist_bisher` seit Etappe 1,
          // Lauf 9 als null, vorher als 0,0) — sie sähe je nach Stand nach einem
          // Einbruch aus, obwohl nur die Messung fehlt. Dann bleibt die
          // Tagesprognose oben stehen.
          const nachgefuehrtKwh = i === 0 && heutePvKwh != null
            ? wetter?.pv_prognose_heute_rollend_kwh ?? null
            : null
          const kopfKwh = nachgefuehrtKwh
            ?? (i === 0 ? (wetter?.pv_prognose_kwh ?? pvErtragKwh(tag))
                        : (q && q.rueckfall == null ? q.kwh : pvErtragKwh(tag)))
          // VM/NM aus derselben Quelle wie die Zahl darüber. Liefert die
          // gewählte Quelle kein Stundenprofil für diesen Tag, gilt der Kanon —
          // mit Vermerk (`vmNmEedc`, N-695).
          const vmKwh = q?.vm_kwh ?? pvVormittagKwh(tag)
          const nmKwh = q?.nm_kwh ?? pvNachmittagKwh(tag)
          const hasVmNm = vmKwh != null
          const isProminent = i < 3
          const verbrPrognKwh = i === 0 && wetter?.verbrauchsprofil?.length
            ? wetter.verbrauchsprofil.reduce((s, v) => s + v.verbrauch_kw, 0)
            : null
          // Wortlaut-SoT `lib/verbrauchsprofilHerkunft` — dieselbe Grundlage steht in
          // der Legende des Wetter-Widgets. Sie nennt seit N-48 auch die gemessene
          // Abdeckung: „N Tage" allein las sich wie die Güte des Profils.
          const verbrBasis = verbrauchsprofilBasis(
            wetter?.profil_typ, wetter?.profil_tage, wetter?.profil_slots,
          )
          const verbrTooltip = verbrBasis
            ? `Individuelles Profil (${verbrBasis}) — Haus + Batterie + WP + Wallbox + Sonstige`
            : 'BDEW H0 Standardlastprofil — Haus + Batterie + WP + Wallbox + Sonstige'
          // ⭐ „verbleibend" ist seit 2026-08-23 der GEMESSENE Rest, nicht mehr
          // die Differenz (rapahl-PN). Vorher stand hier
          // `pv_prognose_kwh − heutePvKwh` — eine Differenz, deren Minuend die
          // vergangenen Stunden als *Vorhersage* enthält. Läuft der Tag besser
          // als vorhergesagt, schrumpft die Restmenge dadurch, obwohl die Sonne
          // unverändert weiterscheint: An Rainers Beispiel standen 5,9 kWh
          // „verbleibend", während die Restprognose 12,0 kWh sagte.
          // Der Prognosen-Vergleich hat genau dieses Verfahren mit #296 abgelegt
          // („nicht mehr Tagesprognose − IST"); dieser Block hatte den Fix nie
          // bekommen. Jetzt liefert die Route den Rest selbst
          // (`pv_prognose_rest_kwh` = Σ Slots ab jetzt, laufende Stunde
          // anteilig) — dieselbe Größe, die `sonnenstunden_rest` daneben schon
          // immer war.
          //
          // Nach Sonnenuntergang gibt es keinen Rest mehr — dann steht dort
          // nichts (nicht 0: „der Tag ist durch" ist keine Restmenge).
          const nachSonnenuntergang = wetter?.sunset ? (() => {
            const now = new Date()
            const [h, m] = wetter.sunset!.split(':').map(Number)
            return now.getHours() * 60 + now.getMinutes() >= h * 60 + m
          })() : false
          const verbleibenKwh = i === 0 && !nachSonnenuntergang
            ? wetter?.pv_prognose_rest_kwh ?? null
            : null
          // Päckchen CC: der Rest folgt dem gemessenen Vormittag (Nachführ-Faktor) — ein Satz, sobald er den Rest um
          // mindestens 5 % verschiebt (das Backend liefert die Prozentzahl nur dann).
          const nachfuehrProzent = verbleibenKwh != null && verbleibenKwh > 0
            ? wetter?.pv_prognose_nachfuehr_prozent ?? null
            : null
          // Rainers zweiter Punkt: „Mit dem realen Restwert könnte auch gleich
          // eine %-tuale Abweichung des Tages angezeigt werden." Genau das —
          // der nachgeführte Tageswert (IST bis zur Messgrenze + Prognose danach) gegen die
          // Tagesprognose. Erst ab 5 % sichtbar: darunter ist es Rauschen, und
          // eine Prognose, die auf 2 % genau wäre, gibt es nicht.
          //
          // ⚠ `heutePvKwh` bleibt Bedingung — hier und NUR hier. Es ist kein
          // Rechenwert mehr, sondern das Signal „eedc kennt die heutige
          // Erzeugung". Ist sie unbekannt, trägt der nachgeführte Tageswert
          // nichts Gemessenes (bis Etappe 1, Lauf 9 lieferte der Kanon `ist_bisher`
          // dann als 0,0, seitdem als null) — die Abweichung läse sich als
          // Einbruch, obwohl nur die Messung fehlt. Das ist die Klasse aus
          // Forum #22 (Algie, 2026-07-28), eine Ebene weiter: unbekannt ist
          // nicht null. Der Rest oben braucht die Bedingung NICHT — er ist
          // reine Prognose und von der IST-Kenntnis unabhängig.
          const abweichungProzent = i === 0
            && heutePvKwh != null
            && wetter?.pv_prognose_heute_rollend_kwh != null
            && wetter?.pv_prognose_kwh != null
            && wetter.pv_prognose_kwh > 0
            ? (() => {
                const p = Math.round(
                  (wetter.pv_prognose_heute_rollend_kwh! - wetter.pv_prognose_kwh!)
                  / wetter.pv_prognose_kwh! * 100,
                )
                return Math.abs(p) >= 5 ? p : null
              })()
            : null
          // Entschlackt (11.12.2026): was bisher unter der Zahl von «Heute» stand, steht mit denselben Bedingungen, Zeilen
          // und Erklärungen (vorher `title`/Tooltip der Zeile) im einen Tooltip an «Heute ⓘ».
          const spanne = spanneAn(i, tag)
          const angaben: HeuteAngabe[] = i !== 0 ? [] : [
            ...(ursprungKwh != null && kopfKwh != null && Math.abs(ursprungKwh - kopfKwh) >= 0.1 ? [{
              id: 'aussicht-prognose-heute',
              zeile: `Prognose ${fmtZahl(ursprungKwh, 1)} kWh`,
              // C5 (Lesedurchgang Punkt 3): was der Wert ist, je Quelle (eedc folgt jedem Wetterabruf, NoxCast schreibt um
              // 06:00 fest) — nach einem Rückfall die eedc-Prognose.
              erklaerung: prognoseHeuteErklaerung(rueckfallEedc(0) ? 'eedc' : (wetter?.prognose_quelle ?? 'eedc')),
            }] : []),
            ...((verbleibenKwh != null && verbleibenKwh > 0) || abweichungProzent != null ? [{
              id: 'aussicht-verbleibend',
              // Farbe wie vorher an der Zeile (Tag besser/schlechter als die Prognose), auf dem dunklen Tooltip die helle Stufe.
              farbe: (abweichungProzent ?? 0) >= 0 ? 'text-lime-400' : 'text-amber-400',
              // N-324 (rapahl, PN 91547): der Bezug «ggü. Prognose» steht bei der Prozentzahl, nicht nur in der Erklärung.
              zeile: [
                verbleibenKwh != null && verbleibenKwh > 0 ? `~${fmtZahl(verbleibenKwh, 1)} verbl.` : null,
                abweichungProzent != null ? `(${abweichungProzent > 0 ? '+' : ''}${abweichungProzent} % ggü. Prognose)` : null,
              ].filter(Boolean).join(' '),
              erklaerung: [
                verbleibenKwh != null && verbleibenKwh > 0
                  ? `Noch ~${fmtZahl(verbleibenKwh, 1)} kWh erwartet (Prognose der restlichen Stunden)`
                  : null,
                wetter?.pv_prognose_heute_rollend_kwh != null
                  ? `Tag läuft auf ~${fmtZahl(wetter.pv_prognose_heute_rollend_kwh, 1)} kWh hinaus (bisher gemessen + Prognose der Stunden danach)`
                  : null,
              ].filter(Boolean).join('\n'),
            }] : []),
            ...(spanne ? [{
              id: 'aussicht-spanne-heute', zeile: `Spanne ${spanneKurz(spanne)}`, erklaerung: spanneErklaerung(spanne, null, 'heute'),
            }] : []),
            ...(nachfuehrProzent != null ? [{
              id: 'aussicht-nachfuehrung',
              zeile: `Rest nach dem bisherigen Tag um ${Math.abs(nachfuehrProzent)} % ${nachfuehrProzent < 0 ? 'gesenkt' : 'angehoben'}`,
              erklaerung: 'eedc vergleicht das bisher Gemessene mit der Prognose bis zur selben Stunde und führt den Rest des Tages nach — gedämpft, solange erst ein kleiner Teil des Tages vorbei ist.',
            }] : []),
            // O-9: der Lage-Satz — derselbe Wortlaut wie im Kopf «Heute» (Cockpit → Aussicht); sichtbar bleibt das Lage-Wort.
            ...(lageSatz && lage ? [{
              id: 'aussicht-lage-satz', zeile: `${lageSatz} — ${lageBezug(lage)}`, erklaerung: LAGE_ERKLAERUNG,
            }] : []),
          ]
          return (
            <div key={tag.datum}>
            <div className={`grid grid-cols-[auto_1fr_7rem] items-center gap-x-2 rounded-lg px-3 py-2 ${
              i === 0 ? 'bg-yellow-50 dark:bg-yellow-900/20' :
              'bg-amber-50/60 dark:bg-amber-900/10'
            }`}>
              <span className={`shrink-0 ${isProminent ? 'text-sm font-medium text-gray-600 dark:text-gray-300' : 'text-xs text-gray-400 dark:text-gray-500'}`}>
                {angaben.length > 0 ? (
                  <SimpleTooltip text={<HeuteTipp angaben={angaben} />} ausfuehrlich>
                    <span className="inline-flex items-center gap-1" data-testid="aussicht-heute-info">
                      {label}
                      <Info className="w-3 h-3 opacity-40" />
                    </span>
                  </SimpleTooltip>
                ) : label}
                {/* Wo die gewählte Quelle nicht so weit reicht, steht das dabei
                    — statt still eine eedc-Zahl unter der Überschrift der
                    Fremdquelle zu zeigen (Burkard #401: „Cockpit → Aussicht
                    folgt der Einstellung gar nicht"). */}
                {rueckfallEedc(i) && (
                  <span className="ml-1 text-[9px] text-gray-400 dark:text-gray-500"
                        title="Die gewählte Prognosequelle liefert für diesen Tag keinen Wert — hier steht die eedc-Prognose.">
                    eedc
                  </span>
                )}
              </span>
              <div className="flex flex-col items-end">
                <span className={`font-bold ${DATENROLLE.pv.text} ${isProminent ? 'text-base' : 'text-xs'}`}>
                  {fmtZahl(kopfKwh, 1)}
                  <span className="text-xs font-normal ml-0.5">kWh</span>
                </span>
                {/* «Heute»: sichtbar nur das Lage-Wort; alles Weitere im Tooltip an «Heute ⓘ». */}
                {i === 0 && lageSatz && (
                  <span className="text-[11px] font-medium text-gray-500 dark:text-gray-400" data-testid="aussicht-lage-kurz">
                    {lageSatz}
                  </span>
                )}
                {i > 0 && spanne && <SpanneZeile s={spanne} tag="morgen" />}
              </div>
              <span className="text-right text-xs w-28">
                {hasVmNm ? (
                  <>
                    {vmNmEedc(i) && (
                      <span className="mr-1 text-[9px] text-gray-400 dark:text-gray-500"
                            title="Die gewählte Prognosequelle liefert für diesen Tag keinen Stundenverlauf — Vormittag/Nachmittag stammen aus der eedc-Prognose und addieren sich deshalb nicht zur Tageszahl.">
                        eedc
                      </span>
                    )}
                    <span className="font-semibold text-amber-500">{fmtZahl(vmKwh!, 1)}</span>
                    <span className="text-gray-400 dark:text-gray-500 mx-0.5">/</span>
                    <span className="font-semibold text-amber-400">{fmtZahl(nmKwh ?? 0, 1)}</span>
                  </>
                ) : null}
              </span>
            </div>
            {/* Verbrauchsprognose im Stil der Prognose-Zeilen — nur unter Heute */}
            {verbrPrognKwh != null && (
              <div className="grid grid-cols-[auto_1fr_7rem] items-center gap-x-2 rounded-lg px-3 py-1 bg-gray-50 dark:bg-gray-700/50">
                <span className="text-xs text-gray-400 dark:text-gray-300 flex items-center gap-1">
                  Verbrauchsprognose
                  {wetter?.profil_typ?.startsWith('individuell') && (
                    <span className="text-[9px] text-emerald-500">(ind.)</span>
                  )}
                  <SimpleTooltip text={verbrTooltip}><Info className="w-3 h-3 opacity-40 cursor-help" /></SimpleTooltip>
                </span>
                <div className="flex flex-col items-end">
                  <span className="text-xs font-bold text-orange-500 dark:text-orange-400">
                    ~{fmtZahl(verbrPrognKwh, 1)}<span className="text-xs font-normal ml-0.5">kWh</span>
                  </span>
                </div>
                <span className="w-28" />
              </div>
            )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
