import json
import tempfile
import time
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from webapp.app import create_app
from webapp.manager import Manager
from webapp.history import History

HEADERS = {'X-UAV-Control': 'local'}

class FakeManager(Manager):
    def start(self):
        pass
    def stop(self):
        pass

class WebTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.manager = FakeManager(self.temp.name)
        self.app = create_app(self.manager, self.temp.name)
        self.client = TestClient(self.app)
    def tearDown(self):
        self.client.close()
        self.temp.cleanup()
    def ready(self):
        self.manager.worker_ready = True
        now = time.monotonic()
        self.manager.data = dict(status=dict(armed=False,flying=False,mode=0,failsafe=[]),
                                 position=dict(x=0,y=0,z=0),sim_s=10,
                                 status_received=now,pose_received=now,clock_changed=now)
    def test_offline_does_not_accept_mission(self):
        response=self.client.post('/api/mission',json={},headers=HEADERS)
        self.assertEqual(response.status_code,409)
    def test_validation_nan_bounds(self):
        self.ready()
        for body in ({'altitude':11},{'hold':0}):
            self.assertEqual(self.client.post('/api/mission',json=body,headers=HEADERS).status_code,422)
    def test_local_header_and_origin(self):
        self.ready()
        self.assertEqual(self.client.post('/api/mission',json={}).status_code,403)
        self.assertEqual(self.client.post('/api/mission',json={},headers={**HEADERS,'Origin':'https://other.example'}).status_code,403)
    def test_double_start_and_land_cancels(self):
        self.ready()
        self.assertEqual(self.client.post('/api/mission',json={},headers=HEADERS).status_code,202)
        self.assertEqual(self.client.post('/api/mission',json={},headers=HEADERS).status_code,409)
        self.assertEqual(self.client.post('/api/land',headers=HEADERS).status_code,202)
        self.assertTrue(self.manager.abort.is_set())
        self.assertEqual(self.manager.jobs.qsize(),1)
    def test_armed_refuses_start(self):
        self.ready()
        self.manager.data['status']['armed']=True
        self.assertEqual(self.client.post('/api/mission',json={},headers=HEADERS).status_code,409)
    def test_stale_data_disconnected(self):
        self.ready()
        self.manager.data['pose_received']-=20
        self.assertFalse(self.client.get('/api/status').json()['connected'])
        self.assertEqual(self.client.post('/api/mission',json={},headers=HEADERS).status_code,409)
    def test_history_and_download(self):
        folder=Path(self.temp.name)/'20261108_test'
        folder.mkdir()
        (folder/'summary.json').write_text(json.dumps(dict(outcome='success',reason='test')))
        (folder/'telemetry.csv').write_text('sim_s,z_m,phase\n1,0,CONNECT\n2,3,HOLD\n')
        self.assertEqual(len(self.client.get('/api/runs').json()),1)
        detail=self.client.get('/api/runs/20261108_test').json()
        self.assertEqual(detail['points'][-1]['z'],3)
        self.assertEqual(self.client.get('/api/runs/20261108_test/download/telemetry.csv').status_code,200)
        self.assertEqual(self.client.get('/api/runs/20261108_test/download/secrets.txt').status_code,404)
        with self.assertRaises(ValueError):
            History(self.temp.name).folder('../escape')
    def test_static_assets(self):
        for path in ('/','/static/style.css','/static/app.js'):
            self.assertEqual(self.client.get(path).status_code,200)
    def test_camera_and_performance_api(self):
        self.assertEqual(self.client.get('/api/camera/frame.jpg').status_code,404)
        self.assertEqual(self.client.post('/api/camera',json={'enabled':True},headers=HEADERS).status_code,200)
        self.assertTrue(self.client.get('/api/camera').json()['enabled'])
        self.manager.camera.jpeg=b'JPEG_TEST'
        response=self.client.get('/api/camera/frame.jpg?download=true')
        self.assertEqual(response.content,b'JPEG_TEST')
        self.assertIn('attachment',response.headers['content-disposition'])
        self.assertEqual(self.client.get('/api/performance').status_code,200)
        self.client.post('/api/camera',json={'enabled':False},headers=HEADERS)
        self.assertEqual(self.client.get('/api/camera/frame.jpg').status_code,404)

    def test_idle_land_is_queued(self):
        self.ready()
        self.assertEqual(self.client.post('/api/land',headers=HEADERS).status_code,202)
        self.assertEqual(self.manager.jobs.get_nowait()[0],'land')

if __name__=='__main__':
    unittest.main()
