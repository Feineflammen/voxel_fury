"""Austauschbare Geräuschwerk-Datei für Ursina und Python mit Node.js."""
import atexit
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import threading

_base = (Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False)
         else Path(__file__).resolve().parent)
def _read():
    try:
        text = (_base / 'geraeuschwerk.js').read_text(encoding='utf-8')
        field = text.split('const api=createSound(JSON.parse(', 1)[1]
        data = json.loads(json.JSONDecoder().raw_decode(field)[0])
        if data['runtime']['version'] == 1 and data['format'] == 'Memecraft-Projekt':
            return {s['key']: s['picks'] for s in data['slots'] if s['picks']}
    except (OSError, ValueError, TypeError, IndexError, KeyError):
        pass
    return {}

_slots = _read()
_index = {name: i for i, name in enumerate(_slots)}
_tmp = tempfile.TemporaryDirectory(prefix='geraeuschwerk-')
_lock = threading.RLock()
_process = None
_process_lock = threading.Lock()
_closing = threading.Event()
rate = 44100

def names():
    return list(_slots)

def count(name):
    return len(_slots[name])

def _variant(name, variant):
    if variant is None:
        return random.randrange(count(name))
    if not isinstance(variant, int):
        raise TypeError('Variante als ganze Zahl angeben.')
    return variant % count(name)

def _filename(name, v):
    return f'gw_{_index[name]}_{v}.wav'

def _file(name, v):
    filename = _filename(name, v)
    return Path(_tmp.name) / filename

def _stop_synthesis():
    with _process_lock:
        _closing.set()
        process = _process
    if process is not None and process.poll() is None:
        process.terminate()
        process.wait()


atexit.register(_stop_synthesis)


def _ensure(pairs):
    global _process
    with _lock:
        jobs = [[name, v, str(_file(name, v))] for name, v in dict.fromkeys(pairs)
                if not _file(name, v).is_file()]
        if not jobs or _closing.is_set():
            return
        bundled_node = _base / 'runtime' / 'node.exe'
        node = str(bundled_node) if bundled_node.is_file() else shutil.which('node')
        if not node:
            raise RuntimeError('Node.js fehlt. Bitte Node.js 20+ installieren.')
        script = r"""
const fs=require('node:fs'),path=require('node:path');
const sound=require('./geraeuschwerk.js');
(async()=>{
 let failed=[];
 for(const [name,v,out] of JSON.parse(fs.readFileSync(0,'utf8'))){
  if(!/^gw_\d+_\d+\.wav$/.test(path.basename(out)))throw Error('Ungültiger Dateiname.');
  try {
   const data=await sound.wav(name,v);
   fs.writeFileSync(out+'.part',data);
   fs.renameSync(out+'.part',out);
  } catch(error) { failed.push(name+': '+error.message); }
  sound.clear(name);
 }
 if(failed.length) throw Error(failed.join('\n'));
})().catch(err=>{console.error(err.message);process.exitCode=1});
"""
        with _process_lock:
            if _closing.is_set():
                return
            process = subprocess.Popen([node, '--input-type=commonjs', '-e', script],
                                       cwd=_base, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, text=True, encoding='utf-8',
                                       errors='replace', creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            _process = process
        try:
            _, stderr = process.communicate(json.dumps(jobs))
            if process.returncode and not _closing.is_set():
                raise RuntimeError('Synthese fehlgeschlagen. ' + stderr.strip())
        finally:
            with _process_lock:
                _process = None


def preload(*keys):
    """Prepare one variant per key first, then the remaining variants."""
    keys = [key for key in (keys or names()) if key in _slots]
    _ensure((key, v) for v in range(max((count(key) for key in keys), default=0))
            for key in keys if v < count(key))


def ready_variants(name):
    """Published WAVs with their actual variant index and library ID."""
    return [(v, p, pick['id']) for v, pick in enumerate(_slots.get(name, ()))
            if (p := _file(name, v)).is_file()]


def ready_paths(name):
    """Published WAVs only; does not wait for background synthesis."""
    return [path for _, path, _ in ready_variants(name)]


def path(name, variant=None):
    v = _variant(name, variant)
    _ensure([(name, v)])
    return _file(name, v)

def render(name, variant=0):
    """WAV-Bytes, Mono, 44,1 kHz, 16 Bit. Funktioniert auch ohne Ursina."""
    return path(name, variant).read_bytes()

def play(name, volume=1.0, speed=1.0, variant=None, loop=None, **options):
    if name not in _slots:
        return None
    from ursina import Audio
    if not math.isfinite(speed) or speed <= 0 or not math.isfinite(volume) or volume < 0:
        raise ValueError('Tempo oder Lautstärke ungültig.')
    v = _variant(name, variant)
    repeat = _slots[name][v]['loop'] if loop is None else bool(loop)
    options.setdefault('auto_destroy', not repeat)
    options.setdefault('pitch', speed)
    return Audio(path(name, v), volume=volume, loop=repeat, **options)

if __name__ == '__main__':
    preload()
    print('Alle Plätze vorbereitet:', ', '.join(names()))
