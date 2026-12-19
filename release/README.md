# VOXEL FURY – Windows-Build

Voraussetzungen sind Windows x64, CPython 3.13, Node.js 24.14.1 sowie FFmpeg mit Vorbis-Encoder. Die Python-Abhängigkeiten stehen in der requirements.txt des Quellcodearchivs. Für den Build wird zusätzlich PyInstaller 6.18.0 benötigt.

Mit `python release/build_windows.py` werden die Musikstücke nach Ogg Vorbis umgewandelt und die Anwendung in `build/release/dist/VOXEL FURY` gepackt. Der vollständige Ausgabeordner wird zum Spielen benötigt. Die ausgewählte Icon.png liegt im Projektstamm. Das Skript erzeugt daraus für die EXE ein ICO mit mehreren Auflösungen. Die optionale native Chunk-Erweiterung lässt sich vorab nach der Anleitung in native/README.md erneut bauen.

Die Datei geraeuschwerk.js und die mitgelieferte Node-Runtime liegen neben der EXE. Ein neuer Geräuschwerk-Export mit kompatiblen Klangnamen lässt sich bei geschlossenem Spiel austauschen.

Die Lizenzdateien im Ordner release/licenses gehören zum Quellcodearchiv. Alternativ sucht der Builder sie in build/release/licenses. Wenn eine andere Node.js-Version verwendet werden soll, müssen ihre Lizenztexte bzw. Drittanbieterhinweise entsprechend ausgetauscht werden.

Für einen Engine-Test kann die erzeugte EXE mit `--release-smoke Ergebnis.json` gestartet werden. Der Test lädt die externe Klangdatei und alle sieben Musikstücke und erzeugt eine temporäre Testwelt. Die Ergebnisse stehen in der JSON-Datei.
