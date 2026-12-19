"""Optional CPython extension shared by terrain and chunk meshing."""

try:
    from world import _chunk_native as backend
except ImportError:
    backend = None
