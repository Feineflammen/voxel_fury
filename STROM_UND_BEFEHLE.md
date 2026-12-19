# Strom und Befehle

## Taschenlampe und erster Stromkreis

Die Taschenlampe muss gecraftet werden. Sie braucht eine **aufgeladene
Energiezelle** im Inventar. **V** oder Rechtsklick mit der Taschenlampe schaltet
sie um. Eine volle Zelle enthält 300 J und reicht bei 0,5 W für zehn Minuten.
Neu gecraftete Zellen sind leer und lassen sich beliebig oft aufladen.

1. Kupfererz und Kohle zu Kupfer verarbeiten, daraus Kupferdraht und Platinen
   herstellen. Alle Rezepte stehen im Inventar unter „Rezepte“.
2. Ein Solarpanel, Kabel, einen Akkublock und eine Ladestation craften.
3. Die Geräte so platzieren, dass sie sich über Blockseiten berühren; Kabel
   verlängern die Verbindung auch nach oben oder unten.
4. Das Solarpanel draußen aufstellen. Es erzeugt nur tagsüber unter freiem
   Himmel Strom. Auch Glas und Blätter über dem Panel blockieren die Sonne.
5. Mit einer Energiezelle im Inventar bis auf drei Blöcke an die versorgte
   Ladestation herangehen. Die Ladung erscheint im HUD.

Beispiel für eine Reihe nebeneinander platzierter Blöcke:

```text
Solarpanel — Kabel — Akkublock — Kabel — Ladestation
```

## Geräte

| Gerät | Funktion |
| --- | --- |
| Solarpanel | Bis 8 W am Tag bei freiem Himmel; Wolken und Sonnenfinsternisse reduzieren die Leistung. |
| Kohlegenerator | Rechtsklick mit Kohle im Inventar: jede Kohle liefert 120 Sekunden lang 12 W. Funktioniert nachts und unter Dächern. |
| Akkublock | Speichert bis zu 1200 J Überschuss und versorgt das Netz bei fehlender Erzeugung. |
| Kabel | Verbindet benachbarte Geräte über alle sechs Seiten. |
| Stromschalter | Rechtsklick trennt oder verbindet den Stromkreis. Parallele Kabel können einen ausgeschalteten Schalter überbrücken. |
| Elektrische Lampe | Verbraucht 2 W und beleuchtet die Umgebung. Ohne Strom bleibt sie dunkel. |
| Ladestation | Lädt mitgeführte Energiezellen in drei Blöcken Reichweite mit bis zu 6 W. |
| Elektrische Heizung | Verbraucht 4 W und wärmt Spieler in vier Blöcken Reichweite gegen Kondensatkälte. |
| Energiemessgerät | Rechtsklick zeigt Erzeugung, Verbrauch und gespeicherte Energie des angeschlossenen Netzes. |

Ein Rechtsklick auf Akkus, Solarpanels und Ladestationen zeigt ebenfalls den
Netzstatus, wenn ein Gegenstand statt eines Blocks ausgewählt ist. Mit einem
ausgewählten Block baut Rechtsklick direkt an diese Geräte an.
**Umschalt + Rechtsklick** mit einem Block platziert auch an bedienbaren
Geräten wie Schaltern und Generatoren, ohne sie dabei zu betätigen.
Kabel und andere schmale Bauteile lassen sich an allen sechs Seiten erweitern.

Akkuladung, Generatorbrennstoff und Schalterstellungen werden pro
Dimension gespeichert. Mitgeführte Energiezellen behalten ihre Ladung beim
Speichern und beim Dimensionswechsel. Stromnetze laufen in geladenen Chunks.
Abgebaute Akkublocks verlieren ihre gespeicherte Energie.

Normale Laternen und Seelaternen brauchen keinen Strom. Beide beleuchten jetzt
auch benachbarte Blöcke; feste Wände verhindern die Lichtausbreitung. Die
Seelaterne erzeugt kühles Licht, die Laterne warmes Licht.

## Chat und Befehle

Beim Erstellen einer Welt zuerst den Spielmodus wählen, dann **Cheats: AN/AUS**
einstellen und mit **Welt erstellen** bestätigen. Meme-Schöpfer und Döner Deluxe
schalten Cheats bei der Moduswahl automatisch an; Döner-Überleben schaltet sie
standardmäßig aus. Vor dem Erstellen lässt sich der Schalter in jedem Modus
ändern. Die Auswahl gilt für diese Welt und bleibt beim Speichern, Laden und
Dimensionswechsel erhalten. Ein späterer `/gamemode`-Wechsel ändert sie nicht.
Bereits vorhandene Welten behalten ihren bisherigen Zugriff auf Befehle.

Bei ausgeschalteten Cheats sind Spielbefehle einschließlich `/locate`, `/give`
und `/tp` gesperrt. Normaler Chat sowie `/help`, `/save` und `/debug` bleiben verfügbar.

**T** öffnet den Chat; **/** öffnet ihn direkt mit einem Schrägstrich.
**Enter** führt die Zeile aus. **Pfeil hoch/runter** holt vorherige Eingaben,
**Esc** schließt den Chat. Während der Eingabe pausiert das Spiel und
Spielaktionen sind gesperrt. Normale Texte erscheinen lokal im Chat.

| Beispiel | Wirkung |
| --- | --- |
| `/help` | Liste der Befehle |
| `/debug` | Leistungsmessung im laufenden Spiel starten oder beenden |
| `/weather clear 240` | Klares Wetter für 240 Spielsekunden |
| `/weather storm` | Gewitter; auch `cloudy`, `rain` und `fog` möglich |
| `/time set day` | Tageszeit; auch `noon`, `night`, `midnight` |
| `/time set 18:30` | Uhrzeit setzen |
| `/time set 6000` | Zeit als Wert von 0 bis 23999 setzen |
| `/time query` | Aktuelle Zeit abfragen |
| `/gamemode creative` | Kreativmodus; `survival` für Überleben |
| `/give solar_panel 4` | Vier Solarpanels erhalten; englische Blocknamen oder IDs verwenden |
| `/give flashlight` | Taschenlampe erhalten; benötigt trotzdem eine geladene Energiezelle |
| `/tp 100 120 -50` | Zu freien Zielkoordinaten teleportieren |
| `/tp ~ ~10 ~` | Zehn Blöcke nach oben teleportieren |
| `/spawn` | Zu einem sicheren Weltstartpunkt zurückkehren |
| `/heal` | Leben, Sättigung und Wärme wiederherstellen |
| `/seed` | Weltseed anzeigen |
| `/locate` | Suchziele und Schreibweise anzeigen |
| `/locate village` | Das nächste Dorf im Suchradius finden; auch `dorf` möglich |
| `/locate city` | Die nächste Stadt in einer neu erstellten Welt finden; auch `stadt` möglich |
| `/locate structure shipwreck` | Das nächste Schiffswrack finden |
| `/locate biome cherry_grove` | Einen Kirschhain in der Umgebung finden |
| `/save` | Aktuelle Welt speichern |
| `/power` | Erzeugung, Verbrauch, Akku- und Energiezellenladung anzeigen |
| `/gamerule daylightcycle false` | Automatischen Tageslauf anhalten |
| `/gamerule weathercycle false` | Automatische Wetterwechsel anhalten |

Mit `true` werden die beiden Zyklen wieder aktiviert. Diese Regeln werden
gespeichert. `/wetter`, `/zeit`, `/spielmodus` und `/hilfe` funktionieren als
deutsche Befehlsnamen ebenfalls.

`/locate` sucht bis zu 2048 Blöcke weit in der aktuellen Dimension, auch in
noch nicht besuchten Gebieten. Die Ausgabe enthält Koordinaten und Entfernung.
Der passende `/tp`-Befehl steht danach in der Eingabezeile. Bestätige ihn mit
**Enter**. Das Spiel lädt zuerst das Gelände rund um das Ziel und versetzt
dich anschließend. Während des Ladens bricht **Esc** den Teleport ab.
Weitere Bauwerke sind `ocean_ruins`, `desert_shrine`, `watchtower`,
`abandoned_cabin`, `rift_sanctum` und `sunken_sanctum`. Kurzeingaben wie
`/locate shipwreck` oder `/locate desert` funktionieren ebenfalls.
Biome werden auf einem Raster von 32 Blöcken gesucht; sehr kleine Bereiche
können dabei übersehen werden. Bei Wasserbiomen liegt die Zielhöhe über Wasser.
Die Suche lädt keine Chunks und verändert keine gespeicherten Blöcke.

`/debug` starten, den Chat schließen und erst stehen, dann über die betroffene
Strecke laufen. `/debug stop` zeigt durchschnittliche FPS und 1%-Low für Stand
und Bewegung. Der Textbericht im Ordner `debug_reports` enthält die gemessenen
Zeiten pro Spielsystem und die langsamsten Einzelbilder samt Position.
`/debug status` zeigt Zwischenwerte. Chat und Pause fließen nicht in die
Messung ein.

## Wasser und Tiefsee

Korallen enthalten jetzt Wasser, auch in ihrer lila Variante. Sie werden unter
Wasser platziert und hinterlassen beim Abbau ihre Wasserquelle. Der
Unterwassernebel wird mit der Entfernung und Tiefe dichter. Die Tiefsee entsteht
aus mehreren verzerrten Landschaftsmustern und bildet unregelmäßige Becken und
längliche Gräben statt überwiegend runder Senken.

## Prüfen

```text
python -m unittest discover -s tests -p test_*.py
python tests/electric_smoke.py
python tests/ocean_smoke.py
```

Der Strom-Rendertest vergleicht die Helligkeit umliegender Bodenblöcke vor und
nach dem Aufstellen von Laternen. Er prüft außerdem einen geschalteten
Stromkreis, Laden und Entladen einer Taschenlampenzelle, Chatbefehle mit Enter
und das Speichern/Laden der elektrischen Zustände.
