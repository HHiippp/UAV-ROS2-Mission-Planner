"""Regression: ROS Node.clients is a read-only property."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

class TestBridgeInit(unittest.TestCase):
    def test_readonly_node_clients(self):
        class Node:
            def __init__(self, name):
                pass
            @property
            def clients(self):
                return iter(())
            def create_subscription(self, *args):
                return object()
            def create_publisher(self, *args):
                return object()
            def create_client(self, *args):
                return object()
        def module(name, **values):
            m = types.ModuleType(name)
            m.__dict__.update(values)
            return m
        mods = {
            'rclpy': module('rclpy'),
            'rclpy.node': module('rclpy.node', Node=Node),
            'rclpy.qos': module('rclpy.qos', qos_profile_sensor_data=object()),
            'ardupilot_msgs': module('ardupilot_msgs'),
            'ardupilot_msgs.msg': module('ardupilot_msgs.msg', Status=object),
            'ardupilot_msgs.srv': module('ardupilot_msgs.srv', ArmMotors=object, ModeSwitch=object, Takeoff=object),
            'geometry_msgs': module('geometry_msgs'),
            'geometry_msgs.msg': module('geometry_msgs.msg', PoseStamped=object, TwistStamped=object),
            'rosgraph_msgs': module('rosgraph_msgs'),
            'rosgraph_msgs.msg': module('rosgraph_msgs.msg', Clock=object),
            'std_srvs': module('std_srvs'),
            'std_srvs.srv': module('std_srvs.srv', Trigger=object),
        }
        path = Path(__file__).resolve().parents[1] / 'uav_core/bridge.py'
        with patch.dict(sys.modules, mods):
            spec = importlib.util.spec_from_file_location('bridge_regression', path)
            bridge = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(bridge)
            node = bridge.Bridge('/ap/v1')
            self.assertEqual(set(node.service_clients), {'mode','arm','takeoff','prearm'})
