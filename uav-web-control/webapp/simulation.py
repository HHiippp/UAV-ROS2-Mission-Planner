"""Control the Gazebo world, not merely the browser clock."""
import os
import re
import subprocess


class Simulator:
    def __init__(self):
        self.world = os.environ.get('UAV_GZ_WORLD', 'runway')
        if not re.fullmatch(r'[A-Za-z0-9_-]+', self.world):
            raise ValueError('Invalid Gazebo world name')
        self.paused = None  # unknown until a command is acknowledged

    def control(self, paused):
        args = ['gz', 'service', '-s', f'/world/{self.world}/control',
                '--reqtype', 'gz.msgs.WorldControl', '--reptype', 'gz.msgs.Boolean',
                '--timeout', '4000', '--req', 'pause: ' + ('true' if paused else 'false')]
        try:
            result = subprocess.run(args, capture_output=True, text=True, timeout=7, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError(f'Không gọi được Gazebo control: {exc}') from exc
        if result.returncode or not re.search(r'\bdata\s*:\s*true\b', result.stdout):
            raise ValueError('Gazebo chưa xác nhận yêu cầu. Kiểm tra Gazebo đang mở, world runway và lệnh gz trong Ubuntu. ' + (result.stderr or result.stdout)[-300:])
        self.paused = paused
        return {'paused': paused, 'world': self.world}
