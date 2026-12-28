#!/usr/bin/env python3
import argparse
import fcntl
import os
import signal
import sys
from pathlib import Path
from uav_core.policy import validate


def main():
    p = argparse.ArgumentParser(description='Gazebo/SITL takeoff-hold-land demo; not for real aircraft')
    p.add_argument('--altitude', type=float, default=3)
    p.add_argument('--hold', type=float, default=10)
    p.add_argument('--prefix', default='/ap/v1')
    p.add_argument('--output', default=str(Path(__file__).resolve().parent / 'runs'))
    p.add_argument('--execute-sim', action='store_true', help='Actually send commands to the simulation')
    a = p.parse_args()
    validate(a.altitude, a.hold)
    if not a.execute_sim:
        print(f'PLAN ONLY: {a.prefix}, takeoff {a.altitude} m, hold {a.hold} simulation s, LAND.')
        print('Add --execute-sim to run against your Gazebo/SITL session. No commands sent.')
        return 0
    # Per-user lock across copies of this program; not a lock against manual/other controllers.
    lock = open(f'/tmp/uav-mission-core-{os.getuid()}.lock', 'a')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print('Another mission-core instance is running.', file=sys.stderr)
        return 2
    import rclpy
    from rclpy.signals import SignalHandlerOptions
    from uav_core.bridge import Bridge
    from uav_core.mission import Mission
    from uav_core.recorder import Recorder
    # Retain ROS context on Ctrl+C so LAND can be attempted during cleanup.
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    signal.signal(signal.SIGINT, signal.default_int_handler)
    def terminated(*_):
        raise KeyboardInterrupt('SIGTERM')
    signal.signal(signal.SIGTERM, terminated)
    bridge = Bridge(a.prefix.rstrip('/'))
    recorder = Recorder(a.output, vars(a))
    print('Output:', recorder.directory, flush=True)
    mission = Mission(bridge, recorder, a.altitude, a.hold)
    outcome, reason, code = 'failed', '', 1
    try:
        mission.run()
        outcome, reason, code = 'success', 'Mission complete, landing confirmed', 0
    except (Exception, KeyboardInterrupt) as exc:
        reason = str(exc) or 'Interrupted by user'
        mission.event('ABORT', reason)
        recovery = mission.recover()
        mission.event('RECOVERY_RESULT', recovery)
        reason += '; ' + recovery
        print('Mission stopped:', reason, flush=True)
    finally:
        recorder.close(outcome, reason)
        bridge.destroy_node()
        rclpy.shutdown()
        lock.close()
    return code


if __name__ == '__main__':
    sys.exit(main())
