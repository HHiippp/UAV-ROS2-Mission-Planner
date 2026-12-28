import math
import time
from .mission import Mission
from .policy import square_points, velocity_to_target, StableWindow


class SquareMission(Mission):
    def __init__(self, bridge, recorder, altitude, hold, side=3):
        super().__init__(bridge, recorder, altitude, hold)
        self.side = side
        self.points = []

    def prepare(self):
        self.event('CHECK_ROUTE', 'Checking cmd_vel subscriber and preparing square in ENU')
        self.wait(self.b.velocity_ready, 30)
        x,y,_ = self.b.position
        self.points = square_points(x,y,self.side)
        self.r.event('PLAN', str(self.points), time.monotonic()-self.started, self.b.sim)

    def after_hold(self):
        for index, point in enumerate(self.points, 1):
            x,y=point[:2]
            z=point[2] if len(point)==3 else self.altitude
            target = (x,y,z)
            self.event('WAYPOINT_'+str(index), f'Flying to ENU x={x:.2f}, y={y:.2f}, z={z:.2f} m')
            stable = StableWindow(2)
            last_sent = [float('-inf')]
            def reached():
                s=self.b.status
                if not s.armed or not s.flying or s.mode != 4:
                    raise RuntimeError('UAV left flying GUIDED state on planned route')
                # Bounds relative to route rectangle, allowing a 3 m margin.
                xs=[p[0] for p in self.points];ys=[p[1] for p in self.points]
                px,py,pz=self.b.position
                if not (min(xs)-3 <= px <= max(xs)+3 and min(ys)-3 <= py <= max(ys)+3 and -.5 <= pz <= max([self.altitude]+[p[2] for p in self.points if len(p)==3])+3):
                    raise RuntimeError('UAV exceeded route bounds')
                if self.b.sim-last_sent[0] >= .1:
                    self.b.velocity(*velocity_to_target(self.b.position,target))
                    last_sent[0]=self.b.sim
                inside=math.hypot(px-x,py-y)<=.35 and abs(pz-z)<=.4
                return stable.update(self.b.sim,inside)
            self.wait(reached, 900, 120)
        self.b.velocity(0,0,0)

    def land(self, recovery=False):
        # Stop our velocity stream before requesting LAND, never publish it in LAND.
        self.b.velocity(0,0,0)
        super().land(recovery)
