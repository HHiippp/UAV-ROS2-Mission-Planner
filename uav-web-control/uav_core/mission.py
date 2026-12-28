import time
from ardupilot_msgs.srv import ArmMotors, Takeoff
from std_srvs.srv import Trigger
from .policy import StableWindow


class Mission:
    def __init__(self, bridge, recorder, altitude, hold):
        self.b, self.r = bridge, recorder
        self.altitude, self.hold = altitude, hold
        self.phase = 'CONNECT'
        self.started = time.monotonic()
        self.last_row = 0
        self.arm_attempted = False

    def event(self, phase, text):
        self.phase = phase
        self.r.event(phase, text, time.monotonic() - self.started, self.b.sim)

    def tick(self, guarded=True):
        self.b.spin()
        now = time.monotonic()
        if self.b.position is not None and self.b.status is not None and now - self.last_row >= 0.5:
            s = self.b.status
            self.r.row([now - self.started, self.b.sim, self.phase, *self.b.position,
                        s.armed, s.flying, s.mode, now-self.b.status_wall, now-self.b.pose_wall])
            self.last_row = now
        if guarded:
            if self.b.clock_reset:
                raise RuntimeError('Simulation clock reset during mission')
            if not self.b.fresh():
                raise RuntimeError('Telemetry stale or simulation clock stopped for 15 wall seconds')
            if self.b.status.failsafe:
                raise RuntimeError(f'Failsafe: {self.b.status.failsafe}')

    def wait(self, condition, wall_timeout, sim_timeout=None, guarded=True):
        deadline = time.monotonic() + wall_timeout
        start_sim = self.b.sim
        while True:
            self.tick(guarded)
            if condition():
                return
            if time.monotonic() > deadline:
                raise RuntimeError(f'{self.phase}: wall-time timeout')
            if sim_timeout is not None and self.b.sim - start_sim > sim_timeout:
                raise RuntimeError(f'{self.phase}: simulation-time timeout')

    def prepare(self):
        pass

    def after_hold(self):
        pass

    def run(self):
        self.event('CONNECT', 'Waiting for fresh status, pose and advancing /clock')
        self.wait(lambda: self.b.fresh() and self.b.samples >= 3, 60, guarded=False)
        s = self.b.status
        if s.armed or s.flying or abs(self.b.position[2]) > 0.5:
            raise RuntimeError('Start only with a disarmed UAV on the ground near home z=0')
        if s.failsafe:
            raise RuntimeError(f'Failsafe before start: {s.failsafe}')
        self.prepare()
        self.event('GUIDED', 'Switching to GUIDED')
        self.b.mode(4)
        self.wait(lambda: self.b.status.mode == 4, 30)
        self.event('PREARM', 'Checking arming conditions')
        reply = self.b.request('prearm', Trigger.Request())
        if not reply.success:
            raise RuntimeError('Prearm rejected: ' + reply.message)
        self.event('ARM', 'Arming simulated UAV')
        self.arm_attempted = True
        reply = self.b.request('arm', ArmMotors.Request(arm=True))
        if not reply.result:
            raise RuntimeError('Arming rejected')
        self.wait(lambda: self.b.status.armed, 30)
        self.event('TAKEOFF', f'Commanding {self.altitude} m above home')
        reply = self.b.request('takeoff', Takeoff.Request(alt=float(self.altitude)))
        if not reply.status:
            raise RuntimeError('Takeoff rejected')
        stable = StableWindow(2)
        def reached():
            if self.b.status.mode != 4 or not self.b.status.armed:
                raise RuntimeError('UAV left armed GUIDED state during takeoff')
            return stable.update(self.b.sim, self.b.status.flying and abs(self.b.position[2]-self.altitude) <= 0.4)
        self.wait(reached, 600, 90)
        self.event('HOLD', f'Holding altitude for {self.hold} consecutive simulation seconds')
        hold = StableWindow(self.hold)
        def held():
            if self.b.status.mode != 4 or not self.b.status.armed or not self.b.status.flying:
                raise RuntimeError('UAV left flying GUIDED state during hold')
            return hold.update(self.b.sim, abs(self.b.position[2]-self.altitude) <= 0.5)
        self.wait(held, 1200, self.hold + 60)
        self.after_hold()
        self.land()
        self.event('DONE', 'Landed and automatically disarmed; mission complete')

    def land(self, recovery=False):
        self.event('RECOVERY_LAND' if recovery else 'LAND', 'Requesting LAND; no forced disarm')
        self.b.mode(9)
        def landed():
            return (self.b.fresh() and not self.b.status.flying and not self.b.status.armed
                    and abs(self.b.position[2]) <= 0.5)
        self.wait(landed, 600, None if recovery else 120, guarded=not recovery)

    def recover(self):
        if not self.arm_attempted:
            return 'No arming request was issued; no recovery command sent.'
        try:
            self.land(recovery=True)
            return 'Recovery LAND confirmed on ground and disarmed.'
        except (Exception, KeyboardInterrupt) as exc:
            return ('Recovery LAND unconfirmed: ' + str(exc) +
                    '. Keep Gazebo running; inspect status and issue LAND manually if connected.')
