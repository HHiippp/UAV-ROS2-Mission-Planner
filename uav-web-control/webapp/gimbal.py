"""Manual pitch commands for the locally configured Gazebo gimbal."""
import math
import subprocess
import threading
import re
import time
from .simulation import Simulator


class Gimbal:
    def __init__(self):
        self.lock = threading.Lock()

    def feedback(self):
        topic = f'/world/{Simulator().world}/model/iris/joint_state'
        try:
            result = subprocess.run(['gz','topic','-e','-t',topic],
                capture_output=True, text=True, timeout=1, check=False)
            data = result.stdout
        except subprocess.TimeoutExpired as exc:
            data = exc.stdout or ''
            if isinstance(data, bytes):
                data = data.decode('utf-8', errors='replace')
        except OSError as exc:
            raise ValueError('Không đọc được trạng thái gimbal.') from exc
        match = re.search(r'name:\s*"pitch_joint".*?axis1\s*\{.*?position:\s*([-+0-9.eE]+)', data, re.S)
        if not match or not math.isfinite(float(match[1])):
            raise ValueError('Chưa có góc pitch thực tế. Kiểm tra Gazebo Play và model iris.')
        return {'measured_pitch_deg': math.degrees(float(match[1])), 'source': topic}

    def command(self, degrees, smooth=False):
        if not math.isfinite(degrees) or not -30 <= degrees <= 80:
            raise ValueError('Góc phải nằm trong khoảng -30 đến 80 độ.')
        if not self.lock.acquire(blocking=False):
            raise ValueError('Đang gửi góc camera. Vui lòng chờ.')
        try:
            info = subprocess.run(
                ['gz', 'topic', '-i', '-t', '/gimbal/cmd_pitch'],
                capture_output=True, text=True, timeout=4, check=False)
            if info.returncode or 'gz.msgs.Double' not in info.stdout.split('Subscribers', 1)[-1] or 'Subscribers' not in info.stdout:
                raise ValueError('Chưa tìm thấy bộ nhận lệnh gimbal. Kiểm tra mô phỏng đang mở.')
            radians = math.radians(degrees)
            start_degrees = self.feedback()['measured_pitch_deg'] if smooth else degrees
            steps = max(1, min(8, math.ceil(abs(degrees-start_degrees)/10))) if smooth else 1
            for i in range(1, steps+1):
                angle = math.radians(start_degrees + (degrees-start_degrees)*i/steps)
                result = subprocess.run(
                    ['gz','topic','-t','/gimbal/cmd_pitch','-m','gz.msgs.Double',
                     '-p',f'data: {angle:.12f}'],
                    capture_output=True, text=True, timeout=3, check=False)
                if result.returncode:
                    raise ValueError('Không gửi được góc camera; có thể đã dừng ở góc trung gian.')
                if i < steps:
                    time.sleep(.12)
            return {'sent': True, 'pitch_deg': degrees, 'pitch_rad': radians,
                    'message': 'Đã gửi góc camera; quan sát ảnh để xác nhận chuyển động.'}
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError('Không gọi được gz để chỉnh camera. Kiểm tra môi trường Ubuntu/Gazebo.') from exc
        finally:
            self.lock.release()
