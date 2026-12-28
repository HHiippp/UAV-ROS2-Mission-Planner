"""Single-owner ROS thread. HTTP handlers never spin ROS or command UAV directly."""
import copy
import fcntl
import os
import queue
import threading
import time
from collections import deque
from pathlib import Path
from .simulation import Simulator
from .camera import Camera
from .performance import Performance


class Manager:
    def __init__(self, output):
        self.output = Path(output).expanduser()
        self.output.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.jobs = queue.Queue()
        self.abort = threading.Event()
        self.stopping = threading.Event()
        self.thread = None
        self.active = False
        self.worker_ready = False
        self.phase = 'IDLE'
        self.run_id = None
        self.error = None
        self.events = deque(maxlen=200)
        self.data = {}
        self.path = deque(maxlen=500)
        self.last_path = 0
        self.simulator = Simulator()
        self.graph = dict(nodes=[], topics=[], total_topics=0, updated_wall=None, error=None)
        self.graph_checked = 0
        self.route = []
        self.mission_start_sim = None
        self.mission_end_sim = None
        self.flight_started_sim = None
        self.flight_elapsed_sim = 0.0
        self.last_flight_duration_sim = None
        self.flight_count = 0
        self.last_observed_sim = None
        self.camera = Camera()
        self.performance = Performance(self.snapshot, self.camera)
        self.camera.note = self.performance.rates.note

    def track_flight(self, sim, status):
        """Update under the manager lock using ArduPilot's flying flag."""
        if sim is None:
            return
        if self.last_observed_sim is not None and sim < self.last_observed_sim:
            self.flight_started_sim = None
            self.flight_elapsed_sim = 0.0
            self.last_flight_duration_sim = None
        self.last_observed_sim = sim
        if status is None:
            return
        if status.flying:
            if self.flight_started_sim is None:
                self.flight_started_sim = sim
            self.flight_elapsed_sim = sim - self.flight_started_sim
        elif self.flight_started_sim is not None:
            self.last_flight_duration_sim = sim - self.flight_started_sim
            self.flight_count += 1
            self.flight_started_sim = None

    def snapshot(self):
        with self.lock:
            result = copy.deepcopy(self.data)
            now = time.monotonic()
            ages = [now - result.get(k, 0) for k in ('status_received', 'pose_received', 'clock_changed')]
            timing_active = self.flight_started_sim is not None
            result.update(
                          flight_timing_active=timing_active,
                          flight_duration_s=self.flight_elapsed_sim if timing_active else self.last_flight_duration_sim,
                          server_wall_s=now, connected=self.worker_ready and bool(result.get('status')) and max(ages) < 15,
                          age_s=max(ages) if all(result.get(k) for k in ('status_received','pose_received','clock_changed')) else None, active=self.active,
                          phase=self.phase, run_id=self.run_id, error=self.error,
                          events=list(self.events), path=list(self.path), route=list(self.route),
                          simulation_paused=self.simulator.paused,
                          clock_stalled=(now-result.get('clock_changed',0)>3),
                          mission_elapsed_s=(max(0, (self.mission_end_sim if self.mission_end_sim is not None else result.get('sim_s',0))-self.mission_start_sim) if self.mission_start_sim is not None and result.get('sim_s') is not None else None))
            return result

    def connections(self):
        with self.lock:
            result = copy.deepcopy(self.graph)
            stamp = result.pop('updated_wall')
            result['age_s'] = None if stamp is None else max(0,time.monotonic()-stamp)
            result['worker_ready'] = self.worker_ready
            result['refresh_deferred'] = self.active
            return result

    def event(self, phase, message):
        with self.lock:
            self.phase = phase
            self.events.append(dict(phase=phase, message=message, time=time.strftime('%H:%M:%S')))

    def start(self):
        self.camera.start()
        self.performance.start()
        self.thread = threading.Thread(target=self.worker, name='ros-owner', daemon=False)
        self.thread.start()

    def stop(self):
        self.stopping.set()
        self.abort.set()
        # Worker may spend up to 600s confirming a recovery landing. Keep ROS alive.
        if self.thread:
            self.thread.join(timeout=650)
        self.performance.stop()
        self.camera.stop()

    def submit(self, kind, altitude=3.0, hold=10.0, mission_type="hover", side=3.0, auto_pause=False, points=None, pattern=None):
        if kind == 'mission' and mission_type in ('rectangle','circle','survey','altitude_steps'):
            from uav_core.patterns import pattern_points, validate_levels
            pattern = pattern or {}
            if mission_type == 'altitude_steps':
                validate_levels(pattern.get('levels', [2,4,3]))
            else:
                points = pattern_points(mission_type, pattern)
        if kind == 'mission' and mission_type == 'waypoints':
            from uav_core.routes import validate_points
            points = validate_points(points)
        with self.lock:
            s = self.snapshot()
            if kind == 'land' and self.active:
                self.abort.set()
                self.events.append(dict(phase='REQUEST', message='Đã yêu cầu dừng nhiệm vụ và LAND', time=time.strftime('%H:%M:%S')))
                return
            if self.simulator.paused is True:
                raise ValueError('Mô phỏng đang tạm dừng. Bấm Tiếp tục trước khi điều khiển.')
            if self.active:
                raise ValueError('Đang có một nhiệm vụ. Hãy chờ hoặc yêu cầu hạ cánh.')
            if self.stopping.is_set() or not s['connected']:
                raise ValueError('Chưa có dữ liệu mới từ UAV và /clock. Kiểm tra Gazebo đang Play.')
            if kind == 'mission':
                status = s['status']
                if status['armed'] or status['flying'] or status['failsafe'] or abs(s['position']['z']) > .5:
                    raise ValueError('Cần UAV ở mặt đất gần home, disarm và không failsafe.')
            self.active = True
            self.phase = 'QUEUED'
            self.run_id = None
            self.error = None
            self.abort.clear()
            self.jobs.put((kind, altitude, hold, mission_type, side, auto_pause, points, pattern))

    def simulation_control(self, paused):
        with self.lock:
            s = self.snapshot()
            if paused:
                if self.active:
                    raise ValueError('Hãy yêu cầu hạ cánh và đợi nhiệm vụ kết thúc trước khi tạm dừng.')
                if not s['connected'] or s['status']['armed'] or s['status']['flying']:
                    raise ValueError('Chỉ tạm dừng khi UAV đã ở mặt đất, disarm và có dữ liệu mới.')
            result = self.simulator.control(paused)
            self.events.append(dict(phase='SIM_PAUSE' if paused else 'SIM_RESUME',
                message='Gazebo đã nhận lệnh tạm dừng' if paused else 'Gazebo đã nhận lệnh tiếp tục', time=time.strftime('%H:%M:%S')))
            return result

    def worker(self):
        bridge = None
        ros = None
        try:
            import rclpy as ros
            from rclpy.signals import SignalHandlerOptions
            from rclpy.qos import qos_profile_sensor_data
            from sensor_msgs.msg import Image
            from uav_core.bridge import Bridge
            from uav_core.mission import Mission
            from uav_core.recorder import Recorder
            from uav_core.square import SquareMission
            from uav_core.waypoints import WaypointMission
            from uav_core.policy import square_points
            owner = self

            class LiveBridge(Bridge):
                def on_pose(self, msg):
                    super().on_pose(msg)
                    owner.performance.rates.note('pose')

                def on_status(self, msg):
                    super().on_status(msg)
                    owner.performance.rates.note('status')

                def sync_camera(self):
                    subscription = getattr(self, '_web_camera_subscription', None)
                    if owner.camera.enabled and subscription is None:
                        self._web_camera_subscription = self.create_subscription(Image,
                            os.environ.get('UAV_CAMERA_TOPIC', '/camera/image'), owner.camera.receive, qos_profile_sensor_data)
                    elif not owner.camera.enabled and subscription is not None:
                        self.destroy_subscription(subscription)
                        self._web_camera_subscription = None

                def spin(self):
                    self.sync_camera()
                    super().spin()
                    now_graph = time.monotonic()
                    if not owner.active and now_graph-owner.graph_checked >= 8:
                        owner.graph_checked = now_graph
                        try:
                            from .connections import discover
                            graph = discover(self)
                            with owner.lock:
                                owner.graph = graph
                        except Exception as exc:
                            with owner.lock:
                                owner.graph['error'] = 'Chưa đọc được danh sách kết nối.'
                    with owner.lock:
                        status = self.status
                        sample_age = time.monotonic() - self.status_wall
                        owner.track_flight(self.sim, status if sample_age < 3 else None)
                        owner.data = dict(
                            status=None if status is None else dict(armed=bool(status.armed), flying=bool(status.flying), mode=int(status.mode), failsafe=list(status.failsafe)),
                            position=None if self.position is None else dict(zip(('x','y','z'), self.position)),
                            orientation=getattr(self,'orientation',None),
                            sim_s=self.sim, status_received=self.status_wall,
                            pose_received=self.pose_wall, clock_changed=self.clock_wall)
                        now = time.monotonic()
                        if self.position and now-owner.last_path >= .5:
                            owner.path.append(dict(zip(('x','y','z'), self.position)))
                            owner.last_path = now

            class LiveRecorder(Recorder):
                def event(self, phase, text, wall, sim):
                    super().event(phase, text, wall, sim)
                    owner.event(phase, text)

            class CancelMixin:
                def tick(self, guarded=True):
                    super().tick(guarded)
                    if owner.abort.is_set() and self.phase not in ('LAND', 'RECOVERY_LAND'):
                        raise RuntimeError('Operator requested LAND / server shutting down')

            class LiveMission(CancelMixin, Mission):
                pass

            class LiveSquare(CancelMixin, SquareMission):
                pass

            from uav_core.pattern_mission import AltitudeMission

            class LiveAltitude(CancelMixin, AltitudeMission):
                pass

            class LiveWaypoints(CancelMixin, WaypointMission):
                pass

            ros.init(signal_handler_options=SignalHandlerOptions.NO)
            bridge = LiveBridge('/ap/v1')
            with self.lock:
                self.worker_ready = True
            self.event('IDLE', 'ROS thread ready; waiting for simulated UAV')
            while not self.stopping.is_set():
                bridge.spin()
                try:
                    kind, altitude, hold, mission_type, side, auto_pause, points, pattern = self.jobs.get_nowait()
                except queue.Empty:
                    continue
                recorder = mission = None
                outcome, reason = 'failed', ''
                try:
                    # Same lock as the CLI core, shared across copies.
                    with open(f'/tmp/uav-mission-core-{os.getuid()}.lock', 'a') as flight_lock:
                        try:
                            fcntl.flock(flight_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        except BlockingIOError:
                            raise RuntimeError('CLI mission đang chạy. Không chạy web và CLI điều khiển đồng thời.')
                        bridge.clock_reset = False
                        flight_count_at_start = self.flight_count
                        recorder = LiveRecorder(self.output, dict(altitude=altitude, hold=hold, source='web', kind=kind, mission_type=mission_type, side=side, auto_pause=auto_pause, points=points, pattern=pattern))
                        self.performance.begin(recorder.directory)
                        with self.lock:
                            self.run_id = recorder.directory.name
                            self.path.clear()
                            self.mission_start_sim = bridge.sim
                            self.mission_end_sim = None
                            self.route = []
                            if mission_type == 'square' and bridge.position:
                                x,y,_ = bridge.position
                                self.route = [dict(x=px,y=py,z=altitude) for px,py in [(x,y), *square_points(x,y,side)]]
                        mission = LiveSquare(bridge, recorder, altitude, hold, side) if mission_type == 'square' and kind == 'mission' else LiveMission(bridge, recorder, altitude, hold)
                        if mission_type == 'altitude_steps' and kind == 'mission':
                            mission = LiveAltitude(bridge, recorder, altitude, hold, pattern['levels'])
                        if mission_type in ('waypoints','rectangle','circle','survey') and kind == 'mission':
                            mission = LiveWaypoints(bridge, recorder, altitude, hold, points, generated=mission_type != 'waypoints')
                            x,y,_ = bridge.position
                            with self.lock:
                                from uav_core.routes import world_route
                                self.route = [dict(x=x,y=y,z=altitude), *[dict(zip(('x','y','z'),p)) for p in world_route(points,x,y,altitude)]]
                        try:
                            if kind == 'land':
                                mission.land(recovery=True)
                                mission.event('DONE', 'Landing confirmed on ground and disarmed')
                            else:
                                mission.run()
                            outcome, reason = 'success', 'Mission/landing completed and disarmed'
                        except Exception as exc:
                            reason = str(exc)
                            mission.event('ABORT', reason)
                            # A landing-only job already attempted LAND; do not retry endlessly.
                            if kind != 'land':
                                recovery = mission.recover()
                                mission.event('RECOVERY_RESULT', recovery)
                                reason += '; ' + recovery
                            with self.lock:
                                self.error = reason
                except Exception as exc:
                    reason = str(exc)
                    self.event('ERROR', reason)
                    with self.lock:
                        self.error = reason
                finally:
                    if recorder:
                        self.performance.end()
                        with self.lock:
                            duration = (self.last_flight_duration_sim
                                        if self.flight_count > flight_count_at_start else None)
                        recorder.close(outcome, reason, flight_duration_sim_s=duration)
                    with self.lock:
                        self.active = False
                        self.phase = 'DONE' if outcome == 'success' else 'FAILED'
                        self.mission_end_sim = bridge.sim
                    self.abort.clear()
                    if outcome == 'success' and auto_pause:
                        try:
                            self.simulation_control(True)
                        except ValueError as exc:
                            with self.lock:
                                self.events.append(dict(phase='SIM_PAUSE_ERROR', message=str(exc), time=time.strftime('%H:%M:%S')))
        except Exception as exc:
            with self.lock:
                self.error = f'ROS worker failed: {exc}'
                self.active = False
            self.event('ERROR', self.error)
        finally:
            with self.lock:
                self.worker_ready = False
            if bridge:
                bridge.destroy_node()
            if ros and ros.ok():
                ros.shutdown()
