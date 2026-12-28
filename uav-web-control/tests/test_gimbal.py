import subprocess
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from webapp.app import create_app
from webapp.gimbal import Gimbal


class GimbalTests(unittest.TestCase):
    @patch('webapp.gimbal.subprocess.run')
    def test_transport_and_units(self, run):
        run.side_effect = [subprocess.CompletedProcess([], 0, 'Subscribers [Address, Message Type]:\n tcp://local, gz.msgs.Double', ''), subprocess.CompletedProcess([], 0, '', '')]
        result = Gimbal().command(68.8)
        self.assertTrue(result['sent'])
        args = run.call_args.args[0]
        self.assertEqual(args[args.index('-t')+1], '/gimbal/cmd_pitch')
        self.assertAlmostEqual(float(args[-1].split(':')[1]), 1.200786525, places=7)

    @patch('webapp.gimbal.subprocess.run')
    def test_missing_receiver(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, 'No publishers\nNo subscribers', '')
        with self.assertRaises(ValueError):
            Gimbal().command(0)
        self.assertEqual(run.call_count, 1)

    @patch('webapp.gimbal.subprocess.run', side_effect=subprocess.TimeoutExpired('gz', 4))
    def test_timeout_releases_lock(self, run):
        g = Gimbal()
        with self.assertRaises(ValueError):
            g.command(0)
        self.assertFalse(g.lock.locked())

    def test_api_validation_pause_and_origin(self):
        app = create_app()
        client = TestClient(app)
        headers = {'X-UAV-Control': 'local'}
        self.assertEqual(client.post('/api/camera/gimbal', json={'pitch_deg':0}).status_code, 403)
        self.assertEqual(client.post('/api/camera/gimbal', json={'pitch_deg':81}, headers=headers).status_code, 422)
        self.assertEqual(client.post('/api/camera/gimbal', json={'pitch_deg':0}, headers={**headers,'Origin':'https://bad.example'}).status_code,403)
        app.state.manager.simulator.paused = True
        self.assertEqual(client.post('/api/camera/gimbal', json={'pitch_deg':0}, headers=headers).status_code,409)
        app.state.manager.simulator.paused = False
        with patch.object(app.state.gimbal, 'command', return_value={'sent':True}) as command:
            self.assertEqual(client.post('/api/camera/gimbal', json={'pitch_deg':-17.2}, headers=headers).status_code,200)
            command.assert_called_once_with(-17.2)
        client.close()
