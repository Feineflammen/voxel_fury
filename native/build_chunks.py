"""Build the optional chunk accelerator with the Python used to run Memecraft."""
import os
from pathlib import Path

from setuptools import Extension, setup


if __name__ == '__main__':
    os.chdir(Path(__file__).resolve().parents[1])
    setup(
        name='memecraft-chunks',
        ext_modules=[Extension('world._chunk_native', ['native/chunks.cpp'], language='c++',
                               depends=['native/terrain_profile.h'])],
        options={'build': {'build_base': 'build/chunks'}},
    )
