import time
from .square import SquareMission


from .routes import validate_points, world_route


class WaypointMission(SquareMission):
    def __init__(self, bridge, recorder, altitude, hold, points, generated=False):
        super().__init__(bridge, recorder, altitude, hold)
        self.offsets = validate_points(points, 40 if generated else 8)

    def prepare(self):
        self.event('CHECK_ROUTE', 'Checking velocity subscriber for custom ENU route')
        self.wait(self.b.velocity_ready, 30)
        x, y, _ = self.b.position
        self.points = world_route(self.offsets,x,y,self.altitude)
        self.r.event('PLAN', str(self.points), time.monotonic()-self.started, self.b.sim)
