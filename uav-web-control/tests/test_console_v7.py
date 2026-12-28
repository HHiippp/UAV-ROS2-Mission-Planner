import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from webapp.app import MissionInput, create_app
from webapp.history import History
from webapp.manager import Manager
from uav_core.patterns import pattern_points,validate_levels,comparable_config

class ConsoleTests(unittest.TestCase):
    def test_generated_routes_stay_in_bounds_and_close(self):
        for kind in ('rectangle','circle','survey'):
            for config in ({},{'length':10,'width':10,'radius':5,'lanes':6}):
                pts=pattern_points(kind,config)
                self.assertEqual(pts[-1],(0,0))
                self.assertTrue(all(abs(x)<=10 and abs(y)<=10 for x,y in pts))
                self.assertLessEqual(len(pts),40)
        with self.assertRaises(ValueError):pattern_points('circle',{'radius':6})
        with self.assertRaises(ValueError):pattern_points('survey',{'lanes':2.5})

    def test_altitude_validation_and_unused_settings(self):
        for levels in ([],[0,3],[2,float('nan')],[2]*7):
            with self.assertRaises(ValueError):validate_levels(levels)
        with self.assertRaises(ValueError):MissionInput(mission_type='altitude_steps',levels=[11])
        self.assertEqual(comparable_config({'mission_type':'hover','altitude':3,'hold':5,'side':4}),comparable_config({'mission_type':'hover','altitude':3,'hold':5,'side':9}))
        self.assertNotEqual(comparable_config({'mission_type':'circle','pattern':{'radius':2}}),comparable_config({'mission_type':'circle','pattern':{'radius':3}}))

    def test_api_queues_pattern_without_extra_custom_point_capacity(self):
        import time
        with tempfile.TemporaryDirectory() as root:
            m=Manager(root);m.worker_ready=True
            m.data=dict(position={'x':0,'y':0,'z':0},status=dict(armed=False,flying=False,failsafe=[]),status_received=time.monotonic(),pose_received=time.monotonic(),clock_changed=time.monotonic())
            c=TestClient(create_app(m,root));headers={'X-UAV-Control':'local'}
            self.assertEqual(c.post('/api/mission',headers=headers,json={'mission_type':'circle','radius':5}).status_code,202)
            job=m.jobs.get_nowait();self.assertEqual(job[3],'circle');self.assertEqual(len(job[6]),24)
            self.assertEqual(c.post('/api/mission',headers=headers,json={'mission_type':'waypoints','points':[{'x':0,'y':0}]*9}).status_code,422)
            c.close()

    def test_resource_history_keeps_missing_values_unknown(self):
        with tempfile.TemporaryDirectory() as root:
            folder=Path(root)/'a';folder.mkdir()
            (folder/'summary.json').write_text('{}')
            (folder/'performance.csv').write_text('wall_elapsed_s,wsl_cpu_percent,wsl_ram_used_mb,rtf\n0,50,2048,0.6\n1,,2049,\n')
            d=History(root).detail('a');self.assertEqual(d['resources'][0]['ram'],2048)
            self.assertIsNone(d['resources'][1]['cpu']);self.assertIsNone(d['performance'])
