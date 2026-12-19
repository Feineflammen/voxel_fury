# Rechteprüfung für VOXEL FURY – Windows-Export

Stand 19. Dezember 2026. Die Prüfung umfasst die vorhandenen Projektunterlagen, die verwendeten Assets und die Laufzeitabhängigkeiten. Der Nutzer hat den Spielnamen VOXEL FURY und das Icon festgelegt.

## Spielname

Der bisherige Arbeitsname Memecraft wird durch **VOXEL FURY** ersetzt. Die Suche nach dem neuen exakten Titel auf öffentlich indexierten Spieleseiten ergab keinen eindeutig gleichnamigen veröffentlichten Titel. Es gibt jedoch ein ähnlich benanntes Weltraumspiel (*Voxel Space Fury*) sowie eine öffentliche Erwähnung der Wortfolge *Voxel Fury* in einem Entwicklungsbeitrag. Diese Webrecherche ersetzt keine vollständige Marken- und Titelschutzrecherche. Für die endgültige öffentliche Freigabe ist die Namensfrage daher gesondert zu prüfen.

- [Voxel Space Fury](https://phoenixnoir-labs.itch.io/voxel-space-fury)
- [Öffentliche Erwähnung der Wortfolge](https://www.reddit.com/r/WebGames/comments/1r5z5xh/pixel_perfect_sandbox_game_what_happens_when_you/)
- [DPMA – Marken recherchieren](https://www.dpma.de/recherchieren/schutzrechte-recherchieren/marken-recherchieren)

## Musik

Die elf im Ordner Musik vorhandenen MP3-Dateien haben passende Mureka-Ownership-Certificates vom 5. November 2026. Die Zertifikate weisen die jeweiligen Rechte am generierten Titel dem Nutzer zu. Die verwendeten sieben Stücke sind in `systems/music.py` hinterlegt.

| Titel | Zertifikat vorhanden |
|---|---|
| Hauptmusik / Erkundung | Ja |
| Nacht / Höhlen | Ja |
| Ozean / Tauchen | Ja |
| Vulkan (neu) | Ja |
| Schattenwelt / Riss | Ja |
| Döner-Flug (3 Döner) | Ja |
| Döner-Speed (1 Döner) | Ja |

Die vier übrigen, zurzeit ungenutzten Stücke haben ebenfalls Zertifikate. Die Originalbelege bleiben wegen der darin enthaltenen persönlichen Daten im Spielprojekt. Die Musik wird in den Veröffentlichungscredits als mit Mureka generierte Musik bezeichnet. Die Originaldateien bleiben erhalten.

- [Mureka-Nutzungsbedingungen, Mai 2026](https://www.mureka.ai/static/terms-20260513.pdf)
- [Mureka – kommerzielle Nutzung](https://www.mureka.ai/blog_en/can-you-use-mureka-songs-commercially.html)

## Geräusche und Grafik

- Die Geräuschwerk-Synthese enthält mehrere MIT-lizenzierte Codekomponenten sowie CC0-Rezepte bzw. Sounds. Die vollständigen im Projekt vorhandenen Urheber- und Lizenzhinweise in `Geräusche/LIZENZEN.txt` müssen mit der JS-Datei weitergegeben werden.
- Der Nutzer hat für `angel.png` und `döner.png` die Veröffentlichungsrechte bestätigt.
- Die meisten übrigen Spieltexturen, Gegenstände und Modelle erzeugt der eigene Python-Code. Verwendete Ursina-Assets und Schriften behalten ihre mitgelieferten Lizenzhinweise.
- Als endgültiges Icon wird die vom Nutzer im Exportordner bereitgestellte Datei „Fliegendes Schäfchen über der Voxelwelt.png“ verwendet. Sie wird als Icon.png und als mehrstufiges Windows-Icon eingebunden. Der Nutzer hat die Veröffentlichungsrechte auch an diesem Bild bestätigt.

## Laufzeit und Paketierung

| Komponente | Installierte Version | Lizenz / Behandlung |
|---|---|---|
| CPython | 3.13 | PSF-Lizenz und enthaltene Drittanbieterhinweise |
| Ursina | 8.3.0 | MIT, einschließlich mitgelieferter Asset- und Font-Hinweise |
| Panda3D | 1.10.16 | BSD-3-Clause, Drittanbieter separat prüfen |
| Pillow | 11.1.0 | MIT-CMU und enthaltene Bibliothekslizenzen |
| NumPy (falls im Bundle enthalten) | 2.2.3 | BSD und enthaltene Bibliothekslizenzen |
| Panda3D-GLTF / SimplePBR | 1.3.0 / 0.13.1 | BSD-3-Clause, falls eingebunden |
| Screeninfo / Pyperclip / SSWG | 0.8.1 / 1.9.0 / 4.3.0 | MIT / BSD / MIT, falls eingebunden |
| PyInstaller | 6.18.0 | GPL mit Ausnahme für erzeugte Executables |
| Node.js | 24.14.1 | MIT und die mitgelieferten Drittanbieter-Lizenzen |

Die Python-Paketlizenzen sind im Exportordner Lizenzen zusammengeführt. Der Abgleich des PyInstaller-Bundles ergab zusätzlich PyYAML 6.0.2 (MIT), charset-normalizer 3.4.1 (MIT), defusedxml 0.7.1 (PSFL), threadpoolctl 3.6.0 (BSD-3-Clause), psutil 7.2.2 (BSD-3-Clause), packaging 24.2 und pywin32 311 (PSF).

Der Export nutzt OpenAL Soft und enthält die sieben Musikstücke ausschließlich in Ogg Vorbis. FMOD, das FFmpeg-Plugin sowie die dazugehörigen Codec-DLLs sind im fertigen Spielordner ausgeschlossen und der Ausschluss wurde geprüft. Die verwendeten Ursina-Demo-Musikstücke und nicht benötigten Beispielgrafiken bleiben ebenfalls außen vor.

Für das als Teil des Panda3D-Audioplugins ausgelieferte OpenAL Soft 1.19.1 und Panda3D 1.10.16 sind die passenden Quellcodearchive und Original-Lizenztexte beigelegt. Für Eigen 3.2.10 ist ebenfalls ein passendes Quellcodearchiv enthalten. Die Lizenz aus dem originalen NVIDIA-Cg-3.1-Toolkit wurde extrahiert und die Cg-Binärdateien stimmen per SHA-256 mit den installierten Runtime-DLLs überein. Für Node.js 24.14.1 ist der vollständige Lizenztext einschließlich Drittanbieterhinweisen enthalten. Hinweise zu den Bibliotheken und Quellcodearchiven stehen unter Lizenzen/HINWEISE.md.

Das offizielle vollständige Windows-Drittanbieterarchiv von Panda3D war trotz zweier Netzwerkversuche nicht abrufbar. Die Lizenztexte der identifizierten enthaltenen Bibliotheken wurden aus ihren Upstream-Projekten beschafft. Der vollständige versionsgenaue Abgleich aller statisch eingebundenen Komponenten bleibt deshalb ein offener Punkt für die endgültige öffentliche Freigabe.

- [Panda3D-Lizenz](https://www.panda3d.org/license/)
- [Panda3D-Drittanbieter-Lizenzen](https://docs.panda3d.org/1.10/python/distribution/thirdparty-licenses)
- [NVIDIA Cg Redistributables](https://developer.nvidia.com/cg-toolkit-archive)
- [PyInstaller-Lizenzausnahme](https://pyinstaller.org/en/stable/license.html)
- [Node.js 24.14.1 – Lizenztexte](https://github.com/nodejs/node/blob/v24.14.1/LICENSE)

## Windows-Export

Das bereitgestellte Icon ist als `Icon.png` und mehrstufiges Windows-EXE-Symbol eingebunden. Die austauschbare `geraeuschwerk.js` liegt neben der EXE. Der Export enthält einen Node-Runtime-Ordner und den Quellcode als separate ZIP-Datei. Persönliche Spielstände, private Musikzertifikate und persönliche Einstellungen bleiben im Entwicklungsprojekt.

Die gebaute Windows-x64-EXE wurde mit ihrem realen Menü und einer frisch erzeugten Testwelt im Offscreen-Modus gestartet. Der Test hat die externe Klangdatei, 241 Klangplätze, alle sieben Vorbis-Musikstücke, 21 erzeugte Chunks und die native Chunk-Beschleunigung bestätigt. Die Anwendung hat ein eingebettetes Windows-Icon. Sie wird als lokaler Veröffentlichungskandidat bereitgestellt. Eine Lizenz für die Weiterverwendung des eigenen Spielquellcodes wurde noch nicht festgelegt.

Die endgültige Markenfreigabe und die Lizenzpflichten der tatsächlich enthaltenen Engine-Drittanbieter-Bibliotheken sind vor einer öffentlichen Veröffentlichung zu klären.
