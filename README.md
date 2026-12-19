<p align="center">
  <img src="Icon.png" alt="VOXEL FURY icon: a propeller sheep carrying a döner over a voxel world" width="256">
</p>

<h1 align="center">VOXEL FURY</h1>

<p align="center">
  A chaotic voxel sandbox with propeller sheep, döner-powered flight, vehicles, space travel and a lot of memes.<br>
  Written in Python with <a href="https://www.ursinaengine.org/">Ursina</a> and <a href="https://www.panda3d.org/">Panda3D</a>.
</p>

<p align="center">
  <i>Dreamed up and vibe-coded by <b>der Kurze</b> (“the little one”). I was just the interface to the AI.</i>
</p>

<p align="center">
  <a href="https://github.com/Feineflammen/voxel_fury/releases/latest"><b>⬇ Download for Windows</b></a>
  ·
  <a href="https://github.com/Feineflammen/voxel_fury/actions/workflows/build-windows.yml"><img src="https://github.com/Feineflammen/voxel_fury/actions/workflows/build-windows.yml/badge.svg" alt="Build status"></a>
</p>

<p align="center">
  <img src="docs/screenshot.jpg" alt="VOXEL FURY in Meme Creator mode: a sunny döner landscape with a rocket, a rock crawler, a bulldozer and several sheep" width="800">
</p>

---

## Features

- **Two game modes:** *Meme Creator* (creative, with free flight) and *Döner Survival* with health, hunger, tools that wear out and food that spoils.
- **A generated world** with forests, deserts, mountains, villages, cities, caves, oceans with coral reefs and kelp forests, the deep sea and volcanoes on land and under water.
- **Sheep everywhere:** propeller sheep, zombie sheep that bite at night and red sheep that explode.
- **Döners:** eat one for a speed boost, eat three to take off and fly. Both have their own music. There is even a döner biome.
- **Vehicles:** cars, trucks, buses, tractors, an electric rover, an excavator, a bulldozer, a tank, a rock crawler, boats, planes, a jet, a helicopter and a rocket.
- **Other worlds:** fly to Krümelmond, Rostplanet and Frostmond, or step through the black rift into the violet shadow dimension.
- **Electricity:** solar panels, coal generators, batteries, cables, switches, lamps, chargers, refineries and fuel pumps.
- **Weather, a day/night cycle, a chat with commands** such as `/locate village` and `/gamemode`.
- **Original soundtrack** with seven tracks, and **synthesized sound effects** that are generated when the game starts.
- **Languages:** German, English and Spanish.

## Download and play (Windows)

1. Download `VOXEL-FURY-Windows-x64.zip` from the [latest release](https://github.com/Feineflammen/voxel_fury/releases/latest).
2. Unzip it anywhere and start `VOXEL FURY.exe`. Keep the whole folder together.
3. Windows may show *"Windows protected your PC"* because the EXE is not code-signed. Click **More info → Run anyway**.

No installation is needed. Python and Node.js are already included. Worlds and settings are saved in the game folder.

## Controls

| Key | Action |
| --- | --- |
| `W` `A` `S` `D` | Move |
| `Space` | Jump / swim up |
| `Ctrl` | Sprint |
| `Shift` | Sneak / swim down |
| Left mouse | Remove block (hold to mine, click to fight) |
| Right mouse | Place block / use / board / sit (hold to eat) |
| `1`–`9`, `0`, `-`, `=`, `\` | Select block |
| `E` | Supplies and crafting recipes |
| `F` | Fly (Meme Creator) |
| `L` / `K` | Spawn sheep / remove targeted sheep |
| `V` | Flashlight |
| `T` or `/` | Chat and commands (`/help`) |
| `F5` | Switch camera view |
| `F6` / `F7` | Save / load |
| `F8` | Render distance |
| `Esc` | Menu |

**In vehicles:** `B` engine · `W` `A` `S` `D` drive · `X` brake · `Space` boost · `R` refuel · `U` tool · `Z` or `Shift` get out.
**Aircraft:** `Alt` / `Ctrl` throttle · `W` / `S` pitch · `A` / `D` turn · `J` afterburner (jet) · `P` parachute.

The in-game *How to play* screen lists everything.

## Run from source

You need **Python 3.13 (64-bit)** and **Node.js 20 or newer** (the sound effects are generated with Node.js).

```bash
git clone https://github.com/Feineflammen/voxel_fury.git
cd voxel_fury
python -m pip install -r requirements.txt
python main.py
```

Optional: build the C++ chunk accelerator for faster world generation. On Windows this needs the Visual Studio Build Tools with the *Desktop development with C++* workload.

```bash
python -m pip install setuptools
python native/build_chunks.py build_ext --inplace
```

The game finds the module the next time it starts. Without it, a pure-Python fallback is used.

### Tests

```bash
python -m unittest discover -s tests -p "test_*.py"
```

The tests do not need a game window.

## Building the Windows EXE

### Automatically with GitHub Actions

The [Build Windows EXE](.github/workflows/build-windows.yml) workflow runs on every push to `main`, on pull requests and on demand (**Actions → Build Windows EXE → Run workflow**). On a Windows runner it:

1. installs Python 3.13, Node.js 24.14.1 and FFmpeg,
2. runs all tests,
3. builds the native chunk accelerator and the game folder with PyInstaller,
4. uploads the finished game folder as a build artifact.

GitHub's runners have no sound card, so the EXE's built-in smoke test (`"VOXEL FURY.exe" --release-smoke result.json`) is not run there. Run it on a real Windows PC before a big release.

**To publish a new version:** open **Actions → Build Windows EXE → Run workflow**, enter a version such as `v1.0.1` and click **Run workflow**. When the build is done, a GitHub release with the ZIP is published. Pushing a version tag (`git tag v1.0.1 && git push origin v1.0.1`) does the same.

### Manually

On Windows x64 with Python 3.13, Node.js **24.14.1** and FFmpeg (with the Vorbis encoder) on your `PATH`:

```powershell
python -m pip install -r requirements.txt
python release/build_windows.py
```

The game folder appears in `build/release/dist/VOXEL FURY`. See [`release/README.md`](release/README.md) (German) for details.

## Modding the sounds

All sound effects come from `geraeuschwerk.js`, which sits next to the EXE. You can replace it with a new export that uses compatible sound names while the game is closed. See [`sound.md`](sound.md) (German).

## Project layout

| Folder | Contents |
| --- | --- |
| `main.py` | Entry point |
| `world/` | Terrain generation, chunks, dimensions, saving and loading |
| `blocks/` | Block and item definitions, pixel-art textures |
| `entities/` | Sheep, sea creatures, aliens and other mobs |
| `player/` | Player controller |
| `systems/` | Gameplay, vehicles, electricity, weather, music and sound |
| `ui/` | Menus, inventory, chat and translations |
| `native/` | Optional C++ chunk accelerator |
| `release/` | Windows build script, PyInstaller spec, smoke test, third-party licenses |
| `tests/` | Unit tests and smoke scripts |

More design notes (in German): [vehicles and space travel](FAHRZEUGE_UND_RAUMFAHRT.md), [oceans and volcanoes](OZEANE_UND_VULKANE.md), [electricity and commands](STROM_UND_BEFEHLE.md).

## Credits

- **Idea, game design and testing:** der Kurze. All the code was written by an AI, with me as the interface.
- **Engine:** [Ursina](https://github.com/pokepetter/ursina) (MIT) on [Panda3D](https://github.com/panda3d/panda3d) (BSD-3-Clause).
- **Music:** seven instrumental tracks generated with [Mureka](https://www.mureka.ai/).
- **Sound synthesis:** built on FoleyKit, Pink Trombone (Neil Thapen, Sean LeBlanc), blip8-sounds (Sandra Ramirez Puente), plinkfx (Maximilian Feix), sfxr (Tomas Pettersson) and Engine Sound Generator (Antonio-R1). See [`Geräusche/LIZENZEN.txt`](Geräusche/LIZENZEN.txt).
- All third-party licenses for the Windows build are in [`release/licenses/`](release/licenses/). A rights overview (German) is in [`RECHTE.md`](RECHTE.md).

## License

The **source code** is released under the [MIT License](LICENSE).

The **music, the game icon and the artwork** (`Musik/`, `Icon.png`, `Icon.ico`, `angel.png`, `döner.png`) are **not** covered by the MIT License. All rights are reserved. See [LICENSE-ASSETS.md](LICENSE-ASSETS.md).

Third-party components keep their own licenses.
