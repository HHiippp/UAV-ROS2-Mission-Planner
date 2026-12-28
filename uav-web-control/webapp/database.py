"""PostgreSQL archive of completed runs and independent editable route templates."""
from .profile_data import process_samples
import csv
import json
import logging
import math
import os
import re
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb
from fastapi import HTTPException

log = logging.getLogger(__name__)
files = ('summary.json', 'performance_summary.json', 'telemetry.csv', 'events.jsonl', 'performance.csv')


def connect():
    return psycopg.connect(os.environ.get('FLIGHTDECK_DSN', 'dbname=flightdeck'), connect_timeout=3)


def fingerprint(folder):
    return repr([(p.name, p.stat().st_size, p.stat().st_mtime_ns)
                 for p in (folder / name for name in files) if p.is_file()])


def import_run(db, folder):
    key = folder.name
    with db.transaction():
        db.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', (key,))
        stamp = fingerprint(folder)
        if db.execute('SELECT fingerprint FROM flight_sessions WHERE id=%s', (key,)).fetchone() == (stamp,):
            return
        summary = json.loads((folder / 'summary.json').read_text())
        perf = folder / 'performance_summary.json'
        metrics = json.loads(perf.read_text()) if perf.exists() else None
        for table in ('flight_results','telemetry','flight_events','performance_metrics'):
            db.execute(f'DELETE FROM {table} WHERE session_id=%s', (key,))
        db.execute('INSERT INTO flight_sessions(id,config,fingerprint) VALUES (%s,%s,%s) '
                   'ON CONFLICT(id) DO UPDATE SET config=excluded.config,fingerprint=excluded.fingerprint,imported_at=now()',
                   (key, Jsonb(summary.get('config', {})), stamp))
        db.execute('INSERT INTO flight_results(session_id,summary,performance) VALUES (%s,%s,%s)',
                   (key, Jsonb(summary), Jsonb(metrics)))
        for filename, table in [('telemetry.csv','telemetry'), ('events.jsonl','flight_events'),
                                ('performance.csv','performance_metrics')]:
            path = folder / filename
            if not path.exists():
                continue
            with path.open(encoding='utf-8-sig', newline='') as stream:
                rows = (json.loads(line) for line in stream if line.strip()) if filename.endswith('jsonl') else csv.DictReader(stream)
                with db.cursor().copy(f'COPY {table} FROM STDIN') as copy:
                    for index, row in enumerate(rows):
                        copy.write_row((key, index, Jsonb(row)))
        if stamp != fingerprint(folder):
            raise ValueError('Phiên đang cập nhật')


def sync(root):
    errors = 0
    with connect() as db:
        db.autocommit = True
        for folder in root.iterdir():
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', folder.name):
                continue
            if folder.is_symlink() or not (folder / 'summary.json').is_file():
                continue
            if any((folder / name).is_symlink() for name in files):
                continue
            try:
                import_run(db, folder)
            except (OSError, ValueError, AttributeError, psycopg.Error):
                errors += 1
                log.exception('Lỗi nhập phiên %s', folder.name)
    return errors


def number(row, key, default=None):
    try:
        value = float(row.get(key, default))
        return value if math.isfinite(value) else None
    except (ValueError, TypeError):
        return None


class Archive:
    def __init__(self, local):
        self.local = local
        self.folder = local.folder

    def list(self):
        recent = {r['id']: r for r in self.local.list()}
        with connect() as db:
            for key, summary,title,note,perf in db.execute(
                'SELECT session_id,summary,title,note,performance FROM flight_results '
                'JOIN flight_sessions ON id=session_id WHERE session_id <> ALL(%s::text[]) '
                'ORDER BY session_id DESC LIMIT 100', (self.local.removed_ids(),)):
                recent[key] = dict(id=key, summary=summary,title=title,note=note,performance=perf)
        return [recent[k] for k in sorted(recent, reverse=True)[:100]]

    def remove(self, name):
        self.local.check_visible(name)
        with connect() as db:
            exists = db.execute('SELECT 1 FROM flight_results WHERE session_id=%s', (name,)).fetchone()
        if not exists:
            self.local.folder(name)
        self.local.mark_removed(name)

    def detail(self, name):
        self.local.check_visible(name)
        with connect() as db:
            db.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            row = db.execute('SELECT summary,performance,title,note FROM flight_results JOIN flight_sessions ON id=session_id WHERE session_id=%s', (name,)).fetchone()
            if not row:
                return self.local.detail(name)
            def samples(table):
                query = f"""SELECT sample FROM {table} WHERE session_id=%s
                    AND mod(ordinal, (SELECT count(*)/600+1 FROM {table} WHERE session_id=%s))=0
                    ORDER BY ordinal"""
                return (r[0] for r in db.execute(query, (name,name)))
            points = []
            for r in samples('telemetry'):
                point = dict(t=number(r,'sim_s'), x=number(r,'x_m',0), y=number(r,'y_m',0),
                             z=number(r,'z_m'), phase=r.get('phase'))
                if None not in point.values():
                    points.append(point)
            resources = [dict(t=number(r,'wall_elapsed_s'), cpu=number(r,'wsl_cpu_percent'),
                              ram=number(r,'wsl_ram_used_mb'), rtf=number(r,'rtf'),groups=process_samples(r))
                         for r in samples('performance_metrics')]
            return dict(id=name,title=row[2],note=row[3], summary=row[0], performance=row[1], points=points, resources=resources)


from pydantic import BaseModel, Field


class Annotation(BaseModel):
    title: str = Field(max_length=100)
    note: str = Field(max_length=2000)


def install_routes(app, model):
    @app.post('/api/annotations/{name}')
    def annotate(name: str, data: Annotation):
        with connect() as db:
            result = db.execute(
                'UPDATE flight_sessions SET title=%s,note=%s WHERE id=%s RETURNING id',
                (data.title.strip(), data.note.strip(), name)).fetchone()
            if not result:
                raise HTTPException(404, 'Phiên chưa được lưu vào cơ sở dữ liệu.')
        return {'id': name}


    @app.get('/api/plans')
    def plans():
        with connect() as db:
            rows = db.execute("""SELECT m.id,m.name,m.altitude,m.hold_s,m.revision,
                jsonb_agg(jsonb_build_object('x',w.x,'y',w.y,'z',w.z) ORDER BY w.ordinal)
                FROM missions m JOIN waypoints w ON m.id=w.mission_id GROUP BY m.id ORDER BY lower(m.name)""")
            return [dict(id=i,name=n,altitude=a,hold=h,revision=v,points=p) for i,n,a,h,v,p in rows]

    @app.post('/api/plans')
    def save(plan: model):
        try:
            with connect() as db:
                args = (plan.name.strip(),plan.altitude,plan.hold)
                if plan.id is None:
                    key, version = db.execute('INSERT INTO missions(name,altitude,hold_s) VALUES (%s,%s,%s) RETURNING id,revision',args).fetchone()
                else:
                    row = db.execute('UPDATE missions SET name=%s,altitude=%s,hold_s=%s,revision=revision+1 WHERE id=%s AND revision=%s RETURNING id,revision',
                                     args+(plan.id,plan.revision)).fetchone()
                    if not row:
                        raise HTTPException(409,'Kế hoạch đã thay đổi. Hãy tải lại trang.')
                    key, version = row
                    db.execute('DELETE FROM waypoints WHERE mission_id=%s',(key,))
                for i,p in enumerate(plan.points,1):
                    db.execute('INSERT INTO waypoints VALUES (%s,%s,%s,%s,%s)',(key,i,p.x,p.y,p.z))
                return dict(id=key,revision=version)
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409,'Tên kế hoạch đã tồn tại.')

    @app.post('/api/plans/{key}/delete')
    def delete(key:int, revision:int):
        with connect() as db:
            if not db.execute('DELETE FROM missions WHERE id=%s AND revision=%s',(key,revision)).rowcount:
                raise HTTPException(409,'Kế hoạch đã thay đổi. Hãy tải lại trang.')
        return dict(ok=True)


if __name__ == '__main__':
    with connect() as db:
        db.autocommit = True
        db.execute(Path(__file__).with_name('schema.sql').read_text())
    root = Path(os.environ.get('UAV_RUNS_DIR','~/uav_project/uav-mission-core/runs')).expanduser()
    root.mkdir(parents=True,exist_ok=True)
    print('Thư mục lịch sử:',root)
    print('Số phiên lỗi khi nhập:',sync(root))
    with connect() as db:
        print('Số phiên trong PostgreSQL:',db.execute('SELECT count(*) FROM flight_sessions').fetchone()[0])
