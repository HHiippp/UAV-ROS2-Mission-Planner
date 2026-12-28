"""Exercise real Manager/Mission orchestration with a fake ROS transport."""
import json
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from webapp.manager import Manager

class Req:
    def __init__(self, **kw):
        self.__dict__.update(kw)

class Transport:
    calls = []
    def __init__(self, prefix):
        self.sim=1.
        self.samples=0
        self.clock_reset=False
        self.status=NS(armed=False,flying=False,mode=0,failsafe=[])
        self.position=(0,0,0.)
        self.status_wall=self.pose_wall=self.clock_wall=time.monotonic()
        self.target=0
        self.command_velocity=None
    def spin(self):
        time.sleep(.001)
        self.sim+=.5
        self.samples+=1
        self.status_wall=self.pose_wall=self.clock_wall=time.monotonic()
        if self.command_velocity is not None and self.status.mode==4:
            self.position=tuple(p+v*.5 for p,v in zip(self.position,self.command_velocity))
        elif self.target and self.status.mode==4:
            self.position=(0,0,min(self.target,self.position[2]+.5))
            self.status.flying=True
        if self.status.mode==9:
            self.position=(0,0,max(0,self.position[2]-.5))
            if self.position[2]==0:
                self.status.armed=self.status.flying=False
    def fresh(self):
        return True
    def mode(self, value):
        self.calls.append(('mode',value))
        self.status.mode=value
    def request(self,key,req):
        self.calls.append((key,req))
        if key=='prearm':
            return NS(success=True,message='')
        if key=='arm':
            self.status.armed=req.arm
            return NS(result=True)
        if key=='takeoff':
            self.target=req.alt
            return NS(status=True)
    def velocity_ready(self):
        return True
    def velocity(self, *values):
        self.command_velocity=values
    def destroy_node(self):
        pass

class WorkerTests(unittest.TestCase):
    def execute(self, cancel, mission_type="hover", auto_pause=False, pattern=None, points=None):
        ros=types.ModuleType('rclpy')
        ros.init=lambda **kw: None
        ros.ok=lambda: True
        ros.shutdown=lambda: None
        signals=types.ModuleType('rclpy.signals')
        signals.SignalHandlerOptions=NS(NO=0)
        bridge=types.ModuleType('uav_core.bridge');bridge.Bridge=Transport
        ap=types.ModuleType('ardupilot_msgs.srv')
        ap.ArmMotors=ap.Takeoff=NS(Request=Req)
        std=types.ModuleType('std_srvs.srv');std.Trigger=NS(Request=Req)
        qos=types.ModuleType('rclpy.qos');qos.qos_profile_sensor_data=object()
        sensor=types.ModuleType('sensor_msgs.msg');sensor.Image=object
        mods={'rclpy.qos':qos,'sensor_msgs':types.ModuleType('sensor_msgs'),'sensor_msgs.msg':sensor,'rclpy':ros,'rclpy.signals':signals,'uav_core.bridge':bridge,
              'ardupilot_msgs':types.ModuleType('ardupilot_msgs'),'ardupilot_msgs.srv':ap,
              'std_srvs':types.ModuleType('std_srvs'),'std_srvs.srv':std}
        # Existing Mission class may already be imported by the core tests; its request stubs are compatible.
        with tempfile.TemporaryDirectory() as root, patch.dict(sys.modules,mods):
            m=Manager(root)
            Transport.calls=[]
            base_event=m.event
            phase_positions={}
            def event(phase,message):
                base_event(phase,message)
                phase_positions[phase]=m.snapshot().get("position")
                if cancel and phase=='HOLD':
                    m.abort.set()
            m.event=event
            m.start()
            try:
                deadline=time.monotonic()+5
                while not m.snapshot()['connected'] and time.monotonic()<deadline:
                    time.sleep(.01)
                self.assertTrue(m.snapshot()['connected'],m.snapshot()['error'])
                m.submit('mission',3,10,mission_type,3,auto_pause,pattern=pattern,points=points)
                deadline=time.monotonic()+5
                while m.snapshot()['active'] and time.monotonic()<deadline:
                    time.sleep(.01)
                self.assertFalse(m.snapshot()['active'])
                if auto_pause:
                    deadline=time.monotonic()+2
                    while m.simulator.paused is not True and time.monotonic()<deadline:
                        time.sleep(.005)
                    self.assertTrue(m.simulator.paused)
                summaries=list(Path(root).glob('*/summary.json'))
                self.assertEqual(len(summaries),1)
                result=json.loads(summaries[0].read_text())
                self.assertEqual(result['outcome'],'failed' if cancel else 'success')
                self.assertIn(('mode',9),Transport.calls)
                self.assertFalse(m.snapshot()['status']['armed'])
                elapsed=m.snapshot()['mission_elapsed_s']
                time.sleep(.015)
                self.assertEqual(elapsed,m.snapshot()['mission_elapsed_s'])
                if mission_type=='waypoints':
                    self.assertEqual([p['z'] for p in m.snapshot()['route'][1:len(points)+1]],[p[2] for p in points])
                    target_count=len(m.snapshot()['route'])-1
                    for i,point in enumerate(points,1):
                        next_phase='WAYPOINT_'+str(i+1) if i<target_count else 'LAND'
                        self.assertLess(abs(phase_positions[next_phase]['z']-point[2]),.4)
                if mission_type=='square':
                    self.assertEqual(len(m.snapshot()['route']),5)
                    self.assertLess(abs(m.snapshot()['position']['x']),.4)
                    self.assertLess(abs(m.snapshot()['position']['y']),.4)
                if cancel:
                    self.assertIn('Operator requested LAND',result['reason'])
            finally:
                m.stop()
            self.assertFalse(m.thread.is_alive())
    def test_real_worker_completes(self):
        self.execute(False)
    def test_real_worker_cancels_and_lands(self):
        self.execute(True)

    def test_square_worker_completes(self):
        self.execute(False, 'square')

    def test_auto_pause_after_confirmed_landing(self):
        import subprocess
        with patch('webapp.simulation.subprocess.run', return_value=subprocess.CompletedProcess([],0,'data: true','')):
            self.execute(False, auto_pause=True)

    def test_rectangle_completes_and_disarms(self):
        self.execute(False,'rectangle',pattern={'length':6,'width':4})

    def test_circle_completes_and_disarms(self):
        self.execute(False,'circle',pattern={'radius':3})

    def test_survey_completes_and_disarms(self):
        self.execute(False,'survey',pattern={'length':6,'width':4,'lanes':4})

    def test_altitude_steps_complete_and_disarm(self):
        self.execute(False,'altitude_steps',pattern={'levels':[2,4,3]})

    def test_variable_height_waypoints_complete_and_disarm(self):
        self.execute(False,'waypoints',points=[(2,0,2),(2,2,5),(0,2,3)])

    def test_vertical_waypoints_complete_and_disarm(self):
        self.execute(False,'waypoints',points=[(0,0,5),(0,0,2)])
