from .profile_data import process_samples
import csv
import json
import re
from pathlib import Path


class History:
    def __init__(self, root):
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.removed = self.root / '.removed-runs'

    def removed_ids(self):
        if not self.removed.is_dir():
            return []
        return [path.name for path in self.removed.iterdir() if path.is_file()]

    def check_visible(self, name):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', name):
            raise ValueError('Invalid run ID')
        if (self.removed / name).is_file():
            raise ValueError('Phiên đã được xóa khỏi lịch sử.')

    def remove(self, name):
        self.folder(name)
        self.mark_removed(name)

    def mark_removed(self, name):
        self.check_visible(name)
        self.removed.mkdir(exist_ok=True)
        (self.removed / name).touch(exist_ok=True)

    def folder(self, name):
        self.check_visible(name)
        path = (self.root / name).resolve()
        if path.parent != self.root or not path.is_dir():
            raise ValueError('Run not found')
        return path

    def list(self):
        items = []
        removed = set(self.removed_ids())
        for path in sorted(self.root.iterdir(), reverse=True):
            if path == self.removed or path.name in removed or not path.is_dir() or path.is_symlink():
                continue
            try:
                info = json.loads((path / 'summary.json').read_text())
            except (OSError, ValueError):
                info = dict(outcome='unfinished', reason='Chưa có tổng kết; phiên có thể đang chạy hoặc bị ngắt')
            try:
                perf = json.loads((path/'performance_summary.json').read_text())
            except (OSError, ValueError):
                perf = None
            items.append(dict(id=path.name, summary=info, performance=perf))
            if len(items) >= 100:
                break
        return items

    def detail(self, name):
        folder = self.folder(name)
        try:
            info = json.loads((folder / 'summary.json').read_text())
        except (OSError, ValueError):
            info = dict(outcome='unfinished')
        rows = []
        csv_path = folder / 'telemetry.csv'
        if csv_path.exists():
            # Bound memory and plot size, while CSV download retains full data.
            with csv_path.open() as f:
                count = sum(1 for _ in f)
            stride = max(1, (count + 599) // 600)
            with csv_path.open() as f:
                for index, row in enumerate(csv.DictReader(f)):
                    if index % stride == 0:
                        try:
                            rows.append(dict(t=float(row['sim_s']), z=float(row['z_m']), x=float(row.get('x_m',0)), y=float(row.get('y_m',0)), phase=row['phase']))
                        except (KeyError, ValueError):
                            pass
        performance = None
        try:
            performance = json.loads((folder/'performance_summary.json').read_text())
        except (OSError, ValueError):
            pass
        resources=[]
        perf_path=folder/'performance.csv'
        if perf_path.is_file() and not perf_path.is_symlink():
            with perf_path.open() as stream:
                count=sum(1 for _ in stream)
            stride=max(1,(count+599)//600)
            with perf_path.open() as stream:
                for i,row in enumerate(csv.DictReader(stream)):
                    if i%stride: continue
                    def value(key):
                        import math
                        try:
                            v=float(row[key])
                            return v if math.isfinite(v) else None
                        except (KeyError,ValueError): return None
                    resources.append(dict(t=value('wall_elapsed_s'),cpu=value('wsl_cpu_percent'),ram=value('wsl_ram_used_mb'),rtf=value('rtf'),groups=process_samples(row)))
        return dict(id=name, summary=info, points=rows, performance=performance,resources=resources)
