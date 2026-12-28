import io
import json
import tempfile
import time
import unittest
from types import SimpleNamespace as NS
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from webapp.camera import Camera, encode_image
from webapp.performance import Rates, Performance, classify_process, real_time_factor

class ObservationTests(unittest.TestCase):
    def test_bgr_padded_stride(self):
        msg=NS(encoding='bgr8',width=2,height=1,step=8,data=bytes([0,0,255,0,255,0,0,0]))
        jpeg,size=encode_image(msg)
        self.assertEqual(size,(2,1))
        self.assertEqual(Image.open(io.BytesIO(jpeg)).mode,'RGB')
    def test_mono_and_resize(self):
        msg=NS(encoding='mono8',width=800,height=600,step=800,data=bytes(800*600))
        jpeg,size=encode_image(msg)
        self.assertEqual(size,(640,480))
    def test_bad_images_rejected(self):
        for msg in [NS(encoding='16UC1'),NS(encoding='rgb8',width=2,height=2,step=1,data=b''),NS(encoding='rgb8',width=99999,height=2)]:
            with self.assertRaises(ValueError):encode_image(msg)
    def test_disable_clears_camera_frame(self):
        c=Camera();c.start()
        try:
            c.set_enabled(True)
            c.receive(NS(encoding='rgb8',width=1,height=1,step=3,data=b'\xff\x00\x00'))
            deadline=time.monotonic()+2
            while c.frame() is None and time.monotonic()<deadline:time.sleep(.01)
            self.assertIsNotNone(c.frame())
            c.set_enabled(False)
            self.assertIsNone(c.frame())
            self.assertFalse(c.snapshot()['enabled'])
        finally:c.stop()
    def test_rates_wall_window(self):
        with patch('webapp.performance.time.monotonic',return_value=100) as clock:
            r=Rates();r.note('pose');r.note('pose')
            clock.return_value=102
            self.assertEqual(r.snapshot()['pose'],1)
            clock.return_value=106
            self.assertEqual(r.snapshot()['pose'],0)
    def test_rtf_pause_reset_missing(self):
        self.assertEqual(real_time_factor(1,10,3,11),.5)
        self.assertEqual(real_time_factor(1,10,3,10),0)
        self.assertIsNone(real_time_factor(1,10,3,0))
        self.assertIsNone(real_time_factor(1,None,3,2))
    def test_classification(self):
        self.assertEqual(classify_process(2,'ruby',['ruby','/usr/bin/gz','sim','-s'],1),'gazebo')
        self.assertEqual(classify_process(1,'python3',[],1),'backend')
        self.assertEqual(classify_process(3,'arducopter',[],1),'ardupilot')
        self.assertIsNone(classify_process(4,'bash',['echo','gz'],1))
    def test_performance_files_and_real_backend_process(self):
        c=Camera();state={'sim_s':10,'phase':'HOLD'}
        p=Performance(lambda:state,c)
        with tempfile.TemporaryDirectory() as root:
            p.begin(root);p.sample();p.sample();p.end()
            self.assertTrue((Path(root)/'performance.csv').is_file())
            data=json.loads((Path(root)/'performance_summary.json').read_text())
            self.assertEqual(data['samples'],2)
            self.assertGreater(p.snapshot()['current']['groups']['backend']['rss_mb'],0)
            self.assertIsNotNone(p.snapshot()['current']['groups']['backend']['cpu_percent_1core'])
