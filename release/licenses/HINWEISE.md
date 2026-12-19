# Bibliotheks- und Quellcodehinweise

## Geräusche und Musik

Die mitgelieferte Datei Geraeuschwerk.txt enthält die Rechtehinweise der austauschbaren JavaScript-Klangdatei. Die sieben Instrumentalstücke wurden mit Mureka generiert. Alle Titel sind im Entwicklungsprojekt durch Ownership Certificates dokumentiert.

## Panda3D und OpenAL

- Panda3D 1.10.16 – vollständiger Upstream-Quellcode (GitHub-Tag v1.10.16) in Panda3D-1.10.16-source.tar.gz. [Veröffentlichung](https://github.com/panda3d/panda3d/releases/tag/v1.10.16)
- OpenAL Soft 1.19.1 – passender vollständiger Upstream-Quellcode in OpenAL-Soft-1.19.1-source.tar.gz. Der Original-Lizenztext aus diesem Archiv liegt als OpenAL-Soft-1.19.1-LICENSE.txt bei. [Upstream](https://github.com/kcat/openal-soft/tree/openal-soft-1.19.1)
- Eigen 3.2.10 – Upstream-Quellcode und Original-Lizenzdateien. [Upstream](https://gitlab.com/libeigen/eigen)
- Die Audio-Implementierung liegt in der separat austauschbaren Datei `_internal/panda3d/libp3openal_audio.dll`. Zum eigenen Wiederaufbau des Plugins mit einer geänderten OpenAL-Bibliothek stehen die Panda3D- und OpenAL-Quellen sowie die [Panda3D-Build-Anleitung](https://docs.panda3d.org/1.10/cpp/introduction/building-from-source) zur Verfügung. Die benötigten Windows-Drittanbieter-Builddateien werden vom Panda3D-Projekt als [Tools-Archiv](https://www.panda3d.org/download/panda3d-1.10.16/panda3d-1.10.16-tools-win64.zip) angeboten. Dieses Archiv war während der Erstellung des Exports aus dem Arbeitsumfeld nicht erreichbar.
- Die Lizenz aus dem Original-Toolkit für NVIDIA Cg 3.1.0013 liegt als NVIDIA-Cg-3.1-LICENSE.pdf bei. Die Redistributable-DLLs cg.dll und cgGL.dll wurden unverändert übernommen. [NVIDIA-Informationen](https://developer.nvidia.com/cg-toolkit-archive)
- Weitere enthaltene bzw. statisch eingebundene Bibliotheken und ihre Lizenzbedingungen sind in der [Panda3D-Drittanbieterübersicht](https://docs.panda3d.org/1.10/python/distribution/thirdparty-licenses) beschrieben. Die verfügbaren Lizenztexte liegen in diesem Ordner.

Portions of this software are provided by the FreeType Project (https://www.freetype.org/).

This product includes software developed by the OpenSSL Project for use in the OpenSSL Toolkit (https://www.openssl.org/).
This product includes cryptographic software written by Eric Young (eay@cryptsoft.com).
This product includes software written by Tim Hudson (tjh@cryptsoft.com).

## Node.js und Python

Node.js v24.14.1 – Original-Gesamtlizenztext einschließlich der enthaltenen Drittanbieterkomponenten in Node.js-LICENSE.txt. [Quellcode](https://github.com/nodejs/node/tree/v24.14.1)

Die Lizenzhinweise der mitgelieferten Python-Pakete sowie der Python-Laufzeit liegen in den entsprechenden Dateien und Unterordnern. Weitere Informationen zu den Microsoft-Laufzeitbibliotheken stehen in den [Redistribution-Hinweisen für Visual C++](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files).
