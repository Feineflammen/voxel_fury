# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files
import panda3d

root = Path(SPECPATH).parent
assets = root / 'build' / 'release' / 'assets'
panda = Path(panda3d.__file__).parent
plugins = ('libpandagl.dll', 'libp3windisplay.dll', 'libp3tinydisplay.dll',
           'libp3openal_audio.dll', 'libpandaegg.dll')
binaries = [(str(panda / name), 'panda3d') for name in plugins]

datas = collect_data_files('ursina', includes=[
    'fonts/**', 'models/**', 'models_compressed/**', 'textures/**',
], excludes=[
    'textures/items/**', 'textures/shore.jpg', 'textures/heightmap_1.png',
    'textures/test_tileset.png', 'textures/tilemap_test_level.png',
    'textures/brick.png', 'textures/grass.png', 'textures/grass_tintable*',
    'textures/reflection_map_3.jpg', 'textures/sky_sunset.jpg',
])
datas += collect_data_files('panda3d', includes=[
    'etc/**', 'models/gui/**', 'models/cmr12.egg.pz',
    'models/cmss12.egg.pz', 'models/cmtt12.egg.pz',
])
datas += [(str(root / name), '.') for name in ('angel.png', 'döner.png')]
datas += [(str(assets / 'Musik'), 'Musik')]

a = Analysis(
    [str(root / 'main.py')],
    pathex=[str(root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=['world._chunk_native', 'release.smoke'],
    excludes=['tkinter', 'matplotlib', 'scipy', 'pytest', 'IPython', 'cv2', 'pandas'],
    noarchive=False,
)

# Only the explicitly selected OpenAL/OpenGL backends are needed.
forbidden = {'libp3fmod_audio.dll', 'fmodex64.dll', 'libp3ffmpeg.dll',
             'avcodec-55.dll', 'avformat-55.dll', 'avutil-52.dll',
             'swresample-0.dll', 'swscale-2.dll', 'libpandadx9.dll',
             'cgD3D9.dll', 'd3dx9_43.dll'}
a.binaries = [entry for entry in a.binaries if Path(entry[0]).name.lower() not in {n.lower() for n in forbidden}]
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name='VOXEL FURY',
    icon=str(assets / 'Icon.ico'), console=False, upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name='VOXEL FURY', strip=False, upx=False)
