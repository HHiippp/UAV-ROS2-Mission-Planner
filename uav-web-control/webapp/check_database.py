"""Verify plan CRUD and archive import in an isolated temporary schema."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo
from . import database
from .app import SavedPlan
from .history import History


def check(root):
    with database.connect() as db:
        db.autocommit = True
        db.execute(Path(database.__file__).with_name('schema.sql').read_text())
    app = FastAPI()
    database.install_routes(app, SavedPlan)
    with TestClient(app) as client:
        plan = dict(name='Kiểm tra', altitude=3, hold=10, points=[dict(x=1,y=2,z=5)])
        response = client.post('/api/plans', json=plan)
        response.raise_for_status()
        plan.update(response.json())
        assert client.get('/api/plans').json() == [plan]
        plan['points'][0]['z'] = 4
        assert client.post('/api/plans', json=plan).json()['revision'] == 2
        assert client.post('/api/plans', json=plan).status_code == 409
        client.post(f"/api/plans/{plan['id']}/delete?revision=2").raise_for_status()
        assert client.get('/api/plans').json() == []
    archive = database.Archive(History(root))
    run = root/'sample'
    run.mkdir()
    (run/'summary.json').write_text('{"outcome":"success","config":{}}')
    (run/'telemetry.csv').write_text('sim_s,x_m,y_m,z_m,phase\n1,2,3,4,test\n')
    (run/'events.jsonl').write_text('{"phase":"test"}\n')
    (run/'performance.csv').write_text('wall_elapsed_s,rtf,backend_cpu_percent_1core,backend_rss_mb\n1,0.5,12,100\n')
    for _ in range(2):
        assert database.sync(root) == 0
    with TestClient(app) as client:
        data = dict(title='Phiên thử', note='Ghi chú')
        client.post('/api/annotations/sample', json=data).raise_for_status()
        assert client.post('/api/annotations/missing', json=data).status_code == 404
        assert client.post('/api/annotations/sample', json=dict(note='x'*2001)).status_code == 422
    (run/'summary.json').write_text('{"outcome":"success","config":{"updated":true}}')
    assert database.sync(root) == 0
    assert archive.list()[0]['title'] == data['title']
    assert archive.detail('sample')['note'] == data['note']
    assert archive.detail('sample')['summary']['config']['updated']
    run.rename(root.parent/'offline')
    assert len(archive.list()) == 1
    detail = archive.detail('sample')
    assert detail['points'][0]['z'] == 4
    assert detail['resources'][0]['rtf'] == 0.5
    assert detail['resources'][0]['groups']['backend']['cpu'] == 12
    with database.connect() as db:
        assert db.execute('SELECT count(*) FROM flight_events').fetchone()[0] == 1


if __name__ == '__main__':
    schema = 'check_' + uuid4().hex
    with database.connect() as admin:
        admin.autocommit = True
        admin.execute('CREATE SCHEMA ' + schema)
        try:
            os.environ['FLIGHTDECK_DSN'] = make_conninfo(os.environ.get('FLIGHTDECK_DSN','dbname=flightdeck'),
                                                         options='-c search_path=' + schema)
            with TemporaryDirectory() as folder:
                check(Path(folder)/'runs')
        finally:
            admin.execute('DROP SCHEMA ' + schema + ' CASCADE')
    print('Đạt kiểm tra PostgreSQL: lưu, mở, sửa, xóa kế hoạch và nhập lại lịch sử.')
