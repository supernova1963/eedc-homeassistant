"""Vollbackup S4 — einzelne Teile aus einer Bühne zurückholen, im laufenden Betrieb, und die gesicherten Zuordnungen anzeigen (Bauplan
«Vollbackup» Fassung 2, 7.12.2026, §5 S4; B-3/M-10, B-5, B-6, B-7, M-12, G-4, G-5, GF-2, GF-9, MA-9; Entscheide Gernot 7./8.12.2026;
Korrektur-Runde 1 nach der Nachmessung, NM-1 … NM-9; Korrektur-Runde 2, R1 … R3).

**Gemeinsam** (``_lage``): die Bühne einer geprüften Datei; **nichts Neueres** (``rueckspiel.pruefe_neuer``); **Zeitzone** (B-6) gegen die
Uhr dieser Installation; **Migrationsstand** wie beim Zurückspielen in eine Installation, die weiterläuft (M-1: dieselbe Liste — ein
Teil läuft ohne Start, die Anpassungen eines Updates liefen über ihn nicht; der Weg, der dann bleibt, ist das ganze Vollbackup);
kein Auftrag, der auf den Neustart wartet. Monatswerte und Infothek gehören einer Anlage: **Identität** (B-7) — nur in die Anlage mit
derselben Nummer und demselben Anlegedatum; eine andere Anlage mit derselben Nummer (``andere_anlage``) oder keine ⇒ Ablehnung mit dem
Weg über das ganze Vollbackup (Entscheid Gernot 8.12.2026). **Geräte** (M-12, NM-6): ein Gerät des Backups zählt nur, wenn diese Anlage ein
Gerät mit derselben Nummer, derselben Art **und** demselben Anlegedatum trägt (``_gleiches_geraet``); Zeilen eines anderen werden nicht
geschrieben, Verknüpfungen zu ihm entfallen, «Zuordnen» fehlt — genannt. **Nummern** (B-3, M-10): mit weiteren Anlagen bekommt jede neu
geschriebene Zeile eine neue Nummer; sonst die des Backups, wenn sie frei ist. **Vor jedem Teil das Sicherheits-Backup** (GF-2,
``sicherheit.sichere``: die Anlage, beim Teil «Einstellungen» alle Anlagen; Name eindeutig auch in derselben Sekunde; scheitert der
Teil, wird es wieder entfernt; die «letzten drei» erst nach dem Gelingen — NM-4). Jede Ausnahme im Teil endet als «gescheitert»
(Rollback, NM-8); was nach dem Commit kommt (Sicherungen aufräumen, vorgehaltene Antworten verwerfen, Neustart), ist einzeln geschützt
— der Teil bleibt «zurückgeholt» (R3). Ist nichts zu schreiben, «nichts zu tun» ohne Sicherung und Protokoll.

* **Monatswerte** (G-5): nur die Monate des Backups — je Monat die Anlagen-Monatszeile und die Monatszeilen der Geräte, die das Backup
  kennt (eine Gerätezeile, die das Backup für diesen Monat nicht trägt, verliert ihre übrigen Felder — trägt sie Felder aus den Tagen,
  bleibt sie mit genau diesen, sonst entfällt sie; Entscheide Gernot 8.12.2026 mit Einwertung Master R1, die Sammelzeile des Monats
  nennt sie); spätere Monate und solche, die das Backup nicht trägt, bleiben. Auswahl je Monat (``monate``, Vorbild
  *HA-Statistik-Import*), Vorschau je Monat alt/neu je Feld. Die Zeile kommt mit ihrer gespeicherten Herkunft je Feld
  (``source_provenance``) zurück; **die Felder, die eedc aus den Tagen bildet** (``_behalten``: ``rollup_month`` und Strom je
  Betriebsart), behalten Wert und Herkunft dieser Installation, fehlt die Zeile hier, kommt sie ganz aus dem Backup (F1). Je
  geändertem Feld eine Zeile in ``data_provenance_log`` über den Natural Key (Quelle = die gespeicherte Herkunft des Felds, ohne sie
  ``manual:json_backup``; Schreiber ``WRITER``), je entfallener Gerätezeile eine ``__row__``-Zeile. Kein Bestandsschreiber
  (Monatsabschluss, Import) wird benutzt.
* **Infothek mit Foto** (GF-9 zusammenführen, GF-10 vollständig): ein Eintrag des Backups ersetzt denselben Eintrag (Nummer **und**
  Anlegedatum; sonst ein freier Eintrag mit demselben Anlegedatum, der inhaltsgleich ist, oder der einzige mit demselben Anlegedatum,
  derselben Bezeichnung und Kategorie — ``_erkennung``, NM-2, R2: im Zweifel kommt ein Eintrag hinzu) samt Dateien und Geräte-Verknüpfungen; fehlende kommen hinzu; übrige bleiben. Die Vorschau nennt je ersetztem
  Eintrag, was nur hier steht und entfällt (NM-5). Eine Verknüpfung zu einem Gerät, das es hier nicht gibt, entfällt (genannt; ein so
  zurückgeholter Eintrag gilt danach als gleich — NM-3); ``ansprechpartner_id`` folgt den neuen Nummern. Das Foto des Backups ersetzt
  das Foto; ohne Foto im Backup bleibt das heutige.
* **Einstellungen der Installation** (Fassung 1 S4 «E», MA-9 nach dem Entscheid Gernot 7.12.2026, F2): ``mqtt_inbound`` — das Passwort
  dieser Installation bleibt bei gleichem Broker und Benutzer, sonst gilt das des Backups; der Text sagt, ob der Empfang danach läuft —,
  ``custom_import_templates`` zusammengeführt (gleicher Name ⇒ Backup, später angelegte bleiben), ``mqtt_export`` ohne die Einträge je
  Anlage; ob der Export läuft, bleibt, wie es heute wirkt (``_mqtt_stand`` über ``mqtt_broker_settings.export_aktiviert``; ohne
  ausdrücklichen Eintrag hier steht der heutige Stand danach ausdrücklich da — NM-1). Danach startet eedc neu.
* **Zuordnungen** (G-4): je Feld «im Vollbackup» gegen «heute», Sprung zu *Einstellungen → Datenquellen* nur für Geräte, die es hier
  gibt — schreibt nichts (Schwesterdatei ``teile_zuordnungen.py``).

Geschrieben wird in **einer** Transaktion über eine eigene ``sqlite3``-Verbindung mit der Bühne als ``ATTACH … AS b`` (nur lesend),
wie die Übernahme (``rueckspiel.py``); danach kein neu offener Fremdschlüssel, sonst Rollback. Eine Protokollzeile je Teil. Die
vorgehaltenen Antworten der Anlage verwirft ``vorhalten.quell_ereignis`` (die Route tut es als POST ohnehin). Jeder Text, den ein
Anwender sieht, steht fertig in ``text``.

Schwesterdateien: ``teile_infothek.py`` (Teil Infothek), ``teile_zuordnungen.py`` (Zuordnungs-Anzeige), ``rueckspiel.py`` (das Ganze), ``vorschau.py`` (Zuordnung,
Bezeichnungen), ``sicherheit.py``, ``pruefen.py``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import secrets
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Optional

from backend.services.vollbackup import buehne, pruefen, rueckspiel, vorschau
from backend.services.vollbackup.pruefen import anzahl, grund

logger = logging.getLogger(__name__)

TEILE = ("monatswerte", "infothek", "einstellungen")
GESCHEITERT = "Das Zurückholen ist gescheitert — eedc hat nichts geändert."
#: Die Teile, die einer Anlage gehören (Identität B-7), mit ihrem Namen im Satz und dem Verb («lassen sich» / «lässt sich»).
NAMEN = {"monatswerte": "die Monatswerte", "infothek": "die Infothek mit dem Foto"}
LASSEN = {"monatswerte": "lassen", "infothek": "lässt"}
WRITER = "vollbackup_teil_monatswerte"
#: Quelle eines Felds, das im Backup keine gespeicherte Herkunft trägt (Klasse «Backup einspielen», ``core/source_priority.py``).
QUELLE_OHNE_HERKUNFT = "manual:json_backup"
WEG_GANZES = "spiele das ganze Vollbackup zurück (Einstellungen → System → Backup)"
WEG_NEUSTART = "Einstellungen → System → Protokolle, Knopf «Neustart»"
#: L2 9.12.2026: der Neustart nach dem Teil «Einstellungen» wurde erkennbar abgelehnt (Supervisor-Antwort ≠ 200).
NEUSTART_ABGELEHNT = ("Die zurückgeholten Einstellungen gelten erst nach einem Neustart von eedc — der Neustart ist nicht zustande "
                      f"gekommen; starte eedc unter {WEG_NEUSTART} neu.")
#: Spalten einer Monatszeile ohne Wert des Anwenders (Nummer, Schlüssel, Zeitstempel) und ihre Herkunftsangaben.
_KEIN_WERT = frozenset({"id", "anlage_id", "investition_id", "jahr", "monat", "created_at", "updated_at"})
_HERKUNFT = ("source_provenance", "source_hash")
#: Bezeichnungen der Spalten von ``monatsdaten``, die ``FELD_LABELS`` nicht führt.
MONATS_NAMEN = {
    "direktverbrauch_kwh": "Direktverbrauch", "gesamtverbrauch_kwh": "Gesamtverbrauch", "batterie_ladung_kwh": "Speicher-Ladung",
    "batterie_entladung_kwh": "Speicher-Entladung", "batterie_ladung_netz_kwh": "Speicher-Ladung aus dem Netz",
    "batterie_ladepreis_cent": "Ladepreis des Speichers", "ueberschuss_kwh": "Überschuss", "defizit_kwh": "Defizit",
    "batterie_vollzyklen": "Vollzyklen", "performance_ratio": "Performance Ratio", "peak_netzbezug_kw": "Spitzen-Netzbezug",
    "sonderkosten_euro": "Sonderkosten", "sonderkosten_beschreibung": "Beschreibung der Sonderkosten",
    "sonstige_positionen": "Sonstige Positionen", "datenquelle": "Datenquelle", "notizen": "Notizen",
    "geprueft_gegen": "Prüfvermerk des Monatsabschlusses",
}
_EINHEIT_ENDUNG = (("_kwh_m2", "kWh/m²"), ("_kwh", "kWh"), ("_kw", "kW"), ("_cent_kwh", "ct/kWh"), ("_cent", "ct"), ("_euro", "€"),
                   ("_w", "W"), ("_km", "km"))
E_SCHLUESSEL = ("mqtt_inbound", "custom_import_templates", "mqtt_export")


class TeilFehler(Exception):
    """Ein Schritt des Teils scheitert — Rollback, der alte Stand bleibt."""


# ─── Lesen und Bezeichnen ────────────────────────────────────────────────────────────────────────────────────────

def _verbinde(ziel_db_pfad: str, buehne_db: Path, *, schreibend: bool = False) -> sqlite3.Connection:
    if schreibend:
        return rueckspiel._verbinde(ziel_db_pfad, buehne_db)
    con = sqlite3.connect(Path(ziel_db_pfad).resolve().as_uri() + "?mode=ro", uri=True, check_same_thread=False)
    con.execute("ATTACH DATABASE ? AS b", (Path(buehne_db).resolve().as_uri() + "?mode=ro",))
    return con


def _gemeinsam(con: sqlite3.Connection, t: str) -> list[str]:
    b = set(rueckspiel._spalten(con, "b", t))
    return [s for s in rueckspiel._spalten(con, "main", t) if s in b]


def _zeilen(con: sqlite3.Connection, schema: str, t: str, spalten: list[str], wo: str, params: tuple, schluessel: tuple) -> dict:
    sql = f'SELECT {rueckspiel._q(spalten)} FROM {schema}."{t}" WHERE {wo}'
    zeilen = (dict(zip(spalten, r)) for r in con.execute(sql, params))
    return {tuple(z[s] for s in schluessel): z for z in zeilen}


def _json(v: Any) -> Any:
    if v == "null":                                     # JSON-Spalte mit dem Text «null» (gespeichert wie leer)
        return None
    if isinstance(v, str) and v[:1] in "{[":
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def _monat(j: int, m: int) -> str:
    return vorschau._monat(int(j), int(m))


@lru_cache(maxsize=1)
def _einheiten() -> dict:
    from backend.core.field_definitions.karten import build_feld_einheiten

    return build_feld_einheiten()


def _einheit(feld: str) -> str:
    einheit = _einheiten().get(feld)
    return einheit or next((e for endung, e in _EINHEIT_ENDUNG if feld.endswith(endung)), "")


def _zahl(v: float, stellen: int = 2) -> str:
    text = f"{v:,.{stellen}f}".rstrip("0").rstrip(".") if isinstance(v, float) else f"{v:,}"
    return text.replace(",", " ").replace(".", ",").replace(" ", ".")


def wert_text(feld: str, v: Any, stellen: int = 2) -> str:
    """Ein gespeicherter Wert für die Vorschau: leer · Zahl mit Einheit (``stellen`` Nachkommastellen höchstens) · Text in «» ·
    Liste/Eintrag als Anzahl."""
    v = _json(v)
    if v is None or v == "":
        return "leer"
    if isinstance(v, bool):
        return "ja" if v else "nein"
    if isinstance(v, (int, float)):
        return f"{_zahl(v, stellen)} {_einheit(feld)}".strip()
    if isinstance(v, (list, dict)):
        return anzahl(len(v), "Eintrag", "Einträge") if v else "leer"
    text = str(v)
    return f"«{text[:60]}{'…' if len(text) > 60 else ''}»"


def _feld_name(feld: str, inv: Any) -> str:
    from backend.core.field_definitions import FELD_LABELS, feld_label_fuer_investition

    if inv is None:
        return FELD_LABELS.get(feld) or MONATS_NAMEN.get(feld) or feld.replace("_", " ")
    name = feld_label_fuer_investition(inv, feld)
    return name if name != feld else MONATS_NAMEN.get(feld) or feld.replace("_", " ")


# ─── Lage (gemeinsam) ────────────────────────────────────────────────────────────────────────────────────────────

@dataclass
class _Lage:
    teil: str
    p: buehne.Pfade
    meta: dict
    ziel_db_pfad: str
    daten_verz: Path
    anlage: Optional[dict] = None
    lage: Optional[dict] = None
    ziel_anlagen: int = 0
    mqtt: dict = field(default_factory=dict)
    ablehnungen: list = field(default_factory=list)

    @property
    def n(self) -> Optional[int]:
        return None if self.anlage is None else int(self.anlage["id"])

    @property
    def neue_nummern(self) -> bool:
        return bool((self.lage or {}).get("weitere"))


def _ziel_anlagen(ziel_db_pfad: str) -> list[dict]:
    con = sqlite3.connect(Path(ziel_db_pfad).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        return vorschau._ziel_anlagen(con)
    finally:
        con.close()


def _migrationen(kopf: dict, ziel_db_pfad: str) -> Optional[dict]:
    """M-1 für eine Installation, die weiterläuft: ein Teil läuft ohne Start — die Liste der Daten-Anpassungen muss gleich sein."""
    from backend.services.vollbackup import sichern

    con = sqlite3.connect(Path(ziel_db_pfad).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        hat = con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'migrations'").fetchone()
        ziel = {r[0] for r in con.execute("SELECT name FROM migrations")} if hat else set()
    finally:
        con.close()
    code = set(sichern.migrationsnamen_des_codes())
    if set(kopf.get("migrationen") or []) & code == ziel & code:
        return None
    return grund("aelterer_stand", f"Das Vollbackup stammt aus einer anderen eedc-Version (eedc {kopf.get('eedc_version') or '?'}) als "
                                   f"diese Installation; eedc hat seither gespeicherte Daten angepasst, und einzelne Teile daraus "
                                   f"passen nicht zu diesem Stand. Für diese Daten {WEG_GANZES} — dabei passt eedc sie beim Start an.",
                 technisch={"eedc_version": kopf.get("eedc_version")})


def _waehle_anlage(kopf: dict, anlage_id: Optional[int]) -> tuple[Optional[dict], Optional[dict]]:
    anlagen = kopf["anlagen"]
    if anlage_id is None and len(anlagen) == 1:
        return anlagen[0], None
    a = next((x for x in anlagen if x["id"] == anlage_id), None)
    if a is not None:
        return a, None
    namen = ", ".join(f"«{x['name']}»" for x in anlagen)
    return None, grund("anlage_waehlen", f"Wähle die Anlage, deren Teil du zurückholen willst — das Vollbackup trägt {namen}.",
                       technisch={"anlagen": [x["id"] for x in anlagen]})


def _identitaet(lg: _Lage) -> None:
    """B-7: nur dieselbe Anlage (Nummer und Anlegedatum); eine andere mit derselben Nummer oder keine ⇒ Ablehnung (Entscheid Gernot
    8.12.2026: ein Teil in eine andere Anlage hat nichts mehr mit Backup und Restore zu tun — dafür gibt es das Ganze)."""
    a = lg.anlage
    lg.lage = pruefen.lage({"umfang": "anlage", "anlagen": [a]}, _ziel_anlagen(lg.ziel_db_pfad))
    code = lg.lage["code"]
    if code in ("leer", "neue_anlage_bei_weiteren"):
        lg.ablehnungen.append(grund("anlage_fehlt", f"Die Anlage «{a['name']}» gibt es in dieser Installation nicht — {NAMEN[lg.teil]} "
                                                    f"{LASSEN[lg.teil]} sich nur in die Anlage zurückholen, aus der das Vollbackup stammt. "
                                                    f"Um die Anlage zurückzubekommen, {WEG_GANZES}."))
    elif code == "andere_anlage_gleiche_nummer":         # Entscheid Gernot 8.12.2026 (N2-4): kein Teil in eine andere Anlage
        z = lg.lage["ersetzt"]
        lg.ablehnungen.append(grund("andere_anlage", f"Die Anlage im Vollbackup («{a['name']}», angelegt am "
                                                     f"{pruefen._datum(a.get('created_at'))}) ist nicht die Anlage «{z['name']}» dieser "
                                                     f"Installation, auch wenn sie dieselbe Nummer trägt — {NAMEN[lg.teil]} {LASSEN[lg.teil]} sich nur "
                                                     f"in die Anlage zurückholen, aus der das Vollbackup stammt. Um den Stand des "
                                                     f"Vollbackups zu bekommen, {WEG_GANZES}."))


def _lage(teil: str, kennung: str, anlage_id: Optional[int], daten_verz: Path, ziel_db_pfad: str, ziel_zeitzone: dict) -> _Lage:
    """Alles, was jeder Teil prüft (im Thread). ``buehne.BuehneNichtGefunden`` ohne Bühne."""
    from backend.services.vollbackup import auftrag

    p = buehne.pfade(daten_verz, kennung)
    meta = buehne.lies_meta(p.db)
    kopf = meta["kopf"]
    lg = _Lage(teil, p, meta, ziel_db_pfad, daten_verz, ziel_anlagen=len(_ziel_anlagen(ziel_db_pfad)))
    wartet = auftrag.lies_auftrag(daten_verz)
    if wartet and not wartet.get("kaputt") and not auftrag._verfallen(wartet, auftrag.UHR()):
        lg.ablehnungen.append(grund("laeuft_schon", auftrag.TEXTE["laeuft_schon"]))
    zz = pruefen.pruefe_zeitzone(kopf.get("zeitzone"), ziel_zeitzone, pruefen.jahre_des_backups(kopf))
    if not zz["gleich"]:
        lg.ablehnungen.append(pruefen.zeitzone_ablehnung(zz).gruende[0])
    lg.ablehnungen += rueckspiel.pruefe_neuer(meta)
    mig = _migrationen(kopf, ziel_db_pfad)
    if mig:
        lg.ablehnungen.append(mig)
    if teil != "einstellungen":
        lg.anlage, wahl = _waehle_anlage(kopf, anlage_id)
        if wahl:
            lg.ablehnungen.append(wahl)
        else:
            _identitaet(lg)
    return lg


def _kopf_der_antwort(lg: _Lage) -> dict:
    kopf = lg.meta["kopf"]
    erstellt = datetime.fromisoformat(kopf["erstellt"]).replace(tzinfo=None)
    return {"teil": lg.teil, "kennung": lg.p.kennung, "anlage_id": lg.n, "moeglich": not lg.ablehnungen,
            "ablehnungen": lg.ablehnungen,
            "lage": None if lg.lage is None else {k: v for k, v in lg.lage.items() if k not in ("ablehnung", "text")},
            "backup": {"erstellt": kopf.get("erstellt"), "eedc_version": kopf.get("eedc_version"),
                       "stand_text": f"Stand des Vollbackups: {erstellt.strftime('%d.%m.%Y %H:%M')}."},
            "nummern_text": ("Diese Installation trägt weitere Anlagen — was eedc neu schreibt, bekommt neue Nummern." if lg.neue_nummern
                             else None),
            "sicherheits_backup_text": _sicherheits_text(lg)}


def _sicherheits_text(lg: _Lage) -> str:
    if lg.teil != "einstellungen":
        return vorschau.SATZ_SICHERUNG_ANLAGE
    if lg.ziel_anlagen:
        return "Vorher sichert eedc den heutigen Stand aller Anlagen mit den Einstellungen (die letzten drei Sicherungen bleiben)."
    return "Diese Installation hat noch keine Anlage — eedc legt vorher keine Sicherung an."


# ─── Geräte (M-12) ───────────────────────────────────────────────────────────────────────────────────────────────

def _gleiches_geraet(z: tuple, b: tuple) -> bool:
    """M-12 mit NM-6 (Entscheid Gernot 8.12.2026): dasselbe Gerät = dieselbe Nummer, dieselbe Art **und** dasselbe Anlegedatum
    (``investitionen.created_at``; leer auf beiden Seiten gilt als gleich) — bis N-883 vergab SQLite die Nummer eines gelöschten Geräts neu;
    seither sperrt ``core/nummernvergabe.py`` sie."""
    return z[0] == b[0] and str(z[2] or "") == str(b[2] or "")


def _geraete(con: sqlite3.Connection, n: int) -> dict:
    """Geräte der Anlage in Backup und Ziel (Art, Bezeichnung, Anlegedatum); ``ok`` = dasselbe Gerät; ``invs`` für die Bezeichnungen."""
    sql = "SELECT id, typ, bezeichnung, created_at FROM {}.investitionen WHERE anlage_id = ?"
    b = {i: (t, bez, c) for i, t, bez, c in con.execute(sql.format("b"), (n,))}
    z = {i: (t, bez, c) for i, t, bez, c in con.execute(sql.format("main"), (n,))}
    invs = {**{i: SimpleNamespace(id=i, typ=w[0], bezeichnung=w[1], parameter={}) for i, w in z.items()},
            **{i: SimpleNamespace(id=i, typ=w[0], bezeichnung=w[1], parameter={}) for i, w in b.items()}}
    return {"b": b, "z": z, "ok": sorted(i for i in b if i in z and _gleiches_geraet(z[i], b[i])), "invs": invs}


#: Zusatz, wenn unter derselben Nummer hier ein anderes Gerät steht (andere Art oder anderes Anlegedatum).
ANDERES_GERAET = " (unter derselben Nummer steht hier ein anderes Gerät)"


def _geraet_fehlt_text(bez: str, anders: bool, was: str) -> str:
    art = ANDERES_GERAET if anders else ""
    return (f"Das Gerät «{bez}» gibt es in dieser Anlage nicht{art} — {was} holt eedc nicht zurück; sie kommen nur mit dem ganzen "
            f"Vollbackup zurück.")


def _liste(namen: list[str]) -> str:
    return "«" + "», «".join(namen) + "»"


# ─── Teil Monatswerte ────────────────────────────────────────────────────────────────────────────────────────────

def _behalten(t: str) -> frozenset:
    """F1 (Entscheid Gernot 8.12.2026): Felder, die eedc aus den Tagen bildet — sie behalten beim Teil Monatswerte den Wert dieser
    Installation (die Tage bleiben ja die dieser Installation). Dieselbe Abgrenzung wie die S3-Vorschau «gespeicherte Monatswerte»
    (``vorschau._monate_anders``): ``rollup_month`` bei der Monatszeile, der Strom je Betriebsart (``MODUS_SPLIT_FELDER``) als
    Eintrag ``verbrauch_daten.<feld>`` der Gerätezeile."""
    from backend.core.betriebsmodus import MODUS_SPLIT_FELDER

    if t == "monatsdaten":
        return frozenset(vorschau.abgeleitete_monatsfelder())
    return frozenset(f"verbrauch_daten.{k}" for k in MODUS_SPLIT_FELDER)


def _herkunft(z: Optional[dict], t: str) -> tuple:
    """Herkunftsangaben der Zeile ohne die der Felder, die hier bleiben (F1)."""
    prov = _json((z or {}).get("source_provenance"))
    if isinstance(prov, dict):
        prov = {k: v for k, v in prov.items() if k not in _behalten(t)}
    return prov, _json((z or {}).get("source_hash"))


def _quelle(neu: Optional[dict], feld: str) -> str:
    from backend.core.source_priority import SOURCE_LABELS

    eintrag = (_json((neu or {}).get("source_provenance")) or {})
    q = eintrag.get(feld, {}).get("source") if isinstance(eintrag, dict) and isinstance(eintrag.get(feld), dict) else None
    return q if q in SOURCE_LABELS else QUELLE_OHNE_HERKUNFT


def _leer(v: Any) -> bool:
    """Ohne gespeicherten Wert: NULL, leerer Text, leere Liste bzw. leerer Eintrag (0 ist ein Wert)."""
    return _json(v) in (None, "", {}, [])


def _paar_text(feld: str, alt: Any, neu: Any) -> tuple[str, str]:
    """alt/neu als Text — zwei verschiedene Werte sehen nie gleich aus (so viele Stellen wie nötig, höchstens 9)."""
    for stellen in range(2, 10):
        a, n = wert_text(feld, alt, stellen), wert_text(feld, neu, stellen)
        if a != n:
            break
    return a, n


def _feld(feld: str, alt: Any, neu: Any, inv: Any, praefix: str) -> dict:
    kurz = feld.split(".", 1)[-1]
    name = f"{praefix}{_feld_name(kurz, inv)}"
    a, n = _paar_text(kurz, alt, neu)
    return {"feld": feld, "label": name, "alt": alt, "neu": neu, "text": f"{name}: heute {a}, im Vollbackup {n}"}


def _felder(alt: Optional[dict], neu: Optional[dict], inv: Any) -> list[dict]:
    """Die Felder einer Monatszeile, deren gespeicherter Wert sich unterscheidet; ``verbrauch_daten`` je Eintrag. Ohne die Felder,
    die hier bleiben (F1) — außer die Zeile fehlt hier ganz (dann kommt sie vollständig aus dem Backup)."""
    a, b = alt or {}, neu or {}
    praefix = "" if inv is None else f"{inv.bezeichnung} · "
    bleibt = (_behalten("monatsdaten" if inv is None else "investition_monatsdaten") if alt is not None else frozenset())
    out = []
    for s in sorted((set(a) | set(b)) - _KEIN_WERT - set(_HERKUNFT) - {"verbrauch_daten"} - bleibt):
        if _json(a.get(s)) != _json(b.get(s)) and not (_leer(a.get(s)) and _leer(b.get(s))):
            out.append(_feld(s, _json(a.get(s)), _json(b.get(s)), inv, praefix))
    va, vb = _json(a.get("verbrauch_daten")) or {}, _json(b.get("verbrauch_daten")) or {}
    if isinstance(va, dict) and isinstance(vb, dict):
        out += [_feld(f"verbrauch_daten.{k}", va.get(k), vb.get(k), inv, praefix) for k in sorted(set(va) | set(vb))
                if va.get(k) != vb.get(k) and f"verbrauch_daten.{k}" not in bleibt]
    return out


def _weg_text(entfallen: list[str], gekuerzt: list[str]) -> str:
    """Gerätezeilen eines Monats, die das Backup nicht trägt (Entscheid Gernot 8.12.2026, mit F1): ohne Werte aus den Tagen entfallen
    sie, mit ihnen behalten sie nur diese."""
    weg = (f" Für {_liste(entfallen)} trägt das Vollbackup in diesem Monat keine Werte — "
           f"{'seine Werte dieses Monats entfallen' if len(entfallen) == 1 else 'ihre Werte dieses Monats entfallen'}."
           if entfallen else "")
    if gekuerzt:
        weg += (f" Für {_liste(gekuerzt)} trägt das Vollbackup in diesem Monat keine Werte — "
                f"{'es behält' if len(gekuerzt) == 1 else 'sie behalten'} nur die Werte, die eedc aus den Tagen bildet.")
    return weg


def _monat_text(j: int, m: int, zustand: str, n: int, entfallen: list[str], gekuerzt: Optional[list[str]] = None) -> str:
    weg = _weg_text(entfallen, gekuerzt or [])
    angaben = f"{anzahl(n, 'Angabe unterscheidet', 'Angaben unterscheiden')} sich — " if n else ""
    return {"neu": f"{_monat(j, m)}: gibt es in dieser Installation nicht — kommt aus dem Vollbackup hinzu.{weg}",
            "anders": f"{_monat(j, m)}: {angaben}mit dem Zurückholen gilt der Stand des Vollbackups.{weg}",
            "herkunft": f"{_monat(j, m)}: die Werte sind gleich, nur die Herkunftsangaben unterscheiden sich — sie gehen auf den Stand "
                        f"des Vollbackups zurück.{weg}",
            "gleich": f"{_monat(j, m)}: gleich wie im Vollbackup — nichts zu tun."}[zustand]


def _traegt_behaltene(z: Optional[dict], t: str) -> bool:
    """Trägt die Zeile einen Wert, den eedc aus den Tagen bildet (F1)?"""
    if z is None:
        return False
    if t == "monatsdaten":
        return any(not _leer(z.get(f)) for f in _behalten(t))
    vd = _json(z.get("verbrauch_daten")) or {}
    return isinstance(vd, dict) and any(not _leer(vd.get(f.split(".", 1)[1])) for f in _behalten(t))


def _wirkung(z: dict) -> str:
    """Was mit einer Zeile geschieht: ``schreiben`` (die des Backups kommt) · eine Zeile hier, die das Backup nicht trägt: ``entfaellt``
    (ohne Werte aus den Tagen) · ``kuerzt`` (behält nur diese, R1) · ``keine`` (trägt nur diese — nichts zu tun)."""
    if z["neu"] is not None:
        return "schreiben"
    if not _traegt_behaltene(z["alt"], z["tabelle"]):
        return "entfaellt"
    return "kuerzt" if z["felder"] else "keine"


def _monat_eintrag(j: int, m: int, zeilen: list) -> dict:
    for z in zeilen:
        z["wirkung"] = _wirkung(z)
    felder = [f for z in zeilen for f in z["felder"]]
    entfallen = [z["name"] for z in zeilen if z["wirkung"] == "entfaellt"]
    gekuerzt = [z["name"] for z in zeilen if z["wirkung"] == "kuerzt"]
    if all(z["alt"] is None for z in zeilen):
        zustand = "neu"
    elif felder or entfallen:
        zustand = "anders"
    elif any(_herkunft(z["alt"], z["tabelle"]) != _herkunft(z["neu"], z["tabelle"]) for z in zeilen if z["wirkung"] == "schreiben"):
        zustand = "herkunft"
    else:
        zustand = "gleich"
    return {"monat": f"{j:04d}-{m:02d}", "jahr": j, "monat_nr": m, "zustand": zustand, "entfallen": entfallen, "gekuerzt": gekuerzt,
            "felder": [{k: v for k, v in f.items()} for f in felder],
            "text": _monat_text(j, m, zustand, len(felder), entfallen, gekuerzt), "zeilen": zeilen}


def _mw_plan(con: sqlite3.Connection, n: int) -> dict:
    """Je Monat des Backups die Zeilen (Anlage, Geräte, die das Backup kennt) mit alt/neu; Monate, die bleiben; fehlende Geräte."""
    g = _geraete(con, n)
    sp = _gemeinsam(con, "monatsdaten")
    md_b = _zeilen(con, "b", "monatsdaten", sp, "anlage_id = ?", (n,), ("jahr", "monat"))
    md_z = _zeilen(con, "main", "monatsdaten", sp, "anlage_id = ?", (n,), ("jahr", "monat"))
    si, ok = _gemeinsam(con, "investition_monatsdaten"), g["ok"]
    wo = f"investition_id IN ({', '.join('?' * len(ok)) or 'NULL'})"
    im_b = _zeilen(con, "b", "investition_monatsdaten", si, wo, tuple(ok), ("investition_id", "jahr", "monat"))
    im_z = _zeilen(con, "main", "investition_monatsdaten", si, wo, tuple(ok), ("investition_id", "jahr", "monat"))
    monate = []
    for j, m in sorted(set(md_b) | {(j, m) for _i, j, m in im_b}):
        zeilen = [{"tabelle": "monatsdaten", "geraet": None, "alt": md_z.get((j, m)), "neu": md_b[(j, m)]}] if (j, m) in md_b else []
        for i in ok:
            alt, neu = im_z.get((i, j, m)), im_b.get((i, j, m))
            if alt is not None or neu is not None:
                zeilen.append({"tabelle": "investition_monatsdaten", "geraet": i, "alt": alt, "neu": neu,
                               "name": g["invs"][i].bezeichnung})
        for z in zeilen:
            z["felder"] = _felder(z["alt"], z["neu"], None if z["geraet"] is None else g["invs"][z["geraet"]])
        monate.append(_monat_eintrag(j, m, zeilen))
    im_backup = {(e["jahr"], e["monat_nr"]) for e in monate}
    bleiben = [{"monat": f"{j:04d}-{m:02d}", "text": f"{_monat(j, m)}: steht nicht im Vollbackup und bleibt, wie er ist."}
               for j, m in sorted(set(md_z) | {(j, m) for _i, j, m in im_z}) if (j, m) not in im_backup]
    return {"monate": monate, "bleiben": bleiben, "geraete": g, "fehlen": _mw_fehlen(con, g)}


def _mw_fehlen(con: sqlite3.Connection, g: dict) -> list[dict]:
    out = []
    for i, (_typ, bez, _c) in sorted(g["b"].items()):
        if i in g["ok"]:
            continue
        zahl = con.execute("SELECT COUNT(*) FROM b.investition_monatsdaten WHERE investition_id = ?", (i,)).fetchone()[0]
        if zahl:
            out.append({"id": i, "bezeichnung": bez, "monate": zahl,
                        "text": _geraet_fehlt_text(bez, i in g["z"], f"seine Monatswerte ({anzahl(zahl, 'Monat', 'Monate')})")})
    return out


def _mw_auswahl(plan: dict, monate: Optional[list[str]]) -> tuple[list[dict], list[dict]]:
    """Die zu schreibenden Monate (ohne «gleich»); ``monate`` ``None`` ⇒ alle. Antwort: (Monate, Ablehnungen)."""
    kandidaten = [e for e in plan["monate"] if e["zustand"] != "gleich"]
    if monate is None:
        return kandidaten, []
    gewaehlt = set(monate)
    unbekannt = sorted(gewaehlt - {e["monat"] for e in plan["monate"]})
    if unbekannt:
        return [], [grund("monat_unbekannt", f"{anzahl(len(unbekannt), 'gewählter Monat steht', 'gewählte Monate stehen')} nicht im "
                                             f"Vollbackup.", technisch={"monate": unbekannt})]
    return [e for e in kandidaten if e["monat"] in gewaehlt], []


def _ohne_zeilen(e: dict) -> dict:
    return {k: v for k, v in e.items() if k != "zeilen"}


def _mw_vorschau(lg: _Lage, monate: Optional[list[str]]) -> dict:
    con = _verbinde(lg.ziel_db_pfad, lg.p.db)
    try:
        plan = _mw_plan(con, lg.n)
    finally:
        con.close()
    gewaehlt, fehler = _mw_auswahl(plan, monate)
    g = plan["geraete"]
    nur_hier = [{"id": i, "bezeichnung": bez, "text": f"Das Gerät «{bez}» gibt es nur in dieser Installation — seine Monatswerte "
                                                     f"bleiben, wie sie sind."}
                for i, (_t, bez, _c) in sorted(g["z"].items()) if i not in g["ok"] and i not in g["b"]]
    return {"monate": [_ohne_zeilen(e) for e in plan["monate"]], "bleiben": plan["bleiben"], "geraete_fehlen": plan["fehlen"],
            "geraete_nur_hier": nur_hier, "gewaehlt": [e["monat"] for e in gewaehlt], "fehler": fehler,
            "text": _mw_text(len(gewaehlt), sum(1 for e in plan["monate"] if e["zustand"] != "gleich"), bool(fehler))}


def _mw_text(zahl: int, anders: int, fehler: bool) -> str:
    """NM-7: der Satz über das, was geschieht — «gleich» nur, wenn wirklich kein Monat abweicht."""
    if fehler:
        return "Zurückgeholt wird nichts, solange ein gewählter Monat nicht im Vollbackup steht."
    if zahl:
        rest = anders - zahl
        weitere = (f" {anzahl(rest, 'weiterer Monat weicht', 'weitere Monate weichen')} ab und {'bleibt' if rest == 1 else 'bleiben'}, "
                   f"wie {'er ist' if rest == 1 else 'sie sind'}, weil {'er' if rest == 1 else 'sie'} nicht gewählt "
                   f"{'ist' if rest == 1 else 'sind'}." if rest else "")
        return (f"Zurückgeholt {'wird' if zahl == 1 else 'werden'} {anzahl(zahl, 'Monat', 'Monate')}; spätere Monate und Monate, die das "
                f"Vollbackup nicht trägt, bleiben.{weitere}")
    if anders:
        return (f"Unter den gewählten Monaten weicht keiner vom Vollbackup ab — zurückgeholt wird nichts; "
                f"{anzahl(anders, 'anderer Monat weicht', 'andere Monate weichen')} ab.")
    return "Die Monatswerte dieser Anlage sind gleich wie im Vollbackup — es gibt nichts zurückzuholen."


def _neue_id(con: sqlite3.Connection, t: str, backup_id: Any, neue_nummern: bool) -> Optional[Any]:
    if neue_nummern or backup_id is None or con.execute(f'SELECT 1 FROM main."{t}" WHERE id = ?', (backup_id,)).fetchone():
        return None
    return backup_id


def _kopiere(con: sqlite3.Connection, schreib: Any, t: str, backup_id: Any, ersatz: dict, neue_nummern: bool) -> tuple[int, bool]:
    """Eine Zeile der Bühne nach ``main`` (Spalten wie beim Zurückspielen, E-2); ``ersatz`` = Spalte → Wert. Antwort: (Nummer, neu
    nummeriert?)."""
    spalten = rueckspiel._einfuege_spalten(schreib, t)
    nummer = ersatz.pop("id") if "id" in ersatz else _neue_id(con, t, backup_id, neue_nummern)
    if nummer is None:
        spalten = [s for s in spalten if s != "id"]
    else:
        ersatz["id"] = nummer
    sel = ", ".join("?" if s in ersatz else f'"{s}"' for s in spalten)
    werte = [ersatz[s] for s in spalten if s in ersatz]
    cur = con.execute(f'INSERT INTO main."{t}" ({rueckspiel._q(spalten)}) SELECT {sel} FROM b."{t}" WHERE id = ?', (*werte, backup_id))
    if cur.rowcount != 1:
        raise TeilFehler(f"{t}: Zeile {backup_id} nicht geschrieben")
    return cur.lastrowid if nummer is None else nummer, nummer is None


def _stempel(jetzt: datetime) -> str:
    return jetzt.replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S.%f")


def _protokoll_provenance(con: sqlite3.Connection, t: str, pk: dict, feld: str, quelle: str, alt: Any, neu: Any, jetzt: datetime,
                          grund_: str) -> None:
    con.execute("INSERT INTO main.data_provenance_log (table_name, row_pk_json, field_name, source, writer, written_at, old_value, "
                "new_value, input_hash, decision, decision_reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, 'applied', ?)",
                (t, json.dumps(pk), feld, quelle, WRITER, _stempel(jetzt), None if alt is None else json.dumps(alt, default=str),
                 None if neu is None else json.dumps(neu, default=str), grund_))


def _schreibe_zeile(con: sqlite3.Connection, schreib: Any, lg: _Lage, j: int, m: int, z: dict, jetzt: datetime, grund_: str) -> bool:
    """Eine Monatszeile: die heutige weicht, die des Backups kommt (mit ihrer Herkunft); je geändertem Feld eine Provenance-Zeile."""
    t = z["tabelle"]
    schluessel = ("anlage_id", lg.n) if z["geraet"] is None else ("investition_id", z["geraet"])
    pk = {schluessel[0]: schluessel[1], "jahr": j, "monat": m}
    if z["wirkung"] == "keine":
        return False
    if z["wirkung"] == "kuerzt":                        # R1: die Zeile bleibt mit den Werten aus den Tagen
        _kuerze(con, t, z["alt"])
        for f in z["felder"]:
            _protokoll_provenance(con, t, pk, f["feld"], QUELLE_OHNE_HERKUNFT, f["alt"], None, jetzt, grund_)
        return False
    con.execute(f'DELETE FROM main."{t}" WHERE "{schluessel[0]}" = ? AND jahr = ? AND monat = ?', (schluessel[1], j, m))
    neu_nummeriert = False
    if z["neu"] is None:
        _protokoll_provenance(con, t, pk, "__row__", QUELLE_OHNE_HERKUNFT, None, None, jetzt, grund_)
    else:
        nummer, neu_nummeriert = _kopiere(con, schreib, t, z["neu"]["id"], {}, lg.neue_nummern)
        if z["alt"] is not None:
            _behalte(con, t, nummer, z["alt"], z["neu"])
        for f in z["felder"]:
            _protokoll_provenance(con, t, pk, f["feld"], _quelle(z["neu"], f["feld"]), f["alt"], f["neu"], jetzt, grund_)
    return neu_nummeriert


def _behalte(con: sqlite3.Connection, t: str, nummer: int, alt: dict, neu: dict) -> None:
    """F1: die Felder, die eedc aus den Tagen bildet, samt ihrer Herkunftsangabe auf den Stand dieser Installation zurück."""
    bleibt = _behalten(t)
    prov_a, prov_n = _json(alt.get("source_provenance")) or {}, _json(neu.get("source_provenance")) or {}
    prov = {k: v for k, v in (prov_n if isinstance(prov_n, dict) else {}).items() if k not in bleibt}
    prov.update({k: v for k, v in (prov_a if isinstance(prov_a, dict) else {}).items() if k in bleibt})
    werte = {"source_provenance": json.dumps(prov)}
    if t == "monatsdaten":
        werte.update({s: alt.get(s) for s in sorted(bleibt) if s in alt})
    else:
        va, vn = _json(alt.get("verbrauch_daten")) or {}, _json(neu.get("verbrauch_daten")) or {}
        if isinstance(va, dict) and isinstance(vn, dict):
            keys = {k.split(".", 1)[1] for k in bleibt}
            vd = {**{k: v for k, v in vn.items() if k not in keys}, **{k: v for k, v in va.items() if k in keys}}
            werte["verbrauch_daten"] = json.dumps(vd)
    satz = ", ".join(f'"{s}" = ?' for s in werte)
    con.execute(f'UPDATE main."{t}" SET {satz} WHERE id = ?', (*werte.values(), nummer))


def _kuerze(con: sqlite3.Connection, t: str, alt: dict) -> None:
    """R1: eine Zeile hier, die das Backup nicht trägt, behält nur die Werte aus den Tagen samt Herkunft; jedes übrige Feld wird leer
    (bzw. die Vorgabe der Spalte, wo sie nicht leer sein darf)."""
    bleibt = _behalten(t)
    keys = {k.split(".", 1)[1] for k in bleibt if "." in k}
    vd = _json(alt.get("verbrauch_daten")) or {}
    prov = _json(alt.get("source_provenance")) or {}
    werte: dict[str, Any] = {"verbrauch_daten": json.dumps({k: v for k, v in vd.items() if k in keys}),
                             "source_provenance": json.dumps({k: v for k, v in prov.items() if k in bleibt})}
    for _cid, name, _typ, notnull, vorgabe, _pk in con.execute(f'PRAGMA main.table_info("{t}")').fetchall():
        if name in werte or name in _KEIN_WERT or name in bleibt:
            continue
        werte[name] = None if not notnull else (json.loads(vorgabe.strip("'")) if vorgabe and vorgabe.startswith("'{") else alt.get(name))
    werte = {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in werte.items()}
    satz = ", ".join(f'"{s}" = ?' for s in werte)
    con.execute(f'UPDATE main."{t}" SET {satz} WHERE id = ?', (*werte.values(), alt["id"]))


def _mw_schreiben(con: sqlite3.Connection, lg: _Lage, monate: list[dict], jetzt: datetime) -> dict:
    schreib = SimpleNamespace(con=con, meta=lg.meta)
    erstellt = datetime.fromisoformat(lg.meta["kopf"]["erstellt"]).strftime("%d.%m.%Y %H:%M")
    grund_ = f"Vollbackup vom {erstellt}: Monatswerte zurückgeholt"
    zeilen = neu_nummeriert = 0
    for e in monate:
        for z in e["zeilen"]:
            neu_nummeriert += _schreibe_zeile(con, schreib, lg, e["jahr"], e["monat_nr"], z, jetzt, grund_)
            zeilen += 1
    return {"zeilen": zeilen, "neu_nummeriert": neu_nummeriert}


# ─── Teil Einstellungen der Installation ─────────────────────────────────────────────────────────────────────────

def _e_wert(key: str, z: Optional[dict], b: dict, mqtt: dict) -> tuple[dict, Optional[str]]:
    """Der neue Wert eines Schlüssels und, für ``mqtt_inbound``, woher das Passwort kommt (``bleibt`` · ``backup`` · ``keins``).
    ``mqtt``: der wirksame Stand dieser Installation (``_mqtt_stand``)."""
    z = z if isinstance(z, dict) else None
    if key == "mqtt_inbound":
        neu = dict(b)
        if z and "password" in z and z.get("host") == b.get("host") and z.get("username") == b.get("username"):
            neu["password"] = z["password"]                 # F2 (a), Entscheid Gernot 8.12.2026
            return neu, "bleibt"
        return neu, "backup" if b.get("password") else "keins"
    if key == "mqtt_export":
        neu = {k: v for k, v in b.items() if k not in ("enabled", "zuletzt_publiziert")}
        # NM-1: ob der Export läuft, bleibt, wie es heute wirkt — ohne ausdrücklichen Eintrag hier gilt eine Voreinstellung, die vom
        # Broker abhängt, den dieser Teil ändern kann; deshalb steht der heutige wirksame Stand danach ausdrücklich da.
        neu["enabled"] = bool(z["enabled"]) if z and "enabled" in z else bool(mqtt.get("export"))
        if z and "zuletzt_publiziert" in z:
            neu["zuletzt_publiziert"] = z["zuletzt_publiziert"]
        return neu, None
    if key == "custom_import_templates" and z:          # Entscheid Gernot 8.12.2026: zusammenführen, später angelegte bleiben
        return {**z, **b}, None
    return b, None


_PASSWORT_TEXT = {"bleibt": "das Passwort dieser Installation bleibt (gleicher Broker, gleicher Benutzer)",
                  "backup": "das Passwort kommt aus dem Vollbackup", "keins": "das Vollbackup trägt kein Passwort"}


def _an(wert: bool) -> str:
    return "eingeschaltet" if wert else "ausgeschaltet"


def _empfang_nachher(neu: dict, mqtt: dict) -> bool:
    """Ob eedc nach dem Zurückholen über MQTT empfängt — die Regel von ``mqtt_broker_settings.import_aktiviert`` auf dem neuen Wert:
    ausdrücklich ``enabled``, sonst mit Home Assistant aus, ohne Home Assistant nach der Umgebungsvariable des MQTT-Add-ons."""
    if "enabled" in neu:
        return bool(neu["enabled"])
    return False if mqtt.get("ha") else bool(mqtt.get("env_mqtt"))


def _vorlagen_text(name: str, z: Any, b: dict) -> str:
    z = z if isinstance(z, dict) else {}
    ersetzt = sorted(k for k in b if k in z and z[k] != b[k])
    teil = f", {_liste(ersetzt)} {'wird' if len(ersetzt) == 1 else 'werden'} ersetzt" if ersetzt else ""
    return (f"{name}: {anzahl(len(b), 'Vorlage kommt', 'Vorlagen kommen')} aus dem Vollbackup{teil}; "
            f"später angelegte bleiben.")


def _e_text(key: str, zustand: str, z: Any, b: Any, passwort: Optional[str], mqtt: dict, neu: dict) -> str:
    name = vorschau.EINSTELLUNG_NAMEN.get(key, "MQTT-Export")
    if zustand == "gleich":
        return f"{name}: gleich wie im Vollbackup — nichts zu tun."
    if key == "mqtt_inbound":
        return (f"{name}: kommt aus dem Vollbackup (Broker «{b.get('host') or '—'}», Benutzer «{b.get('username') or '—'}»); "
                f"{_PASSWORT_TEXT[passwort]}; der Empfang über MQTT ist danach {_an(_empfang_nachher(neu, mqtt))} (heute "
                f"{_an(mqtt.get('empfang'))}).")
    if key == "custom_import_templates":
        return _vorlagen_text(name, z, b)
    return (f"{name}: die Auswahl der Sensoren kommt aus dem Vollbackup; ob der Export eingeschaltet ist, bleibt, wie es heute ist "
            f"({_an(neu.get('enabled'))}; eedc schaltet ihn nicht ein).")


def _e_plan(con: sqlite3.Connection, mqtt: dict) -> list[dict]:
    zs, bs = rueckspiel._settings(con, "main"), rueckspiel._settings(con, "b")
    out = []
    for key in E_SCHLUESSEL:
        z = _json(zs[key][0]) if key in zs else None
        if key not in bs:
            if key in zs:
                out.append({"key": key, "zustand": "bleibt", "text": f"{vorschau.EINSTELLUNG_NAMEN.get(key, 'MQTT-Export')}: steht nicht im "
                                                                     f"Vollbackup — bleibt, wie es ist."})
            continue
        b = _json(bs[key][0])
        if not isinstance(b, dict):
            continue
        neu, passwort = _e_wert(key, z, b, mqtt)
        zustand = "gleich" if neu == z else "aus_backup"
        out.append({"key": key, "zustand": zustand, "passwort": passwort, "neu": neu, "updated_at": bs[key][1],
                    "text": _e_text(key, zustand, z, b, passwort, mqtt, neu)})
    return out


async def _mqtt_stand(ziel_db_pfad: str) -> dict:
    """Der wirksame MQTT-Stand dieser Installation über dieselben Funktionen, die die App fragt (``mqtt_broker_settings``), auf
    lesenden Sitzungen der Ziel-Datenbank."""
    from backend.core.config import settings as env
    from backend.services import mqtt_broker_settings as mbs

    sitzungen, eng = buehne.sitzungen(Path(ziel_db_pfad))
    try:
        async with sitzungen() as db:
            return {"export": await mbs.export_aktiviert(db), "empfang": await mbs.import_aktiviert(db),
                    "ha": await mbs._ha_vorhanden(db), "env_mqtt": bool(env.mqtt_enabled)}
    finally:
        await eng.dispose()


def _e_vorschau(lg: _Lage) -> dict:
    con = _verbinde(lg.ziel_db_pfad, lg.p.db)
    try:
        plan = _e_plan(con, lg.mqtt)
    finally:
        con.close()
    zahl = sum(1 for e in plan if e["zustand"] == "aus_backup")
    return {"einstellungen": [{k: v for k, v in e.items() if k not in ("neu", "updated_at")} for e in plan],
            "text": (f"Zurückgeholt {'wird' if zahl == 1 else 'werden'} {anzahl(zahl, 'Einstellung', 'Einstellungen')} der "
                     f"Installation; danach startet eedc neu." if zahl else
                     "Die Einstellungen der Installation sind gleich wie im Vollbackup — es gibt nichts zurückzuholen.")}


def _e_schreiben(con: sqlite3.Connection, plan: list[dict]) -> dict:
    geschrieben = []
    for e in plan:
        if e["zustand"] == "aus_backup":
            con.execute("INSERT OR REPLACE INTO main.settings (key, value, updated_at) VALUES (?, ?, ?)",
                        (e["key"], json.dumps(e["neu"]), e["updated_at"]))
            geschrieben.append(e["key"])
    return {"einstellungen": geschrieben}


# ─── Ablauf ──────────────────────────────────────────────────────────────────────────────────────────────────────

def _infothek():
    """Der Teil «Infothek mit Foto» steht in der Schwesterdatei (Dateilänge)."""
    from backend.services.vollbackup import teile_infothek

    return teile_infothek


def _orte(daten_verz: Optional[Path], ziel_db_pfad: Optional[str]) -> tuple[Path, str]:
    from backend.core.config import settings

    ziel_db_pfad = str(ziel_db_pfad or settings.database_path)
    return (Path(daten_verz) if daten_verz is not None else Path(ziel_db_pfad).parent), ziel_db_pfad


def _pruefe_teil(teil: str) -> None:
    if teil not in TEILE:
        raise ValueError(f"Teil {teil!r} unbekannt")


def _vorschau_sync(teil: str, kennung: str, anlage_id: Optional[int], monate: Optional[list[str]], daten_verz: Path,
                   ziel_db_pfad: str, ziel_zeitzone: dict, mqtt: Optional[dict] = None) -> tuple[_Lage, dict]:
    lg = _lage(teil, kennung, anlage_id, daten_verz, ziel_db_pfad, ziel_zeitzone)
    lg.mqtt = mqtt or {}
    out = _kopf_der_antwort(lg)
    if teil != "einstellungen" and (lg.n is None or lg.lage["code"] not in pruefen.ERSETZEN - {"andere_anlage_gleiche_nummer"}):
        return lg, {**out, "zu_tun": False}             # nicht dieselbe Anlage — nichts zu vergleichen
    teil_ = {"monatswerte": lambda: _mw_vorschau(lg, monate), "infothek": lambda: _infothek()._i_vorschau(lg),
             "einstellungen": lambda: _e_vorschau(lg)}[teil]()
    if teil_.get("fehler"):
        out["ablehnungen"] = out["ablehnungen"] + teil_["fehler"]
        out["moeglich"] = False
    teil_["zu_tun"] = _zu_tun(teil, teil_)              # L2 9.12.2026: dieselbe Bedingung wie beim Zurückholen (Knopf, Sicherungs-Satz)
    return lg, {**out, **{k: v for k, v in teil_.items() if k != "fehler"}}


async def vorschau_teil(teil: str, kennung: str, *, anlage_id: Optional[int] = None, monate: Optional[list[str]] = None,
                        daten_verz: Optional[Path] = None, ziel_db_pfad: Optional[str] = None,
                        ziel_zeitzone: Optional[dict] = None) -> dict:
    """Die Vorschau eines Teils — nur lesend (``ValueError`` für einen unbekannten Teil, ``buehne.BuehneNichtGefunden`` ohne Bühne)."""
    from backend.core.laufzeit import zeitzone

    _pruefe_teil(teil)
    daten_verz, ziel_db_pfad = _orte(daten_verz, ziel_db_pfad)
    zz = ziel_zeitzone if ziel_zeitzone is not None else zeitzone()
    buehne.pfade(daten_verz, kennung)                   # ohne Bühne ⇒ BuehneNichtGefunden vor jedem weiteren Lesen
    mqtt = await _mqtt_stand(ziel_db_pfad) if teil == "einstellungen" else None
    _lg, out = await asyncio.to_thread(_vorschau_sync, teil, kennung, anlage_id, monate, daten_verz, ziel_db_pfad, zz, mqtt)
    return out


def _transaktion(lg: _Lage, monate: Optional[list[str]], jetzt: datetime) -> dict:
    """Plan gegen den heutigen Stand, dann eine Transaktion; Fremdschlüssel-Prüfung wie beim Zurückspielen."""
    con = _verbinde(lg.ziel_db_pfad, lg.p.db, schreibend=True)
    try:
        con.execute("BEGIN IMMEDIATE")
        vorher = rueckspiel._offene_verweise(con)
        teil = _plan_und_schreiben(con, lg, monate, jetzt)
        _protokoll(con, lg, teil, jetzt)
        offen = {t for t, *_ in rueckspiel._offene_verweise(con) - vorher}
        if offen:
            raise TeilFehler(f"Fremdschlüssel offen: {sorted(offen)}")
        con.execute("COMMIT")
        return teil
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def _plan_und_schreiben(con: sqlite3.Connection, lg: _Lage, monate: Optional[list[str]], jetzt: datetime) -> dict:
    if lg.teil == "monatswerte":
        gewaehlt, fehler = _mw_auswahl(_mw_plan(con, lg.n), monate)
        if fehler:
            raise TeilFehler(fehler[0]["text"])
        return {"monate": [e["monat"] for e in gewaehlt], **_mw_schreiben(con, lg, gewaehlt, jetzt)}
    if lg.teil == "infothek":
        ti = _infothek()
        return ti._i_schreiben(con, lg, ti._i_plan(con, lg.n))
    return _e_schreiben(con, _e_plan(con, lg.mqtt))


_AKTION = {"monatswerte": "Monatswerte aus dem Vollbackup zurückgeholt", "infothek": "Infothek aus dem Vollbackup zurückgeholt",
           "einstellungen": "Einstellungen aus dem Vollbackup zurückgeholt"}


def _protokoll(con: sqlite3.Connection, lg: _Lage, teil: dict, jetzt: datetime) -> None:
    kopf = lg.meta["kopf"]
    erstellt = datetime.fromisoformat(kopf["erstellt"]).strftime("%d.%m.%Y %H:%M")
    was = {"monatswerte": lambda: anzahl(len(teil["monate"]), "Monat", "Monate"),
           "infothek": lambda: anzahl(teil["eintraege"], "Eintrag", "Einträge"),
           "einstellungen": lambda: anzahl(len(teil["einstellungen"]), "Einstellung", "Einstellungen")}[lg.teil]()
    con.execute("INSERT INTO main.activity_log (timestamp, kategorie, aktion, erfolg, details, anlage_id) "
                "VALUES (?, 'backup_import', ?, 1, ?, ?)",
                (_stempel(jetzt), _AKTION[lg.teil], f"{was}, Stand vom {erstellt} (eedc {kopf.get('eedc_version') or '?'})", lg.n))


def _ergebnis_text(teil: str, erg: dict) -> str:
    if teil == "monatswerte":
        n = len(erg["monate"])
        return f"{anzahl(n, 'Monat', 'Monate')} aus dem Vollbackup zurückgeholt." if n else "Es gab nichts zurückzuholen."
    if teil == "infothek":
        foto = " und das Foto der Anlage" if erg["foto"] in ("ersetzt", "neu") else ""
        return f"{anzahl(erg['eintraege'], 'Infothek-Eintrag', 'Infothek-Einträge')}{foto} aus dem Vollbackup zurückgeholt."
    return f"{anzahl(len(erg['einstellungen']), 'Einstellung', 'Einstellungen')} der Installation aus dem Vollbackup zurückgeholt."


def _zu_tun(teil: str, vs: dict) -> bool:
    """Gibt es nach der Vorschau etwas zu schreiben? Sonst kein Sicherheits-Backup und keine Protokollzeile."""
    if teil == "monatswerte":
        return bool(vs["gewaehlt"])
    if teil == "infothek":
        return any(e["zustand"] != "gleich" for e in vs["eintraege"]) or vs["foto"]["zustand"] in ("ersetzt", "neu")
    return any(e["zustand"] == "aus_backup" for e in vs["einstellungen"])


_SPERRE: Optional[asyncio.Lock] = None


def _sperre() -> asyncio.Lock:
    global _SPERRE
    if _SPERRE is None:
        _SPERRE = asyncio.Lock()
    return _SPERRE


def _ausfuehren_sync(teil: str, kennung: str, anlage_id: Optional[int], monate: Optional[list[str]], daten_verz: Path,
                     ziel_db_pfad: str, ziel_zeitzone: dict, jetzt: datetime, mqtt: Optional[dict] = None) -> dict:
    from backend.services.vollbackup import sicherheit

    lg, vs = _vorschau_sync(teil, kennung, anlage_id, monate, daten_verz, ziel_db_pfad, ziel_zeitzone, mqtt)
    if not vs["moeglich"]:
        return {"status": "abgelehnt", "gruende": vs["ablehnungen"]}
    if not _zu_tun(teil, vs):
        return {"status": "nichts_zu_tun", "teil": teil, "anlage_id": lg.n, "text": vs["text"]}
    sb = None
    if teil != "einstellungen" or lg.ziel_anlagen:
        sb = sicherheit.sichere(ziel_db_pfad, daten_verz, lg.n, jetzt, raeumen=False)
    try:
        erg = _transaktion(lg, monate, jetzt)
    except BaseException:                               # NM-4: der Stand ist unverändert — die eigene Sicherung trägt nichts Neues
        if sb:
            (sicherheit.ordner(daten_verz) / sb["name"]).unlink(missing_ok=True)
        raise
    if sb:
        _nach_dem_commit("Sicherungen aufräumen", sicherheit.raeume, daten_verz)   # die letzten drei — erst nach einem gelungenen Teil
    return {"status": "zurueckgeholt", "teil": teil, "anlage_id": lg.n, "sicherheits_backup": sb, **erg,
            "text": _ergebnis_text(teil, erg) + (" Vorher hat eedc den heutigen Stand gesichert." if sb else "")}


async def zurueckholen(teil: str, kennung: str, *, anlage_id: Optional[int] = None, monate: Optional[list[str]] = None,
                       daten_verz: Optional[Path] = None, ziel_db_pfad: Optional[str] = None,
                       ziel_zeitzone: Optional[dict] = None, jetzt: Optional[datetime] = None) -> dict:
    """Einen Teil zurückholen. Antwort ``{status: "zurueckgeholt" | "nichts_zu_tun" | "abgelehnt" | "gescheitert", …}``; beim Teil
    «Einstellungen» danach der Neustart (``neustart``: ausgelöst mit ``kennung``; eine erkennbare Ablehnung nennt danach
    ``GET /ergebnis`` mit dem Weg, L2 9.12.2026)."""
    from backend.core import vorhalten
    from backend.core.laufzeit import zeitzone
    from backend.services.vollbackup import auftrag

    _pruefe_teil(teil)
    daten_verz, ziel_db_pfad = _orte(daten_verz, ziel_db_pfad)
    zz = ziel_zeitzone if ziel_zeitzone is not None else zeitzone()
    jetzt = jetzt or auftrag.UHR()
    buehne.pfade(daten_verz, kennung)                   # ohne Bühne ⇒ BuehneNichtGefunden (404), nicht «gescheitert»
    async with _sperre():
        try:
            mqtt = await _mqtt_stand(ziel_db_pfad) if teil == "einstellungen" else None
            out = await asyncio.to_thread(_ausfuehren_sync, teil, kennung, anlage_id, monate, daten_verz,
                                          ziel_db_pfad, zz, jetzt, mqtt)
        except buehne.BuehneNichtGefunden:
            raise
        except Exception as e:  # noqa: BLE001 — NM-8: jede Ausnahme im Teil endet als «gescheitert»; Rollback ist geschehen
            logger.warning("Vollbackup: Teil %s gescheitert (%s)", teil, type(e).__name__, exc_info=True)
            return {"status": "gescheitert", "text": GESCHEITERT, "technisch": {"grund": type(e).__name__, "text": str(e)[:300]}}
    if out["status"] != "zurueckgeholt":
        return out
    _nach_dem_commit("vorgehaltene Antworten verwerfen", vorhalten.quell_ereignis, out["anlage_id"])
    if teil == "einstellungen" and out["einstellungen"]:
        out["neustart"] = _neustart()
        out["text"] += " eedc startet neu, damit sie gelten."
    return out


def _nach_dem_commit(was: str, fn, *args) -> None:
    """R3: nach dem Commit ist der Teil zurückgeholt — ein Fehler danach (Aufräumen, Verwerfen) ändert das nicht; eine Log-Zeile."""
    try:
        fn(*args)
    except Exception as e:  # noqa: BLE001 — der Stand ist geschrieben; nichts darf ihn als «gescheitert» melden
        logger.warning("Vollbackup: Teil zurückgeholt, aber «%s» scheiterte (%s)", was, type(e).__name__, exc_info=True)


def _neustart() -> dict:
    """L2 9.12.2026 (P1, wie beim Ganzen): der Neustart geht nach der Antwort hinaus (``auftrag.neustart_absetzen``) und gilt als
    ausgelöst; lehnt der Supervisor ihn erkennbar ab, nennt ``GET /ergebnis`` den Satz ``NEUSTART_ABGELEHNT`` unter der
    ``kennung`` dieser Antwort."""
    from backend.services.vollbackup import auftrag

    kennung = secrets.token_urlsafe(9)
    auftrag.neustart_absetzen(lambda _r: auftrag.teil_neustart_abgelehnt(kennung, NEUSTART_ABGELEHNT))
    return {"erfolg": True, "kennung": kennung}


async def zuordnungen(kennung: str, *, anlage_id: Optional[int] = None, daten_verz: Optional[Path] = None,
                      ziel_db_pfad: Optional[str] = None) -> dict:
    """G-4: die gesicherten Zuordnungen je Feld gegen heute — nur lesend (``teile_zuordnungen.py``)."""
    from backend.services.vollbackup import teile_zuordnungen

    daten_verz, ziel_db_pfad = _orte(daten_verz, ziel_db_pfad)
    return await asyncio.to_thread(teile_zuordnungen.zuordnungen_lesen, kennung, anlage_id, daten_verz, ziel_db_pfad)
