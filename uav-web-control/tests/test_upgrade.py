import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from fastapi.testclient import TestClient
from webapp.app import create_app
from uav_core.waypoints import WaypointMission, validate_points
from uav_core.evaluation import evaluate
from webapp.gimbal import Gimbal

class UpgradeTests(unittest.TestCase):
    def test_route_offsets_and_home(self):
        b=SimpleNamespace(position=(2,3,0),sim=4,velocity_ready=lambda:True)
        r=SimpleNamespace(event=lambda *a:None)
        m=WaypointMission(b,r,3,1,[(1,0),(1,2)])
        m.event=lambda *a:None
        m.wait=lambda *a:None
        m.prepare()
        self.assertEqual(m.points,[(3,3,3),(3,5,3),(2,3,3)])
        for bad in ([],[(float('nan'),0)],[(11,0)],[(0,0)]*9):
            with self.assertRaises(ValueError):validate_points(bad)

    def test_api_route_validation(self):
        app=create_app()
        c=TestClient(app)
        h={'X-UAV-Control':'local'}
        for body in ({'mission_type':'waypoints'}, {'mission_type':'waypoints','points':[{'x':11,'y':0}]}):
            self.assertEqual(c.post('/api/mission',json=body,headers=h).status_code,422)
        with patch.object(app.state.manager,'submit') as submit:
            self.assertEqual(c.post('/api/mission',json={'mission_type':'waypoints','points':[{'x':1,'y':2}]},headers=h).status_code,202)
            self.assertEqual(submit.call_args.kwargs['points'],[(1.,2.)])
        c.close()

    def test_metrics_exclude_takeoff(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'t.csv'
            p.write_text('sim_s,phase,x_m,y_m,z_m\n0,TAKEOFF,0,0,0\n1,HOLD,0,0,2\n2,WAYPOINT_1,0,1,4\n')
            e=evaluate(p,{'altitude':3})
            self.assertEqual(e['altitude_rmse_m'],1)
            self.assertEqual(e['altitude_samples'],2)

    @patch('webapp.gimbal.subprocess.run')
    def test_feedback_partial_timeout(self, run):
        import subprocess
        run.side_effect=subprocess.TimeoutExpired('gz',1,output=b'joint { name: "pitch_joint" axis1 { xyz { x:1 } position: 0.7 velocity: 0 } }')
        self.assertAlmostEqual(Gimbal().feedback()['measured_pitch_deg'],40.107,places=2)

    @patch('webapp.gimbal.time.sleep')
    @patch('webapp.gimbal.subprocess.run')
    def test_smooth_steps_end_at_target(self, run, sleep):
        import subprocess
        run.side_effect=[subprocess.CompletedProcess([],0,'Subscribers: gz.msgs.Double','')]+[subprocess.CompletedProcess([],0,'','')]*8
        g=Gimbal()
        with patch.object(g,'feedback',return_value={'measured_pitch_deg':0}):g.command(60,smooth=True)
        self.assertEqual(run.call_count,7)
        self.assertIn('1.047197551197',run.call_args.args[0][-1])
