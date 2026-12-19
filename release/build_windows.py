"""Reproduce the Windows x64 export with an external Geräuschwerk runtime."""
import importlib.metadata as metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from systems.music import TRACKS

NAME = 'VOXEL FURY'
EXPORT = ROOT / 'Export'
WORK = ROOT / 'build' / 'release'
ASSETS = WORK / 'assets'
DIST = WORK / 'dist' / NAME
LICENSES = WORK / 'licenses'
SOURCE_LICENSES = ROOT / 'release' / 'licenses'


def prepare_assets():
    ASSETS.mkdir(parents=True, exist_ok=True)
    music = ASSETS / 'Musik'
    music.mkdir(exist_ok=True)
    with Image.open(ROOT / 'Icon.png') as artwork:
        artwork.convert('RGBA').save(ASSETS / 'Icon.ico',
                                     sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise RuntimeError('FFmpeg is needed at build time to prepare Ogg Vorbis music.')
    for key, filename in TRACKS.items():
        original = ROOT / 'Musik' / filename
        destination = music / Path(filename).with_suffix('.ogg')
        if destination.exists() and destination.stat().st_mtime >= original.stat().st_mtime:
            continue
        temporary_input = WORK / f'{key}.mp3'
        temporary_output = WORK / f'{key}.ogg'
        shutil.copyfile(original, temporary_input)
        subprocess.run([ffmpeg, '-y', '-loglevel', 'error', '-i', str(temporary_input),
                        '-vn', '-c:a', 'libvorbis', '-q:a', '5', str(temporary_output)], check=True)
        temporary_output.replace(destination)
        temporary_input.unlink()


def copy_notices(destination):
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / 'Geräusche' / 'LIZENZEN.txt', destination / 'Geraeuschwerk.txt')
    shutil.copyfile(Path(sys.base_prefix) / 'LICENSE.txt', destination / 'Python.txt')
    for package in ('ursina', 'panda3d', 'Pillow', 'numpy', 'panda3d-gltf', 'panda3d-simplepbr',
                    'screeninfo', 'pyperclip', 'sswg', 'typing-extensions', 'PyInstaller',
                    'setuptools', 'packaging', 'psutil', 'PyYAML', 'charset-normalizer',
                    'defusedxml', 'threadpoolctl', 'pywin32'):
        try:
            dist = metadata.distribution(package)
        except metadata.PackageNotFoundError:
            continue
        for path in dist.files or []:
            name = str(path).lower()
            if ('.dist-info/' not in name and package != 'pywin32') or not any(word in name for word in ('license', 'copying', 'notice', 'authors')):
                continue
            source = dist.locate_file(path)
            if source.is_file():
                folder = destination / f'{dist.metadata["Name"]}-{dist.version}'
                folder.mkdir(exist_ok=True)
                filename = '-'.join(Path(path).parts) if package == 'pywin32' else Path(path).name
                shutil.copyfile(source, folder / filename)
    for folder in (SOURCE_LICENSES, LICENSES):
        for source in folder.glob('*'):
            if source.is_file():
                shutil.copyfile(source, destination / source.name)
    import ursina
    for source in (Path(ursina.__file__).parent / 'fonts').glob('*.txt'):
        shutil.copyfile(source, destination / ('Font-' + source.name))


def build():
    prepare_assets()
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm',
                    '--distpath', str(WORK / 'dist'), '--workpath', str(WORK / 'pyinstaller'),
                    str(ROOT / 'release' / 'voxel_fury.spec')], cwd=ROOT, check=True)
    shutil.copyfile(ROOT / 'Icon.png', DIST / 'Icon.png')
    shutil.copyfile(ASSETS / 'Icon.ico', DIST / 'Icon.ico')
    shutil.copyfile(ROOT / 'geraeuschwerk.js', DIST / 'geraeuschwerk.js')
    runtime = DIST / 'runtime'
    runtime.mkdir(exist_ok=True)
    node = shutil.which('node')
    if not node:
        raise RuntimeError('Node.js 20+ is required for the portable audio runtime.')
    if not any((folder / 'Node.js-LICENSE.txt').is_file() for folder in (LICENSES, SOURCE_LICENSES)):
        raise RuntimeError('Provide the license text corresponding to the bundled Node.js version.')
    node_version = subprocess.check_output([node, '--version'], text=True).strip()
    if node_version != 'v24.14.1':
        raise RuntimeError(f'Node.js {node_version} does not match the provided v24.14.1 license and source manifest.')
    shutil.copyfile(node, runtime / 'node.exe')
    copy_notices(DIST / 'Lizenzen')
    rights = EXPORT / 'RECHTE.md'
    shutil.copyfile(rights if rights.is_file() else ROOT / 'RECHTE.md', DIST / 'RECHTE.md')
    with (DIST / 'START.txt').open('w', encoding='utf-8') as readme:
        readme.write(
            'VOXEL FURY – Windows x64\n\n'
            'VOXEL FURY.exe starten. Der gesamte Ordner gehört zusammen.\n'
            'Spielstände und Einstellungen entstehen beim Spielen im Spielordner.\n'
            'geraeuschwerk.js kann bei geschlossenem Spiel ersetzt werden.\n'
            'Musik: KI-generierte Instrumentalstücke mit Mureka.\n'
            'Die Lizenzhinweise liegen unter Lizenzen und RECHTE.md.\n')
    (DIST / 'settings.json').write_text(json.dumps({'language': 'de', 'render_distance': 3,
                                                     'music_enabled': True, 'sound_enabled': True},
                                                    indent=2), encoding='utf-8')
    print(f'Build staged at {DIST}', flush=True)


if __name__ == '__main__':
    build()
