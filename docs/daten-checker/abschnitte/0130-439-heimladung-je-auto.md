<!-- anker: 439-heimladung-je-auto -->
#### 4.3.9 E-Auto + Wallbox – Heimladung je Auto <a name="439-heimladung-je-auto"></a>

Greift nur, wenn eine **private Wallbox** existiert — außer dem Befund zur Zuordnung an «Heim: PV»/«Heim: Netz», der
jedes private E-Auto betrifft. Die Wallbox ist die **Summe** aller Ladungen an ihr; trägt ein Auto einen eigenen Wert
(«Heim: gesamt», gespeicherte «Heim: PV»/«Heim: Netz», auch 0), zählt dieser für das Auto, der Rest der Wallbox geht an
die privaten Autos ohne eigenen Wert ([Bedienung §3.5](HANDBUCH_BEDIENUNG.md#35-e-auto)). Dass Wallbox **und** Auto
Heimladung tragen, ist damit der Normalfall und wird nicht gemeldet. Geprüft wird das Fenster der letzten 12 Monate; mit einem
Ladezähler je Auto vergleicht der Checker die Summe seiner Ladevorgänge im Monat — ein Ladevorgang über den Monatswechsel
löst deshalb keinen Befund aus. Zwei Befunde gelten der Fahrzeugart: ein Plug-in-Hybrid ohne elektrisch gefahrene
Kilometer bekommt vom Rest nichts, wenn ein anderes Auto Kilometer hat — seine Ladung steht dann dort; ein Gastfahrzeug ist
nie Empfänger des Rests und zählt nur mit einer Zahl an «Heim: gesamt».

---
