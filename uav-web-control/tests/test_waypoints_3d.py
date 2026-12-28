import math
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from unittest.mock import patch
from webapp.app import create_app
from uav_core.routes import validate_points,world_route
from uav_core.evaluation import evaluate

class Route3DTests(unittest.TestCase):
    def test_old_xy_fallback_and_final_altitude(self):
        self.assertEqual(world_route([(1,2),(2,3,5)],4,6,3),[(5,8,3),(6,9,5),(4,6,5)])
        self.assertEqual(world_route([(0,0,5)],4,6,3),[(4,6,5)])
        for bad in ([(0,0,0)],[(0,0,-1)],[(0,0,11)],[(0,0,float('nan'))],[(0,0,3,4)],[(0,'bad',3)]):
            with self.assertRaises(ValueError):validate_points(bad)
        self.assertEqual(validate_points([(1,2),(1,2,5)]),[(1,2),(1,2,5)])

    def test_api_preserves_z_and_rejects_invalid_height(self):
        app=create_app();client=TestClient(app);headers={'X-UAV-Control':'local'}
        with patch.object(app.state.manager,'submit') as submit:
            r=client.post('/api/mission',headers=headers,json={'mission_type':'waypoints','points':[{'x':1,'y':2,'z':5},{'x':0,'y':0}]})
            self.assertEqual(r.status_code,202)
            self.assertEqual(submit.call_args.kwargs['points'],[(1,2,5),(0,0)])
        for z in (0,-1,11):
            self.assertEqual(client.post('/api/mission',headers=headers,json={'mission_type':'waypoints','points':[{'x':1,'y':2,'z':z}]}).status_code,422)
        client.close()

    def test_scoring_targets_each_waypoint_and_3d_segment(self):
        with tempfile.TemporaryDirectory() as folder:
            file=Path(folder)/'telemetry.csv'
            file.write_text('sim_s,phase,x_m,y_m,z_m\n0,HOLD,0,0,3\n1,WAYPOINT_1,1,0,4\n2,WAYPOINT_1,2,0,5\n3,WAYPOINT_2,2,0,6\n4,WAYPOINT_2,2,0,7\n')
            result=evaluate(file,{'mission_type':'waypoints','altitude':3,'points':[(2,0,5),(2,0,7)]})
            self.assertAlmostEqual(result['altitude_rmse_m'],math.sqrt(2/5))
            self.assertAlmostEqual(result['route_3d_rmse_m'],0)
            self.assertAlmostEqual(result['route_rmse_m'],0)
