"""Pure mission rules, independent of ROS."""
import math


def validate(altitude, hold):
    if not math.isfinite(altitude) or not 1 <= altitude <= 10:
        raise ValueError('Altitude must be 1..10 m for this simulation demo')
    if not math.isfinite(hold) or not 1 <= hold <= 120:
        raise ValueError('Hold must be 1..120 simulation seconds')


class StableWindow:
    def __init__(self, duration):
        self.duration = duration
        self.since = None

    def update(self, sim_time, inside):
        if not inside:
            self.since = None
            return False
        if self.since is None or sim_time < self.since:
            self.since = sim_time
        return sim_time - self.since >= self.duration


def square_points(x, y, side):
    if not math.isfinite(side) or not 2 <= side <= 10:
        raise ValueError('Square side must be 2..10 m')
    return [(x+side, y), (x+side, y+side), (x, y+side), (x, y)]


def velocity_to_target(position, target, speed=0.8):
    """Bounded P controller in world ENU; x/y horizontal, z up."""
    dx, dy, dz = (b-a for a,b in zip(position, target))
    vx, vy, vz = .6*dx, .6*dy, .6*dz
    # Scale all axes together so clipping preserves the direction to the target.
    scale = max(1., math.hypot(vx, vy) / speed, abs(vz) / .5)
    return vx / scale, vy / scale, vz / scale
