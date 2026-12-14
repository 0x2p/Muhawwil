"""Regression checks for motion in both desktop themes and the saved override."""
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from app import settings
from app.desktop_wheel import Wheel
from app.gsap_motion import GsapMotion
from app.wheel_surface import opening_surface, render


class MotionReleaseTests(unittest.TestCase):
    def test_motion_setting_is_optional_and_survives_other_changes(self):
        with TemporaryDirectory() as temp, patch.object(settings, 'CONFIG', Path(temp)/'preferences.json'):
            self.assertNotIn('motionEnabled', settings.load())
            wheel = Wheel.__new__(Wheel)
            for enabled in (False, True):
                settings.save(temp, motion=enabled)
                settings.set_theme('dark')
                settings.save(temp, 'F8')
                wheel.motion_enabled = settings.load()['motionEnabled']
                self.assertEqual(wheel.reduced_motion(), not enabled)

    def test_wheel_opens_and_tracks_hover_in_both_themes(self):
        wheel = Wheel.__new__(Wheel)
        wheel.items = ['PNG','JPG','PDF','ZIP']
        wheel.active = wheel.motion_enabled = True
        wheel.motion = GsapMotion()
        try:
            for theme in ('dark','light'):
                with self.subTest(theme=theme):
                    wheel.wheel_theme = theme
                    wheel.highlight = None
                    wheel.weights = [0.] * 4
                    wheel.open_scale, wheel.open_rotation = wheel.wheel_opening_pose(0)
                    poses = []
                    def paint():
                        image = render(tuple(wheel.items), wheel.weights, theme, wheel.highlight)
                        frame = opening_surface(image, wheel.open_scale, wheel.open_rotation)
                        self.assertTrue(frame.getbbox())
                        poses.append((wheel.open_scale,wheel.open_rotation))
                    wheel.draw = paint
                    wheel.start_opening(False)
                    deadline = time.monotonic() + 3
                    while time.monotonic() < deadline:
                        wheel.render_motion_frame()
                        if poses and wheel.highlight is None:
                            wheel.highlight = 1
                            wheel.transition()
                        if wheel.open_scale == 1 and wheel.open_rotation == 0 and wheel.weights[1] == 1:
                            break
                        time.sleep(.005)
                    self.assertTrue(any(.82 < s < 1 and -12 < r < 0 for s,r in poses))
                    self.assertEqual(poses[-1],(1,0))
                    self.assertEqual(wheel.weights[1],1)
                    wheel.motion.stop()
        finally:
            wheel.motion.close()
