"""City generation and a complete passenger trip on the voxel street."""
import math
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

from ursina import Vec3

from blocks.block_definitions import (B, CHAIR_IDS, CHUNK_SIZE, DONER_BED_HEAD_ID, DONER_BED_ID,
                                      TABLE_ID, WATER_LEVEL)
from systems import city_traffic as traffic
from world import chunks, cities, dimensions, locate, terrain
import player.player_controller as pc
import world.world as w


def district(city):
    """Run the actual city decorator over the natural columns in its footprint."""
    data = {}
    for cx in range((city.x-cities.EDGE)//CHUNK_SIZE, (city.x+cities.EDGE)//CHUNK_SIZE+1):
        for cz in range((city.z-cities.HARBOR_REACH)//CHUNK_SIZE,
                        (city.z+cities.HARBOR_REACH)//CHUNK_SIZE+1):
            heights = {(x, z): terrain.profile(x, z, city.seed)[1]
                       for x in range(cx*CHUNK_SIZE, (cx+1)*CHUNK_SIZE)
                       for z in range(cz*CHUNK_SIZE, (cz+1)*CHUNK_SIZE)}
            for _ in cities.decorate_chunk_steps(data, heights, cx, cz, city.seed):
                pass
    return data


class Player:
    position = Vec3()
    vertical_velocity = 0.
    fall_peak_y = 0.
    grounded = False
    air_time = 0.

    @property
    def y(self):
        return self.position.y

    @property
    def x(self):
        return self.position.x

    @property
    def z(self):
        return self.position.z

    def collides_at(self, x, y, z):
        return any(w.world.get((math.floor(x), y+dy, math.floor(z))) for dy in (0, 1))


class Bus:
    """Drive the production route on a lightweight substitute for its model."""
    at_stop = traffic.TransitVehicle.at_stop
    pose = traffic.TransitVehicle.pose
    tick = traffic.TransitVehicle.tick
    bus = True
    speed = 7.

    def __init__(self, city):
        self.city = city
        self.route = traffic.route(cities.BUS_LANE)
        self.index, self.leg_distance, self.wait = 0, 0., traffic.STOP_SECONDS
        self.position, self.rotation_y = self.pose()
        self.door = SimpleNamespace(enabled=False)
        self.driver = SimpleNamespace(visible=True)

    x, y, z = Player.x, Player.y, Player.z

    @property
    def forward(self):
        yaw = math.radians(self.rotation_y)
        return Vec3(math.sin(yaw), 0, math.cos(yaw))

    @property
    def right(self):
        forward = self.forward
        return Vec3(forward.z, 0, -forward.x)


class CityTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        for module, name, value in ((w, 'terrain_generation', cities.GENERATION),
                                    (w, 'current_seed', 42), (w, 'world', {}),
                                    (w, 'generated_chunks', set()), (w, 'mob_root', object()),
                                    (pc, 'player', Player()), (dimensions, 'active', 'overworld'),
                                    (traffic, 'riding', None), (traffic, 'exit_requested', False),
                                    (traffic, 'active_city', None), (traffic, 'fleet', []),
                                    (traffic, '_scan_timer', 0.)):
            stack.enter_context(patch.object(module, name, value))
        target = locate.find_structure('city', 0, 0, 42)
        self.assertIsNotNone(target)
        self.city = next(city for city in cities.nearby(target[0], target[2], 42, 4)
                         if city.arrival == target)

    def test_existing_worlds_and_other_dimensions_keep_their_terrain(self):
        for module, name, value in ((w, 'terrain_generation', 2), (dimensions, 'active', 'shadow'),
                                    (dimensions, 'active', 'luna')):
            with patch.object(module, name, value):
                self.assertIsNone(locate.find_structure('city', 0, 0, 42))

    def test_real_chunks_contain_streets_stops_and_bounded_buildings(self):
        city = self.city
        x, y, z = city.x, city.y, city.z
        data = district(city)
        self.assertEqual(data[x+26, y, z], B('black_concrete'))
        self.assertEqual(data[x-26, y, z], B('black_concrete'))
        self.assertEqual(data[x+31, y+4, z], B('cyan_concrete'))
        self.assertEqual(data[x-31, y+4, z], B('cyan_concrete'))
        self.assertEqual(data[x+11, y+28, z+11], B('white_concrete'))
        self.assertEqual(data[x-11, y+8, z+11], B('spruce_planks'))
        self.assertEqual(data[x+11, y+4, z-11], B('spruce_planks'))
        self.assertFalse(any(by > y+28 for _, by, _ in data))
        for px, pz in ((x+26, z), (x+11, z+11)):
            generated = terrain.generate_chunk(*chunks.pos_to_chunk(px, pz), city.seed)
            self.assertEqual(generated[px, y, pz], data[px, y, pz])

    def test_coastal_city_builds_a_deck_over_water(self):
        city = next(city for city in cities.nearby(0, 0, 0, 4096) if city.pier)
        data = district(city)
        self.assertLess(terrain.profile(city.x, city.z+city.pier, city.seed)[1], WATER_LEVEL)
        for dx in range(-3, 4):
            self.assertEqual(data[city.x+dx, WATER_LEVEL+1, city.z+city.pier], B('spruce_planks'))

    def test_interiors_are_furnished_without_blocking_entrances_or_landings(self):
        city = self.city
        x, y, z = city.x, city.y, city.z
        data = district(city)
        # A low house has a kitchen, seating and a complete sleeping bag.
        self.assertEqual(data[x+15, y+1, z-14], B('iron_block'))
        self.assertIn(data[x+8, y+1, z-8], CHAIR_IDS)
        self.assertEqual(data[x+14, y+1, z-11], TABLE_ID)
        self.assertEqual(data[x+14, y+1, z-9], DONER_BED_ID)
        self.assertEqual(data[x+14, y+1, z-8], DONER_BED_HEAD_ID)
        # Villa bedrooms upstairs, office desks on a tower's intermediate floor.
        self.assertEqual(data[x-9, y+5, z+13], DONER_BED_ID)
        self.assertEqual(data[x+16, y+5, z+9], TABLE_ID)
        self.assertNotIn((x+16, y+6, z+9), data)
        self.assertEqual(data[x+16, y+25, z+14], DONER_BED_ID)
        for bx, bz, rx, rz, floors, _, _ in cities.BUILDINGS:
            furniture = {data.get((x+bx+dx, y+1, z+bz+dz))
                         for dx in range(1-rx, rx) for dz in range(1-rz, rz)}
            self.assertIn(TABLE_ID, furniture)
            self.assertTrue(furniture.intersection(CHAIR_IDS))
            for floor in range(floors):
                for dz in range(-rz+1, rz):
                    for dy in (1, 2):
                        self.assertNotIn((x+bx-1, y+4*floor+dy, z+bz+dz), data)
            for dz in (-rz, rz):
                self.assertNotIn((x+bx, y+1, z+bz+dz), data)
                self.assertNotIn((x+bx, y+2, z+bz+dz), data)

    def test_bus_waits_boards_and_delivers_passenger_to_next_stop(self):
        city = self.city
        w.world.update(district(city))
        w.generated_chunks.update(chunks.pos_to_chunk(x, z) for x, _, z in w.world)
        player = pc.player
        player.position = Vec3(city.x+cities.PAVEMENT+.5, city.y+1, city.z+.5)
        bus = Bus(city)
        traffic.fleet.append(bus)
        traffic.active_city = city
        camera_pos = player.position+Vec3(0, 1.55, .85)
        with patch.object(traffic, 'camera', SimpleNamespace(world_position=camera_pos,
                                                             forward=Vec3(-1, 0, 0))):
            self.assertTrue(traffic.interact())
        self.assertIs(traffic.riding, bus)
        for _ in range(160):
            traffic.update(.05)
        self.assertFalse(bus.at_stop)
        self.assertTrue(bus.door.enabled)
        self.assertGreater(player.position.z, city.z+3)
        self.assertTrue(traffic.request_exit())
        for _ in range(420):
            traffic.update(.05)
            if traffic.riding is None:
                break
        self.assertIsNone(traffic.riding)
        self.assertTrue(bus.at_stop)
        self.assertEqual(bus.index, 3)
        self.assertEqual(player.position, Vec3(city.x-cities.PAVEMENT+.5, city.y+1, city.z+.5))

    def test_added_road_obstacle_stops_the_bus(self):
        city = self.city
        bus = Bus(city)
        bus.wait = 0
        w.world.update(district(city))
        w.generated_chunks.update(chunks.pos_to_chunk(x, z) for x, _, z in w.world)
        obstacle = (city.x+cities.BUS_LANE, city.y+1, city.z+3)
        w.world[obstacle] = B('stone')
        bus.tick(.05, pc.player)
        self.assertEqual(bus.leg_distance, 0.)
        del w.world[obstacle]
        bus.tick(.05, pc.player)
        self.assertGreater(bus.leg_distance, 0.)
