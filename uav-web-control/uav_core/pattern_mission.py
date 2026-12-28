"""Altitude ladder uses the same guarded velocity controller and LAND recovery."""
import math
from .square import SquareMission
from .patterns import validate_levels
from .policy import StableWindow, velocity_to_target


class AltitudeMission(SquareMission):
    def __init__(self, bridge, recorder, altitude, hold, levels):
        super().__init__(bridge, recorder, altitude, hold)
        self.levels = validate_levels(levels)

    def prepare(self):
        self.event('CHECK_ROUTE', 'Checking velocity connection for altitude steps')
        self.wait(self.b.velocity_ready, 30)
        self.origin = self.b.position[:2]

    def after_hold(self):
        x,y=self.origin
        for i,z in enumerate(self.levels,1):
            self.event('LEVEL_'+str(i), f'Altitude target {z} m; hold {self.hold} simulation seconds')
            stable=StableWindow(self.hold)
            last_sent=[float('-inf')]
            def reached():
                s=self.b.status
                px,py,pz=self.b.position
                if not s.armed or not s.flying or s.mode != 4:
                    raise RuntimeError('UAV left flying GUIDED state')
                if math.hypot(px-x,py-y)>3 or not -.5<=pz<=13:
                    raise RuntimeError('UAV exceeded altitude experiment bounds')
                if self.b.sim-last_sent[0]>=.1:
                    self.b.velocity(*velocity_to_target(self.b.position,(x,y,z)))
                    last_sent[0]=self.b.sim
                return stable.update(self.b.sim,math.hypot(px-x,py-y)<=.35 and abs(pz-z)<=.4)
            self.wait(reached,1200,120+self.hold)
        self.b.velocity(0,0,0)
