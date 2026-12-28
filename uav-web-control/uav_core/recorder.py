import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from .evaluation import evaluate


class Recorder:
    def __init__(self, root, config):
        name = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid4().hex[:6]
        self.directory = Path(root).expanduser() / name
        self.directory.mkdir(parents=True)
        self.file = (self.directory / 'telemetry.csv').open('w', newline='', encoding='utf-8')
        self.writer = csv.writer(self.file)
        self.writer.writerow(['wall_elapsed_s', 'sim_s', 'phase', 'x_m', 'y_m', 'z_m',
                              'armed', 'flying', 'mode', 'status_age_wall_s', 'pose_age_wall_s'])
        self.config = config
        self.events = []
        self.rows = 0

    def event(self, phase, text, wall, sim):
        entry = dict(phase=phase, message=text, wall_elapsed_s=wall, sim_s=sim)
        self.events.append(entry)
        with (self.directory / 'events.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps(entry, ensure_ascii=False) + '\n')
        print(f'[{phase}] {text}', flush=True)

    def row(self, row):
        self.writer.writerow(row)
        self.file.flush()
        self.rows += 1

    def close(self, outcome, reason, *, flight_duration_sim_s=None):
        self.file.close()
        (self.directory / 'summary.json').write_text(json.dumps(dict(
            outcome=outcome, reason=reason, config=self.config, rows=self.rows,
            flight_duration_sim_s=flight_duration_sim_s,
            evaluation=evaluate(self.directory / "telemetry.csv", self.config),
            note='Simulation demo; service acceptance is not completion. Telemetry logged at wall-time sampling intervals.'
        ), indent=2, ensure_ascii=False), encoding='utf-8')
