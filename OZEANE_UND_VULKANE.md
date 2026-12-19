# Ozeane und Vulkane

Die Welt enthält große Ozeanbecken mit flachen Küsten, Korallenriffen,
Kelpwäldern, Tiefsee und Unterwasservulkanen. Vulkanberge entstehen auch an Land.
Die Landschaften werden aus dem Weltseed erzeugt; gespeicherte Blockänderungen
werden beim Laden darübergelegt. Der direkte Startbereich bleibt von der neuen
Ozeanabsenkung ausgespart.

## Tauchen und Meerestiere

Unter Wasser färbt ein Shader die Welt blau; mit zunehmender Tiefe sinkt die
Sichtweite. Entscheidend ist die Kameraposition: Füße im Wasser lösen den Effekt
noch nicht aus. Im Überleben reichen die Luftreserven 5 Sekunden. An der
Oberfläche füllen sie sich wieder. Ein Taucherhelm im Inventar verlängert die
Tauchzeit auf ungefähr 11 Sekunden. Ohne Luft verliert man zwei Lebenspunkte
pro Sekunde. Sobald der Kopf wieder in der Luft ist, ist die Luftreserve voll.

Fische und Rifffische schwimmen in kleinen Gruppen und fliehen vor dem Spieler.
Quallen pulsieren und können bei Berührung stechen. Tintenfische, Rochen,
Schildkröten, Krabben und Tiefsee-Anglerfische haben eigene Körper und Bewegungen.
Krabben bleiben am Meeresboden. Anglerfische bleiben höchstens acht Blöcke über
dem Boden und mindestens 20 Blöcke unter dem Meeresspiegel. Aale beißen für zwei
Lebenspunkte; Zitteraale verursachen im Wasser vier Lebenspunkte Schaden bis
2,2 Blöcke Entfernung. Beide können alle 1,5 Sekunden angreifen.
Die Lebensräume bestimmen die Tierarten.
Linksklick greift anvisierte Tiere an; Fische liefern Nahrung, Krabben Perlen.
Kelp lässt sich zu Nahrung verarbeiten und auf festem Untergrund unter Wasser
wieder anpflanzen. Perlmuscheln liefern beim Verarbeiten ebenfalls Perlen.

## Boote und Bauen

- Boot: 5 Holzplanken einer Sorte und 2 Stöcke. Rechtsklick auf eine freie
  Wasserfläche setzt es aus; Rechtsklick aufs Boot lässt dich einsteigen.
- Im Boot: W/S rudern, A/D lenken, Shift aussteigen. Linksklick auf ein leeres
  Boot nimmt es wieder ins Inventar. Positionen werden pro Dimension gespeichert.
  In F5 sitzt die Figur mit ausgestreckten Beinen im Boot; die Kamera sitzt tiefer.
- Türen: 6 Eichenplanken und 1 Eisenbarren ergeben 2 Türen. Die Ausrichtung folgt
  beim Platzieren der Blickrichtung. Rechtsklick öffnet oder schließt sie.
- Falltüren: 4 Eichenplanken und 1 Eisenbarren ergeben 2 Falltüren.
  Beim Platzieren bestimmt deine Blickrichtung das Scharnier. Die Falltür
  klappt an der dir zugewandten Kante nach oben.
- Ergänzend gibt es Zäune, Zauntore, Leitern, halbe Holzstufen, Steintreppen,
  Laternen und Meereslaternen. Rezepte stehen im Inventar unter „Rezepte“.
- Türen belegen zwei Blöcke; beide Hälften gehören zusammen. Türen und Falltüren
  prüfen vor dem Schließen, ob der Spieler im Weg steht. Ihre sichtbaren Formen
  werden auch für Kollisionen und das Anvisieren verwendet.

## Strukturen und der neue Dimensionszugang

An Land entstehen verlassene Hütten, Wachtürme und Wüstenschreine. Unter Wasser
liegen Schiffswracks und überwachsene Ruinen. Schatzkisten öffnen sich per
Rechtsklick und liefern einmalig Metalle, Perlen und einen Meme-Kristall.

Sehr selten entstehen Rissheiligtümer an Land oder versunkene Heiligtümer. Sie
besitzen vier Reliktsäulen, einen Obsidianbogen und einen Risssockel. Nur der
ursprüngliche Sockel an diesem Ort akzeptiert eine Rissscherbe.

Eine Rissscherbe kostet:

| Material | Anzahl |
| --- | ---: |
| Diamanten | 12 |
| Smaragde | 8 |
| Goldbarren | 16 |
| Meme-Kristalle | 8 |
| Perlen | 8 |
| Schwefel | 12 |
| Antike Relikte | 2 |
| Obsidian | 8 |

Antike Relikte stammen von den Säulen; Schwefelerz findet sich an Vulkanen.
Mit der Scherbe in der Hand den Sockel rechts anklicken. Der Obsidianbogen muss
vollständig sein. Die Scherbe wird bei erfolgreicher Aktivierung verbraucht.
Danach führt der lila Bogen in die Schattenwelt. Der passende Rückweg öffnet sich
ebenfalls und bleibt gespeichert. Der bisherige Riss an der Weltgrenze bleibt
als weiterer Zugang verfügbar.

## Lava und Ausbrüche

Vulkane besitzen Basaltkegel, Magma, Schwefelerz und Lavakrater. Sie grollen vor
einem Ausbruch und werden alle zwei bis gut drei Minuten für ungefähr 14 Sekunden
aktiv. An Land schleudern sie glühende Brocken und lassen echte Lava über den
Krater laufen. Unter Wasser entstehen aufsteigende Ausbruchswolken und neue
Lavastellen, die im Meer erstarren.

Lava fließt langsamer als Wasser und seitlich höchstens drei Blöcke weit. Wasser
kühlt Lavaquellen zu Obsidian und fließende Lava zu Basalt. Leere Eimer nehmen
Lava auf; Lavaeimer setzen sie wieder aus. Lava, Magmaboden und Vulkanbrocken
verursachen im Überleben Schaden.

Mit der Kamera in Lava werden Sicht und Nebel orange. Vulkanbomben fliegen mit
15 Blöcken pro Sekunde seitwärts und werden mit 22 Blöcken pro Sekunde nach oben
geschleudert, sodass sie über den Kraterrand hinausfliegen.

## Welthöhe und Schutz

Land und Meeresspiegel liegen 30 Blöcke höher. Die tiefsten Ozeanbecken reichen
weiterhin bis Y=2; die Küsten gehen fließend in die Tiefsee über. Beim Laden alter
Welten werden Blockänderungen, Spieler, Tiere und Boote in beiden Dimensionen
passend angehoben. Beim Abbauen unter Wasser werden benachbarte Wasserquellen
auch ohne festen Boden aktiv und füllen die entstandenen Hohlräume.

Der lila Döner gibt weiterhin 30 Sekunden Frost- und Fallschutz. Zusätzlich
halbiert er in dieser Zeit jeden anderen Schaden, einschließlich Lava,
Ertrinken, Angriffen und Hunger.

## Prüfung

`python -m unittest discover -s tests -q` prüft Spielregeln und Speicherstände.
`python tests/ocean_smoke.py` rendert die neuen Landschaften und prüft Shader,
Tiere, Ausbrüche, Portalaktivierung, Bootbewegung und Gebäudeteile ohne eine
gespeicherte Spielwelt zu öffnen.
