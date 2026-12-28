import math
import time
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from ardupilot_msgs.msg import Status
from ardupilot_msgs.srv import ArmMotors, ModeSwitch, Takeoff
from geometry_msgs.msg import PoseStamped
from rosgraph_msgs.msg import Clock
from std_srvs.srv import Trigger


class Bridge(Node):
    def __init__(self, prefix):
        super().__init__('uav_mission_core')
        self.status = self.position = self.sim = None
        self.status_wall = self.pose_wall = self.clock_wall = 0.0
        self.clock_reset = False
        self.samples = 0
        self.create_subscription(Status, prefix + '/status', self.on_status, qos_profile_sensor_data)
        self.create_subscription(PoseStamped, prefix + '/pose/filtered', self.on_pose, qos_profile_sensor_data)
        self.create_subscription(Clock, '/clock', self.on_clock, qos_profile_sensor_data)
        self.service_clients = {
            'mode': self.create_client(ModeSwitch, prefix + '/mode_switch'),
            'arm': self.create_client(ArmMotors, prefix + '/arm_motors'),
            'takeoff': self.create_client(Takeoff, prefix + '/experimental/takeoff'),
            'prearm': self.create_client(Trigger, prefix + '/prearm_check'),
        }

    def on_status(self, msg):
        self.status = msg
        self.status_wall = time.monotonic()

    def on_pose(self, msg):
        p = msg.pose.position
        if all(math.isfinite(v) for v in (p.x, p.y, p.z)):
            self.position = (p.x, p.y, p.z)
            self.pose_wall = time.monotonic()
            self.samples += 1

    def on_clock(self, msg):
        value = msg.clock.sec + msg.clock.nanosec * 1e-9
        if self.sim is not None and value < self.sim - 0.001:
            self.clock_reset = True
        if self.sim is None or value != self.sim:
            self.clock_wall = time.monotonic()
        self.sim = value

    def spin(self):
        rclpy.spin_once(self, timeout_sec=0.1)

    def fresh(self, limit=15):
        now = time.monotonic()
        return (self.status is not None and self.position is not None and self.sim is not None
                and all(now - t < limit for t in (self.status_wall, self.pose_wall, self.clock_wall)))

    def request(self, key, request, timeout=30):
        client = self.service_clients[key]
        deadline = time.monotonic() + timeout
        while not client.service_is_ready():
            if time.monotonic() > deadline:
                raise RuntimeError(f'Service unavailable: {client.srv_name}')
            self.spin()
        future = client.call_async(request)
        while not future.done():
            if time.monotonic() > deadline:
                future.cancel()
                raise RuntimeError(f'Service timeout (outcome unknown): {client.srv_name}')
            self.spin()
        result = future.result()
        if result is None:
            raise RuntimeError(f'No service response: {client.srv_name}')
        return result

    def mode(self, value):
        reply = self.request('mode', ModeSwitch.Request(mode=value))
        if not reply.status or reply.curr_mode != value:
            raise RuntimeError(f'Mode {value} rejected: {reply}')
