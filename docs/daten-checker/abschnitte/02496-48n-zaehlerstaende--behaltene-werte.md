<!-- anker: 48n-zaehlerstaende--behaltene-werte -->
### 4.8n Zählerstände – Behaltene Werte nach einem Sensorwechsel <a name="48n-zaehlerstaende--behaltene-werte"></a>

Bekommt ein Feld einen anderen Sensor in Home Assistant und bleiben die Werte von davor («Bisherige Werte bleiben» im Dialog,
oder beim Update von selbst), zeigt eedc ab dem Beginn der Statistik des zugeordneten Sensors dessen Werte; die Werte davor
behält eedc, wie sie sind. Diese Kategorie sagt je solchem Feld, was gilt: ab wann der Sensor zählt und woher die Werte davor
stammen, ob dieselbe Menge zugleich in einem zweiten Feld zählt, welche Tage eedc wegen der behaltenen Werte nicht neu bildet,
und ob eedc auf die Statistik eines Sensors wartet, die Home Assistant nicht führt (Handbuch Einstellungen, Abschnitt 7
«Datenquellen»).
