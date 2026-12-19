"""Repeatable real-engine timing at two chunks; never opens a saved world."""
from pathlib import Path
import json
import statistics
import sys
import time
import argparse
import cProfile
import os
import platform
import gc
import math
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera, scene, Vec3, mouse, Sky, DirectionalLight, AmbientLight
from panda3d.core import ClockObject

parser = argparse.ArgumentParser()
parser.add_argument('--forest', action='store_true')
parser.add_argument('--output', type=Path)
parser.add_argument('--profile', type=Path)
parser.add_argument('--scenario', choices=('idle', 'walk', 'flight', 'fast', 'jet', 'drag', 'turns', 'lod', 'edits'),
                    default='idle')
parser.add_argument('--seconds', type=float, default=0)
parser.add_argument('--realtime', action='store_true', help='Pace deterministic routes to 60 simulation steps per wall second.')
parser.add_argument('--trace-steps', action='store_true')
parser.add_argument('--no-medium-terrain', action='store_true', help='Compare the same route with coarse and detail terrain only.')
parser.add_argument('--reference', help='Load engine modules from a Git commit without changing the working tree.')
parser.add_argument('--census', action='store_true', help='Diagnostic full-GC/object census before and after the route; changes timing.')
args = parser.parse_args()
sys.argv[1:] = []
gc_started, gc_events = {}, []
def gc_timing(phase, info):
    generation = info['generation']
    if phase == 'start':
        gc_started[generation] = time.perf_counter()
    elif generation in gc_started:
        gc_events.append(dict(generation=generation, duration_ms=(time.perf_counter()-gc_started.pop(generation))*1000,
                              collected=info['collected']))
gc.callbacks.append(gc_timing)
if args.seconds < 0 or not math.isfinite(args.seconds):
    parser.error('--seconds must be finite and nonnegative')


def frame_statistics(values):
    ordered = sorted(values)
    spans, duration = [], 0.
    for value in values:
        if value > 1/60:
            duration += value
        elif duration:
            spans.append(duration)
            duration = 0.
    if duration:
        spans.append(duration)
    return dict(mean_ms=statistics.mean(values)*1000, max_ms=max(values)*1000,
        p95_ms=ordered[min(len(ordered)-1, int(len(ordered)*.95))]*1000,
        p99_ms=ordered[min(len(ordered)-1, int(len(ordered)*.99))]*1000,
        fps_mean=1/statistics.mean(values),
        fps_1_percent_low=1/statistics.mean(ordered[-max(1, math.ceil(len(ordered)*.01)):]),
        fps_point1_percent_low=1/statistics.mean(ordered[-max(1, math.ceil(len(ordered)*.001)):]),
        spike_count=len(spans), spike_total_ms=sum(spans)*1000,
        spike_max_ms=max(spans, default=0)*1000)


def object_census():
    from collections import Counter
    collected = gc.collect()
    counts = Counter(map(type, gc.get_objects()))
    return dict(collected=collected, counts={kind.__module__+'.'+kind.__qualname__: count
                                           for kind, count in counts.items()})

app = Ursina(window_type='offscreen', development_mode=False, size=(960, 600), vsync=False)
import subprocess
import hashlib
application.asset_folder = Path(__file__).resolve().parents[1]
camera.ui_lens.set_film_size(32, 20)
mouse_patch = patch.object(type(mouse), 'locked', property(
    lambda self: getattr(self, '_locked', False), lambda self, value: setattr(self, '_locked', value)))
mouse_patch.start()
mouse_update = patch.object(mouse, 'update', lambda: None)
mouse_update.start()
import world.world as w
from world import chunks, native_chunks, terrain
import player.player_controller as pc
from systems import day_night, water, gameplay
from entities import hostiles
import ui.menu as menu

engine_sources = {}
for name in ('world.underground', 'world.terrain', 'world.chunks', 'world.far_terrain', 'world.world', 'world.meshing'):
    import importlib
    module = importlib.import_module(name)
    path = name.replace('.', '/')+'.py'
    source = subprocess.check_output(['git', 'show', args.reference+':'+path]) if args.reference else Path(module.__file__).read_bytes()
    engine_sources[path] = hashlib.sha256(source).hexdigest()
    if args.reference:
        exec(compile(source, str(module.__file__), 'exec'), module.__dict__)

stage_records = {}
route_cpu = None
def instrument(module, name, stage):
    original = getattr(module, name)
    def measured(*positional, **keywords):
        work, elapsed, complete = original(*positional, **keywords), 0., False
        try:
            while True:
                started = time.perf_counter()
                try:
                    value = next(work)
                except StopIteration as result:
                    complete = True
                    return result.value
                finally:
                    duration = time.perf_counter()-started
                    elapsed += duration
                    if route_cpu is not None:
                        route_cpu[stage] = route_cpu.get(stage, 0.)+duration
                yield value
        finally:
            started = time.perf_counter()
            work.close()
            elapsed += time.perf_counter()-started
            stage_records.setdefault(stage, []).append((elapsed, complete))
    setattr(module, name, measured)

from world import meshing
instrument(terrain, 'generate_chunk_steps', 'terrain')
instrument(meshing, 'chunk_geometry', 'mesh')
instrument(w, 'ensure_chunk_data_steps', 'data_pipeline')
instrument(w, 'rebuild_chunk_steps', 'mesh_pipeline')

step_peaks = {}
if args.trace_steps:
    original_build = chunks._build_steps
    def traced_build(*key):
        work = original_build(*key)
        try:
            while True:
                leaf = work
                while getattr(leaf, 'gi_yieldfrom', None) is not None:
                    leaf = leaf.gi_yieldfrom
                label = getattr(getattr(leaf, 'gi_code', None), 'co_name', 'native')
                if getattr(leaf, 'gi_frame', None) is not None:
                    label += ':'+str(leaf.gi_frame.f_lineno)
                started = time.perf_counter()
                try:
                    next(work)
                except StopIteration as result:
                    return result.value
                finally:
                    step_peaks[label] = max(step_peaks.get(label, 0), (time.perf_counter()-started)*1000)
                yield
        finally:
            work.close()
    chunks._build_steps = traced_build

w.init_engine_objects()
pc.init_player()
w.current_mode = 'game'
w.terrain_generation = 2
menu.create_game_ui()
day_night.init(DirectionalLight(), AmbientLight(), w.world_root, w.mob_root, w.ground_plane, Sky())
seed = 7 if args.forest else 3
center = next((x, z) for x in range(-1536, 1537, 384) for z in range(-1536, 1537, 384)
              if terrain.profile(x, z, seed)[0] == 'forest') if args.forest else (0, 0)
strip = None
if args.scenario == 'drag':
    from world import dragstrips, locate
    w.terrain_generation = 3
    seed = 42
    x, _, z = map(math.floor, locate.find_structure('dragstrip', 0, 0, seed))
    strip = next(dragstrips.in_box(x, z, x, z, seed))
    center = (strip.x+2, strip.z)
elif args.scenario == 'jet':
    w.terrain_generation = 3
start = time.perf_counter()
profiler = cProfile.Profile() if args.profile else None
if profiler:
    profiler.enable()
w.generate_terrain_data(seed, center)
generation = time.perf_counter()-start
chunks.set_render_distance(2)
cx, cz = chunks.pos_to_chunk(*center)
build = []
for key in chunks.get_chunks_in_range(cx, cz, 2):
    start = time.perf_counter()
    chunks.build_chunk_immediate(*key)
    build.append(time.perf_counter()-start)
pc.player.position = Vec3(center[0]+.5, w.solid_ground_y(*center)+1, center[1]+.5)
pc.player.gravity = 0
pc.player.camera_pivot.rotation_x = 18
day_night.set_time_of_day(.25)


def update():
    day_night.update(1/60)
    water.update(1/60)
    w.process_destroy()
    menu.update_coordinates()
    menu.update_status()
    hostiles.update(1/60)


ClockObject.get_global_clock().set_mode(ClockObject.M_non_real_time)
ClockObject.get_global_clock().set_dt(1/60)
samples = []
for index in range(150):
    start = time.perf_counter()
    app.taskMgr.step()
    app.graphicsEngine.sync_frame()
    if index >= 30:
        samples.append(time.perf_counter()-start)
result = dict(biome='dragstrip' if strip else 'forest' if args.forest else 'mountains',
              native_chunks=native_chunks.backend is not None,
              generation_ms=round(generation*1000, 2),
              build_mean_ms=round(statistics.mean(build)*1000, 2), build_max_ms=round(max(build)*1000, 2),
              frame_median_ms=round(statistics.median(samples)*1000, 2),
              frame_p95_ms=round(sorted(samples)[int(len(samples)*.95)]*1000, 2),
              chunk_entities=sum(len(entities) for entities in w.chunk_entities.values()),
              triangles=sum(getattr(e, '_mimecraft_triangle_count', len(e.model.triangles)) for entities in w.chunk_entities.values() for e in entities),
              resident_chunks=len(w.generated_chunks))
start = time.perf_counter()
w.rebuild_chunk(cx, cz)
result['cached_rebuild_ms'] = round((time.perf_counter()-start)*1000, 2)
chunks.build_chunk(cx+4, cz)
stream_work, stream_frames = [], []
while chunks._chunk_build_queue or chunks._active_build is not None:
    start = time.perf_counter()
    chunks.process_block_build()
    stream_work.append(time.perf_counter()-start)
    app.taskMgr.step()
    app.graphicsEngine.sync_frame()
    stream_frames.append(time.perf_counter()-start)
result['stream_work_max_ms'] = round(max(stream_work)*1000, 2)
result['stream_frame_p95_ms'] = round(sorted(stream_frames)[int(len(stream_frames)*.95)]*1000, 2)
result['stream_frames'] = len(stream_frames)
if args.seconds > 0:
    import math
    import inspect
    from systems.vehicles import JET_AFTERBURNER_SPEED, SPECS
    from world import far_terrain
    if args.scenario in ('jet', 'drag'):
        # Start both routes from the same detail square, independent of the
        # single-chunk latency probe above and any forward corridor.
        chunks.unload_chunk(cx+4, cz)
        w.process_destroy()
    origin = Vec3(pc.player.position)
    elapsed, route_samples, route_work, pending = 0., [], [], []
    built_on_route, ahead_rendered, ahead_generated = set(), 0, 0
    ahead_surface, medium_only, medium_at_160 = 0, 0, 0
    supports_medium = 'medium' in inspect.signature(far_terrain.update).parameters
    try:
        import psutil
        process = psutil.Process()
        psutil.cpu_percent(percpu=True)
        process.cpu_percent()
    except ImportError:
        process = None
    resources = []
    census_before = object_census() if args.census else None
    route_start = time.perf_counter()
    route_cpu = {}
    surface_cpu = 0.
    checkpoint_time = route_start
    for frame_index in range(math.ceil(args.seconds*60)):
        dt = 1/60
        speed = {'idle': 0, 'walk': 5, 'flight': 30, 'fast': 300, 'jet': JET_AFTERBURNER_SPEED,
                 'drag': SPECS['dragster'][0]*1.3, 'turns': 300, 'lod': 40, 'edits': 0}[args.scenario]
        angle = (math.pi/2 if strip else
                 math.floor(elapsed/2)*math.pi/2 if args.scenario == 'turns' else elapsed/8)
        if args.scenario == 'lod':
            speed += 10*math.sin(elapsed)
        velocity = Vec3(math.cos(angle)*speed, 0, math.sin(angle)*speed)
        pc.player.position += velocity*dt
        if max(abs(pc.player.x), abs(pc.player.z)) > w.WORLD_HALF-256:
            pc.player.position = origin
        if args.scenario in ('flight', 'fast', 'jet', 'turns', 'lod'):
            pc.player.y = 350
        elif strip:
            pc.player.y = strip.y+1.8
        elif args.scenario == 'walk':
            pc.player.y = terrain.profile(math.floor(pc.player.x), math.floor(pc.player.z), seed)[1]+2
        start = time.perf_counter()
        if args.scenario == 'edits' and int(elapsed*60) % 30 == 0:
            from blocks.block_definitions import B
            w.set_block(int(origin.x)+2, int(origin.y), int(origin.z), B('stone') if int(elapsed*2)%2 == 0 else 0)
        chunks.update_chunks(pc.player.x, pc.player.z, py=pc.player.y, velocity=velocity)
        chunks.process_block_build()
        terrain_started = time.perf_counter()
        if supports_medium:
            far_terrain.update(pc.player.x, pc.player.z, speed, velocity=velocity, medium=not args.no_medium_terrain)
        else:
            far_terrain.update(pc.player.x, pc.player.z, speed)
        surface_cpu += time.perf_counter()-terrain_started
        route_work.append(time.perf_counter()-start)
        if args.scenario in ('jet', 'drag'):
            built_on_route.update(w.chunk_entities)
            x, z = pc.player.x+math.cos(angle)*24, pc.player.z+math.sin(angle)*24
            ahead = chunks.pos_to_chunk(x, z)
            detail_ready = ahead in w.chunk_entities
            medium_ready = supports_medium and far_terrain.medium_covers(x, z)
            ahead_rendered += detail_ready
            ahead_generated += ahead in w.generated_chunks
            ahead_surface += detail_ready or medium_ready
            medium_only += medium_ready and not detail_ready
            medium_at_160 += supports_medium and far_terrain.medium_covers(
                pc.player.x+math.cos(angle)*160, pc.player.z+math.sin(angle)*160)
        app.taskMgr.step()
        app.graphicsEngine.sync_frame()
        route_samples.append(time.perf_counter()-start)
        pending.append(len(chunks._chunk_build_queue))
        elapsed += dt
        if process is not None and frame_index % 60 == 0:
            resources.append(dict(simulation_seconds=elapsed, ram_bytes=process.memory_info().rss,
                                  cpu_percent=process.cpu_percent(), cpu_per_core=psutil.cpu_percent(percpu=True),
                                  entities=len(scene.entities), resident_chunks=len(w.generated_chunks),
                                  retiring_chunks=len(w.retiring_chunks)))
        if time.perf_counter()-checkpoint_time >= 60:
            checkpoint_time = time.perf_counter()
            progress = dict(scenario=args.scenario, frames=frame_index+1, simulation_seconds=elapsed,
                            elapsed_seconds=checkpoint_time-route_start, latest_resources=resources[-1] if resources else None)
            print(json.dumps(progress), flush=True)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.with_suffix('.progress.json').write_text(json.dumps(progress, indent=2), encoding='utf-8')
        if args.realtime:
            time.sleep(max(0., route_start+(frame_index+1)/60-time.perf_counter()))
    route_sorted = sorted(route_samples)
    result['route'] = dict(scenario=args.scenario, wall_seconds=time.perf_counter()-route_start, simulation_seconds=elapsed,
        frames=len(route_samples), mean_ms=statistics.mean(route_samples)*1000,
        p95_ms=route_sorted[int(len(route_sorted)*.95)]*1000,
        p99_ms=route_sorted[int(len(route_sorted)*.99)]*1000,
        max_ms=max(route_samples)*1000, work_max_ms=max(route_work)*1000,
        queue_max=max(pending), resident_chunks=len(w.generated_chunks),
        active_chunks=len(chunks.loaded_chunks), far_tiles=len(far_terrain.tiles))
    result['route'].update(frame_statistics(route_samples))
    result['route']['cpu_ms'] = dict(
        terrain=route_cpu.get('terrain', 0.)*1000,
        block_data_integration=max(0., route_cpu.get('data_pipeline', 0.)-route_cpu.get('terrain', 0.))*1000,
        mesh=route_cpu.get('mesh', 0.)*1000,
        mesh_publication=max(0., route_cpu.get('mesh_pipeline', 0.)-route_cpu.get('mesh', 0.))*1000,
        surface_lod=surface_cpu*1000)
    route_cpu = None
    if args.scenario in ('jet', 'drag'):
        result['route'].update(distinct_rendered_chunks=len(built_on_route),
                               frames_with_mesh_ahead=ahead_rendered, frames_with_data_ahead=ahead_generated,
                               frames_with_detail_or_medium_ahead=ahead_surface, frames_with_medium_only_ahead=medium_only,
                               frames_with_medium_at_160=medium_at_160)
    result['resources'] = resources
    if args.census:
        result['object_census'] = dict(before=census_before, after=object_census())
ordered = sorted(samples)
result.update(frame_mean_ms=statistics.mean(samples)*1000,
              frame_max_ms=max(samples)*1000,
              frame_p99_ms=ordered[min(len(ordered)-1, int(len(ordered)*.99))]*1000,
              fps_mean=1/statistics.mean(samples),
              fps_1_percent_low=1/statistics.mean(ordered[-max(1, len(ordered)//100):]),
              fps_point1_percent_low=1/statistics.mean(ordered[-max(1, len(ordered)//1000):]),
              frames_over_16_67_ms=sum(s > 1/60 for s in samples),
              sample_count=len(samples), seed=seed, render_distance=2,
              resolution=[960, 600], gpu_upload_ms=None, gpu_utilization=None,
              vram_bytes=None)
from panda3d.core import SceneGraphAnalyzer
analyzer = SceneGraphAnalyzer()
analyzer.add_node(w.world_root.node())
result['scene'] = dict(vertices=analyzer.get_num_vertices(), triangles=analyzer.get_num_tris(),
                      geoms=analyzer.get_num_geoms(), entities=len(scene.entities),
                      colliders=sum(e.collider is not None for e in scene.entities))
result['environment'] = dict(python=platform.python_version(), platform=platform.platform(),
                             logical_cpus=os.cpu_count(), gpu_renderer=app.win.get_gsg().get_driver_renderer(),
                             profiler_enabled=bool(args.profile))
result['engine_sources'] = engine_sources
result['reference_commit'] = args.reference
result['stationary'] = frame_statistics(samples)
for name in ('fps_mean', 'fps_1_percent_low', 'fps_point1_percent_low'):
    result[name] = result['stationary'][name]
result['stages'] = {name: dict(completed=sum(done for _, done in values),
    cancelled=sum(not done for _, done in values), cpu_total_ms=sum(t for t, _ in values)*1000,
    cpu_mean_completed_ms=statistics.mean([t for t, done in values if done])*1000 if any(done for _, done in values) else None,
    cpu_max_completed_ms=max((t for t, done in values if done), default=0)*1000)
    for name, values in stage_records.items()}
result['cpu_data_integration_ms'] = max(0., result['stages'].get('data_pipeline', {}).get('cpu_total_ms', 0.)-result['stages'].get('terrain', {}).get('cpu_total_ms', 0.))
result['cpu_mesh_integration_ms'] = max(0., result['stages'].get('mesh_pipeline', {}).get('cpu_total_ms', 0.)-result['stages'].get('mesh', {}).get('cpu_total_ms', 0.))
from world import underground, far_terrain
result['caches'] = {name: function.cache_info()._asdict() for name, function in
                    (('land', terrain._land_profile), ('ocean', terrain.ocean_profile),
                     ('profile', terrain._profile), ('tunnels', underground._tunnel), ('far', far_terrain.sample))}
if hasattr(underground, '_ore_candidates') and not args.reference:
    result['caches']['ores'] = underground._ore_candidates.cache_info()._asdict()
result['gc'] = dict(collections=len(gc_events), total_ms=sum(e['duration_ms'] for e in gc_events),
                    longest=sorted(gc_events, key=lambda e: e['duration_ms'], reverse=True)[:10])
if profiler:
    profiler.disable()
    args.profile.parent.mkdir(parents=True, exist_ok=True)
    profiler.dump_stats(str(args.profile))
if args.output:
    result['step_peaks_ms'] = step_peaks
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
print(json.dumps(result, indent=2))
app.destroy()
mouse_update.stop()
mouse_patch.stop()
