"""On-demand timings collected from the actual game loop."""
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime
from functools import wraps
from math import ceil, dist
from pathlib import Path
from time import perf_counter

REPORT_DIR = Path('debug_reports')
MAX_FRAMES = 12_000
active = False
_frames = deque(maxlen=MAX_FRAMES)
_pending = None


@dataclass
class Frame:
    start: float
    position: tuple
    queued: int
    seconds: float = 0.
    moving: bool = False
    accounted: float = 0.
    stages: dict = field(default_factory=dict)


def begin_frame(position=None, queued=0):
    """Close the last frame at the next tick. Discard gaps at pause screens."""
    global _pending
    if not active or position is None:
        _pending = None
        return
    now = perf_counter()
    if _pending is not None and now > _pending.start:
        _pending.seconds = now - _pending.start
        _pending.moving = dist(position, _pending.position) > .005
        _frames.append(_pending)
    _pending = Frame(now, position, queued)


def recording_frame():
    return _pending is not None


def measure(name, function, *args, **kwargs):
    frame = _pending
    if frame is None:
        return function(*args, **kwargs)
    accounted = frame.accounted
    start = perf_counter()
    try:
        return function(*args, **kwargs)
    finally:
        # A separately measured child already appears in its own row.
        elapsed = max(0., perf_counter() - start - (frame.accounted - accounted))
        frame.accounted += elapsed
        frame.stages[name] = frame.stages.get(name, 0.) + elapsed


def stage(name):
    def decorate(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            return measure(name, function, *args, **kwargs)
        return wrapped
    return decorate


def _stats(frames):
    seconds = sorted(frame.seconds for frame in frames)
    count = len(seconds)
    worst_count = ceil(count*.01)
    span = sum(seconds)
    return dict(count=count, elapsed=span, fps=count/span,
                low=worst_count/sum(seconds[-worst_count:]),
                p99=seconds[ceil(count*.99)-1]*1000., worst=seconds[-1]*1000.)


def _groups():
    return (
        ('overall', list(_frames)),
        ('standing', [frame for frame in _frames if not frame.moving]),
        ('moving', [frame for frame in _frames if frame.moving]),
    )


def _stage_rows(frames):
    totals = defaultdict(float)
    peaks = defaultdict(float)
    for frame in frames:
        costs = dict(frame.stages)
        costs['Unattributed (engine, rendering, waiting, other work)'] = max(0., frame.seconds-frame.accounted)
        for name, elapsed in costs.items():
            totals[name] += elapsed
            peaks[name] = max(peaks[name], elapsed)
    return sorted(((name, total*1000./len(frames), peaks[name]*1000.)
                   for name, total in totals.items()), key=lambda row: row[1], reverse=True)


def _summary(groups):
    from ui.localization import t
    lines = []
    for group, frames in groups:
        if frames:
            lines.append(t('debug_numbers', group=t('debug_'+group), **_stats(frames)))
    return lines


def _report(groups):
    lines = [
        'VOXEL FURY | Live performance',
        'FPS = frames / measured seconds. 1% low uses the mean duration of the slowest 1% of frames.',
        'Chat, menus and other paused screens are excluded. Movement is measured from player position.',
        f'The latest {MAX_FRAMES:,} gameplay frames are retained. Frame times include instrumentation.',
        'Unattributed time includes rendering, waiting and unmeasured work; it is not a GPU timer.',
    ]
    for group, frames in groups:
        if not frames:
            continue
        stats = _stats(frames)
        lines += [
            '',
            f'{group.capitalize()} | {stats["count"]} frames in {stats["elapsed"]:.2f} s',
            f'Average {stats["fps"]:.1f} FPS | 1% low {stats["low"]:.1f} FPS | '
            f'P99 {stats["p99"]:.1f} ms | slowest {stats["worst"]:.1f} ms',
            'Stage                                                    Mean ms/frame   Peak ms/frame',
        ]
        lines.extend(f'{name:56}  {mean:13.3f}   {peak:13.3f}'
                     for name, mean, peak in _stage_rows(frames))
    lines += ['', 'Slowest frames (position and chunk build queue at beginning of frame)']
    for frame in sorted(_frames, key=lambda frame: frame.seconds, reverse=True)[:10]:
        stages = sorted(frame.stages.items(), key=lambda item: item[1], reverse=True)[:3]
        top = ', '.join(f'{name} {elapsed*1000:.1f} ms' for name, elapsed in stages)
        x, y, z = frame.position
        motion = 'moving' if frame.moving else 'standing'
        lines.append(f'{frame.seconds*1000:7.1f} ms | {motion} | '
                     f'{x:.1f}, {y:.1f}, {z:.1f} | queued {frame.queued} | {top}')
    return '\n'.join(lines)+'\n'


def command(args):
    global active, _pending
    from ui.localization import t
    operation = args[0].lower() if len(args) == 1 else ''
    if not args:
        operation = 'stop' if active else 'start'
    if operation == 'start':
        if active:
            return t('debug_already_running')
        _frames.clear()
        _pending = None
        active = True
        return t('debug_started')
    if operation == 'status':
        return '\n'.join([t('debug_running' if active else 'debug_stopped')]
                         + (_summary(_groups()) or [t('debug_no_frames')]))
    if operation != 'stop':
        return '/debug | /debug start | /debug status | /debug stop'
    if not active:
        return t('debug_not_running')
    active = False
    _pending = None
    if not _frames:
        return t('debug_no_frames')
    groups = _groups()
    lines = _summary(groups)
    worst_movement = groups[2][1] or groups[0][1]
    measured = [(name, mean, peak) for name, mean, peak in _stage_rows(worst_movement)
                if not name.startswith('Unattributed')]
    if measured:
        name, mean, peak = measured[0]
        lines.append(t('debug_top', name=name, mean=mean, peak=peak))
    try:
        REPORT_DIR.mkdir(exist_ok=True, parents=True)
        filename = datetime.now().strftime('performance-%Y%m%d-%H%M%S-%f.txt')
        path = REPORT_DIR / filename
        path.write_text(_report(groups), encoding='utf-8')
        lines.append(t('debug_report', path=path.as_posix()))
    except OSError:
        lines.append(t('debug_report_failed'))
    return '\n'.join(lines)
