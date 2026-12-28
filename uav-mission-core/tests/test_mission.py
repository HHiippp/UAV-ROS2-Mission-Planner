import sys
import types
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

# ROS message stubs for testing orchestration without a ROS installation.
srv = types.ModuleType('ardupilot_msgs.srv')
class Request:
    def __init__(self, **kw):
        self.__dict__.update(kw)
for name in ('ArmMotors', 'Takeoff'):
    setattr(srv, name, NS(Request=Request))
sys.modules['ardupilot_msgs'] = types.ModuleType('ardupilot_msgs')
sys.modules['ardupilot_msgs.srv'] = srv
std = types.ModuleType('std_srvs.srv')
std.Trigger = NS(Request=Request)
sys.modules['std_srvs'] = types.ModuleType('std_srvs')
sys.modules['std_srvs.srv'] = std
from uav_core.mission import Mission
from uav_core.policy import StableWindow, validate

class Recorder:
    def __init__(self):
        self.events = []
    def event(self, phase, *args):
        self.events.append(phase)
    def row(self, row):
        pass

class Bridge:
    def __init__(self):
        self.sim = 1.0
        self.wall = 100.0
        self.status_wall = self.pose_wall = self.clock_wall = self.wall
        self.position = (0, 0, 0)
        self.status = NS(armed=False, flying=False, mode=0, failsafe=[])
        self.clock_reset = False
        self.samples = 0
        self.calls = []
        self.takeoff = False
        self.reject_prearm = False
    def fresh(self):
        return True
    def spin(self):
        self.sim += .5
        self.wall += 1.5  # deliberately slower simulation
        self.status_wall = self.pose_wall = self.clock_wall = self.wall
        self.samples += 1
        if self.takeoff and self.status.mode == 4:
            self.position = (0, 0, min(3, self.position[2] + .5))
            self.status.flying = True
        if self.status.mode == 9:
            self.position = (0, 0, max(0, self.position[2] - .5))
            if self.position[2] == 0:
                self.status.armed = self.status.flying = False
    def mode(self, mode):
        self.calls.append(('mode', mode))
        self.status.mode = mode
    def request(self, key, req):
        self.calls.append((key, req))
        if key == 'prearm':
            return NS(success=not self.reject_prearm, message='prearm test')
        if key == 'arm':
            self.status.armed = req.arm
            return NS(result=True)
        if key == 'takeoff':
            self.takeoff = True
            return NS(status=True)

class Tests(unittest.TestCase):
    def test_hold_resets_outside_band(self):
        s = StableWindow(10)
        self.assertFalse(s.update(1, True))
        self.assertFalse(s.update(9, True))
        self.assertFalse(s.update(10, False))
        self.assertFalse(s.update(11, True))
        self.assertFalse(s.update(20, True))
        self.assertTrue(s.update(21, True))
    def test_validation_rejects_nonfinite(self):
        for v in (float('nan'), float('inf'), 0, 11):
            with self.assertRaises(ValueError):
                validate(v, 10)
    def test_full_mission_slow_clock(self):
        b, r = Bridge(), Recorder()
        with patch('uav_core.mission.time.monotonic', lambda: b.wall):
            m = Mission(b, r, 3, 10)
            m.run()
        self.assertEqual(r.events[-1], 'DONE')
        self.assertFalse(b.status.armed)
        self.assertEqual([v for k,v in b.calls if k == 'mode'], [4,9])
        self.assertGreaterEqual(b.sim, 17)
    def test_prearm_failure_never_arms(self):
        b, r = Bridge(), Recorder()
        b.reject_prearm = True
        with patch('uav_core.mission.time.monotonic', lambda: b.wall):
            m = Mission(b, r, 3, 10)
            with self.assertRaisesRegex(RuntimeError, 'Prearm'):
                m.run()
            m.recover()
        self.assertNotIn('arm', [k for k,v in b.calls])
        self.assertNotIn(9, [v for k,v in b.calls if k == 'mode'])
    def test_recovery_requests_land_without_forced_disarm(self):
        b, r = Bridge(), Recorder()
        b.status.armed = b.status.flying = True
        b.position = (0,0,3)
        with patch('uav_core.mission.time.monotonic', lambda: b.wall):
            m = Mission(b, r, 3, 10)
            m.arm_attempted = True
            result = m.recover()
        self.assertIn('confirmed', result)
        self.assertEqual(b.calls, [('mode',9)])
    def test_stale_data_aborts(self):
        b, r = Bridge(), Recorder()
        b.fresh = lambda: False
        m = Mission(b,r,3,10)
        with self.assertRaisesRegex(RuntimeError, 'stale'):
            m.tick()
    def test_clock_reset_aborts(self):
        b, r = Bridge(), Recorder()
        b.clock_reset = True
        m = Mission(b,r,3,10)
        with self.assertRaisesRegex(RuntimeError, 'clock reset'):
            m.tick()

if __name__ == '__main__':
    unittest.main()
