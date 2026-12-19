"""Verify that the live command reports real frame intervals and nested timings."""
import tempfile
import unittest
from collections import deque
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from systems import commands, performance_debug as debug
from ui import localization as loc


class PerformanceDebugTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        directory = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        for module, name, value in ((debug, 'active', False), (debug, '_pending', None),
                                    (debug, '_frames', deque(maxlen=debug.MAX_FRAMES)),
                                    (debug, 'REPORT_DIR', directory), (commands, 'cheats_enabled', False),
                                    (loc, 'current_language', 'en')):
            stack.enter_context(patch.object(module, name, value))
        self.clock = stack.enter_context(patch.object(debug, 'perf_counter'))

    def frame(self, time, x, queued=0):
        self.clock.return_value = time
        debug.begin_frame((x, 80., 0.), queued)

    def test_command_reports_separate_frame_rates_and_excludes_chat_gap(self):
        self.assertIn('Recording started', commands.execute('/debug'))
        self.frame(1., 0.)
        self.frame(1.02, 0.)
        self.frame(1.42, 1., queued=12)
        debug.begin_frame()  # Chat/pause discards the incomplete interval.
        self.frame(20., 1.)
        self.frame(20.3, 2.)
        self.assertIn('Moving: 2.9 FPS', commands.execute('/debug status'))
        result = commands.execute('/debug stop')
        self.assertIn('Standing: 50.0 FPS, 1% low 50.0', result)
        self.assertIn('Moving: 2.9 FPS, 1% low 2.5', result)
        self.assertFalse(debug.active)
        (report,) = debug.REPORT_DIR.glob('performance-*.txt')
        text = report.read_text(encoding='utf-8')
        self.assertIn('Overall | 3 frames in 0.72 s', text)
        self.assertIn('Unattributed (engine, rendering, waiting, other work)', text)

    def test_nested_stages_are_counted_once_and_written_to_report(self):
        commands.execute('/debug start')
        self.frame(1., 0., queued=5)

        def chunk_work():
            return debug.measure('Terrain generation', lambda: 'generated')

        self.clock.side_effect = [1.01, 1.02, 1.05, 1.11]
        self.assertEqual(debug.measure('Chunk streaming', chunk_work), 'generated')
        self.clock.side_effect = None
        self.frame(1.20, 1.)
        result = commands.execute('/debug')
        self.assertIn('Chunk streaming (70.00 ms/frame', result)
        (report,) = debug.REPORT_DIR.glob('performance-*.txt')
        text = report.read_text(encoding='utf-8')
        self.assertIn('Terrain generation 30.0 ms', text)
        self.assertIn('queued 5', text)

    def test_empty_recording_does_not_create_report(self):
        commands.execute('/debug start')
        self.frame(1., 0.)
        self.assertIn('No gameplay frames', commands.execute('/debug stop'))
        self.assertEqual(list(debug.REPORT_DIR.iterdir()), [])
