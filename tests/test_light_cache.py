"""Verify that cached lighting follows geometry, power and the moving camera."""
import unittest
from unittest.mock import patch

from ursina import Vec3

from blocks.block_definitions import B
from systems import lighting, power
import world.world as w


class LightCacheTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)

    def put(self, pos, name):
        w.set_block(*pos, B(name) if name else 0, rebuild=False)

    def pixel(self, pos):
        x, y, z = (p-o for p, o in zip(pos, lighting._light_origin))
        index = (z*lighting.LIGHT_SIZE**2+y*lighting.LIGHT_SIZE+x)*3
        image = lighting._light_texture.get_ram_image_as('RGB')
        return tuple(image.get_element(index+i) for i in range(3))

    def test_scrolling_reuses_paths_and_transparent_edits_keep_them(self):
        position = (0, 3, 0)
        self.put(position, 'lantern')
        with patch.object(lighting, 'camera') as camera:
            camera.world_position = Vec3(0, 4, 0)
            lighting._update_local_lights()
            path = lighting._light_paths[position]
            camera.world_position = Vec3(8, 4, 0)
            self.put((1, 3, 0), 'glass')
            lighting._update_local_lights()
            self.assertIs(lighting._light_paths[position], path)
            self.assertGreater(self.pixel((2, 3, 0))[0], 0)
            with patch.object(lighting, '_compose_lights', wraps=lighting._compose_lights) as compose:
                camera.world_position = Vec3(0, 4, 0)
                lighting._update_local_lights()
                compose.assert_not_called()
            self.put((1, 3, 0), 'stone')
            lighting._update_local_lights()
            self.assertIsNot(lighting._light_paths[position], path)
            self.assertEqual(self.pixel((1, 3, 0)), (0, 0, 0))
            camera.world_position = Vec3(8, 4, 0)
            lighting._update_local_lights()
            self.assertEqual(self.pixel((1, 3, 0)), (0, 0, 0))

    def test_chunk_changes_only_discard_paths_that_can_reach_the_chunk(self):
        self.put((15, 2, 0), 'lantern')
        self.put((-16, 2, 0), 'sea_lantern')
        with patch.object(lighting, 'camera') as camera, patch.object(lighting, 'LIGHT_WORK_SECONDS', 1):
            camera.world_position = Vec3(0, 4, 0)
            lighting._update_local_lights()
            near = lighting._light_paths[(15, 2, 0)]
            far = lighting._light_paths[(-16, 2, 0)]
            lighting.chunk_changed(2, 0)
            lighting._update_local_lights()
            self.assertIs(lighting._light_paths[(15, 2, 0)], near)
            lighting.chunk_changed(1, 0)
            self.assertNotIn((15, 2, 0), lighting._light_paths)
            lighting._update_local_lights()
            self.assertIsNot(lighting._light_paths[(15, 2, 0)], near)
            self.assertIs(lighting._light_paths[(-16, 2, 0)], far)

    def test_power_changes_brightness_without_rebuilding_the_path(self):
        pos = (0, 3, 0)
        self.put(pos, 'electric_lamp')
        with patch.object(lighting, 'camera') as camera, patch.object(power, 'powered', {pos: 1.}):
            camera.world_position = Vec3(0, 4, 0)
            lighting._update_local_lights()
            path = lighting._light_paths[pos]
            bright = self.pixel((1, 3, 0))[0]
            power.powered[pos] = .5
            lighting._update_local_lights()
            self.assertIs(lighting._light_paths[pos], path)
            self.assertAlmostEqual(self.pixel((1, 3, 0))[0], bright/2, delta=1)
            power.powered[pos] = 0.
            lighting._update_local_lights()
            self.assertEqual(self.pixel((1, 3, 0)), (0, 0, 0))

    def test_roof_texture_preserves_overlap_and_refreshes_new_or_edited_columns(self):
        self.put((1, 30, 2), 'stone')
        self.put((260, 20, -8), 'glass')
        lighting._update_roofs((-256, -256))
        old = lighting._image.get_xel(257, 253)
        lighting._update_roofs((-240, -272))
        self.assertEqual(lighting._image.get_xel(241, 237), old)
        x, row = 500, 247
        pixel = lighting._image.get_xel(x, row)
        self.assertGreater(pixel.x, 0)
        self.assertEqual(pixel.y, 0.)
        self.put((260, 20, -8), None)
        lighting._update_roofs((-240, -272))
        self.assertEqual(tuple(lighting._image.get_xel(x, row)), (0., 0., 0.))
