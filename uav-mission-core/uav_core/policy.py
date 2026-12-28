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
