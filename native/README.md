# C++-Beschleunigung für Chunks

Im Projektverzeichnis mit demselben CPython ausführen, das Memecraft startet.

```powershell
python native/build_chunks.py build_ext --inplace
```

Der Build benötigt `setuptools` und einen C++-Compiler. Unter Windows reichen die Visual Studio Build Tools mit dem Workload „Desktopentwicklung mit C++“ und dem Windows SDK.

Memecraft lädt das gebaute Modul beim nächsten Start automatisch. Auf Rechnern ohne passende Erweiterung greift der Python-Pfad. Nach einem Wechsel der Python-Version oder Prozessorarchitektur lässt sich das Modul mit demselben Befehl neu bauen.

Die beiden Routen lassen sich ohne Spielstand abspielen.

```powershell
python tests/performance_probe.py --scenario drag --seconds 4
python tests/performance_probe.py --scenario jet --seconds 6
```

`native_chunks` meldet, ob der Benchmark die Erweiterung geladen hat. `frames_with_mesh_ahead` zählt Frames, in denen der Detailchunk 24 Blöcke voraus bereits sichtbar war.
