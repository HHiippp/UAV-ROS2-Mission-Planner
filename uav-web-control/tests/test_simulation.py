import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch
from webapp.simulation import Simulator
from webapp.manager import Manager
from uav_core.policy import square_points, velocity_to_target

class Tests(unittest.TestCase):
    def test_pause_and_resume_transport(self):
        s=Simulator()
        with patch('webapp.simulation.subprocess.run', return_value=subprocess.CompletedProcess([],0,'data: true\n','')) as run:
            s.control(True)
            self.assertTrue(s.paused)
            self.assertIn('pause: true',run.call_args.args[0])
            s.control(False)
            self.assertFalse(s.paused)
            self.assertIn('pause: false',run.call_args.args[0])
    def test_failed_pause_does_not_claim_success(self):
        s=Simulator()
        with patch('webapp.simulation.subprocess.run', return_value=subprocess.CompletedProcess([],0,'data: false\n','')):
            with self.assertRaises(ValueError):s.control(True)
        self.assertIsNone(s.paused)
    def test_no_pause_midmission_or_armed(self):
        with tempfile.TemporaryDirectory() as root:
            m=Manager(root);m.active=True
            with self.assertRaises(ValueError):m.simulation_control(True)
            m.active=False;m.worker_ready=True
            now=time.monotonic()
            m.data=dict(status=dict(armed=True,flying=False,failsafe=[]),position=dict(x=0,y=0,z=0),status_received=now,pose_received=now,clock_changed=now)
            with self.assertRaises(ValueError):m.simulation_control(True)
    def test_resume_allowed_when_clock_stale(self):
        with tempfile.TemporaryDirectory() as root:
            m=Manager(root);m.simulator.paused=True
            with patch('webapp.simulation.subprocess.run', return_value=subprocess.CompletedProcess([],0,'data: true','')):
                self.assertFalse(m.simulation_control(False)['paused'])
    def test_paused_blocks_new_mission(self):
        with tempfile.TemporaryDirectory() as root:
            m=Manager(root);m.simulator.paused=True
            with self.assertRaises(ValueError):m.submit('mission')
    def test_square_enu_and_limits(self):
        self.assertEqual(square_points(1,2,3),[(4,2),(4,5),(1,5),(1,2)])
        v=velocity_to_target((0,0,0),(100,100,100))
        self.assertLessEqual((v[0]**2+v[1]**2)**.5,.800001)
        self.assertEqual(v[2],.5)
        self.assertEqual(velocity_to_target((1,2,3),(1,2,3)),(0,0,0))
