import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .gimbal import Gimbal
from .history import History
from .manager import Manager


class GimbalInput(BaseModel):
    smooth: bool = False
    pitch_deg: float = Field(ge=-30, le=80, allow_inf_nan=False)


class CameraInput(BaseModel):
    enabled: bool


class SimulationInput(BaseModel):
    paused: bool


class RoutePoint(BaseModel):
    z: float | None = Field(default=None, ge=1, le=10, allow_inf_nan=False)
    x: float = Field(ge=-10, le=10, allow_inf_nan=False)
    y: float = Field(ge=-10, le=10, allow_inf_nan=False)


class MissionInput(BaseModel):
    points: list[RoutePoint] = Field(default_factory=list, max_length=8)

    @model_validator(mode='after')
    def check_route(self):
        if self.mission_type == 'waypoints' and not self.points:
            raise ValueError('Cần ít nhất một điểm bay.')
        import math
        if any(not math.isfinite(v) or not 1 <= v <= 10 for v in self.levels):
            raise ValueError('Mỗi mức cao phải trong khoảng 1–10 mét.')
        return self

    mission_type: Literal['hover','square','waypoints','rectangle','circle','survey','altitude_steps'] = 'hover'
    length: float = Field(default=6, ge=2, le=10, allow_inf_nan=False)
    width: float = Field(default=4, ge=2, le=10, allow_inf_nan=False)
    radius: float = Field(default=3, ge=1, le=5, allow_inf_nan=False)
    lanes: int = Field(default=4, ge=2, le=6)
    levels: list[float] = Field(default_factory=lambda: [2,4,3], min_length=1, max_length=6)
    side: float = Field(default=3, ge=2, le=10, allow_inf_nan=False)
    auto_pause: bool = True
    altitude: float = Field(default=3, ge=1, le=10, allow_inf_nan=False)
    hold: float = Field(default=10, ge=1, le=120, allow_inf_nan=False)


class SavedPoint(RoutePoint):
    z: float = Field(ge=1, le=10, allow_inf_nan=False)


class SavedPlan(BaseModel):
    id: int | None = None
    revision: int | None = None
    name: str = Field(min_length=1, max_length=100, pattern=r"\S")
    altitude: float = Field(ge=1, le=10)
    hold: float = Field(ge=1, le=120)
    points: list[SavedPoint] = Field(min_length=1, max_length=8)


def create_app(manager=None, output=None):
    root = Path(output or os.environ.get('UAV_RUNS_DIR', str(Path.home()/'uav_project/uav-mission-core/runs')))
    manager = manager or Manager(root)
    local = History(root)
    enabled = bool(os.environ.get("FLIGHTDECK_DSN"))
    history = local
    if enabled:
        from . import database
        history = database.Archive(local)

    async def archive_loop():
        import logging
        while True:
            try:
                await asyncio.to_thread(database.sync, local.root)
            except Exception:
                logging.getLogger(__name__).exception("Lỗi đồng bộ lịch sử")
            await asyncio.sleep(10)
    gimbal = Gimbal()
    # Exposed for transport tests; this is not measured joint feedback.
    app_gimbal = gimbal

    @asynccontextmanager
    async def lifespan(app):
        manager.start()
        task = asyncio.create_task(archive_loop()) if enabled else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            await asyncio.to_thread(manager.stop)

    app = FastAPI(title='UAV Control · Local SITL', lifespan=lifespan)
    if enabled:
        database.install_routes(app, SavedPlan)
    app.state.manager = manager
    app.state.gimbal = app_gimbal
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost','127.0.0.1','testserver'])

    @app.middleware('http')
    async def local_controls(request: Request, call_next):
        if request.method == 'POST':
            origin = request.headers.get('origin')
            if request.headers.get('x-uav-control') != 'local' or (origin and urlparse(origin).netloc != request.headers.get('host')):
                from fastapi.responses import JSONResponse
                return JSONResponse({'detail':'Control requests must originate from this local web interface'}, status_code=403)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.get('/api/connections')
    def connections():
        return manager.connections()

    @app.get('/api/compare')
    def compare(a: str, b: str):
        try:
            left, right = history.detail(a), history.detail(b)
        except ValueError as exc:
            raise HTTPException(404, str(exc))
        from uav_core.patterns import comparable_config
        ca, cb = left['summary'].get('config',{}), right['summary'].get('config',{})
        same = comparable_config(ca)==comparable_config(cb) and bool(ca) and bool(cb)
        return dict(left=left,right=right,same_config=same,
            warning=None if same else 'Thông số nhiệm vụ khác nhau hoặc thiếu cấu hình; chỉ đối chiếu mô tả, không kết luận cấu hình nào nhanh hơn.')

    @app.get('/api/status')
    def status():
        return manager.snapshot()

    @app.post('/api/mission', status_code=202)
    def mission(body: MissionInput):
        try:
            manager.submit('mission', body.altitude, body.hold, body.mission_type, body.side, body.auto_pause, points=[(v.x,v.y) if v.z is None else (v.x,v.y,v.z) for v in body.points], pattern={k:getattr(body,k) for k in ("length","width","radius","lanes","levels")})
        except ValueError as exc:
            raise HTTPException(409, str(exc))
        return {'accepted':True, 'message':'Đã xếp nhiệm vụ; theo dõi tiến độ để xác nhận hoàn thành.'}

    @app.post('/api/land', status_code=202)
    def land():
        try:
            manager.submit('land')
        except ValueError as exc:
            raise HTTPException(409, str(exc))
        return {'accepted':True, 'message':'Đã yêu cầu LAND; chờ xác nhận chạm đất và disarm.'}

    @app.post('/api/simulation')
    def simulation(body: SimulationInput):
        try:
            return manager.simulation_control(body.paused)
        except ValueError as exc:
            raise HTTPException(409, str(exc))

    @app.get('/api/camera/gimbal')
    def gimbal_feedback():
        try:
            return app.state.gimbal.feedback()
        except ValueError as exc:
            raise HTTPException(409, str(exc))

    @app.post('/api/camera/gimbal')
    def camera_gimbal(body: GimbalInput):
        if manager.simulator.paused is True:
            raise HTTPException(409, 'Mô phỏng đang tạm dừng. Bấm Tiếp tục rồi chỉnh góc camera.')
        try:
            return app.state.gimbal.command(body.pitch_deg, smooth=True) if body.smooth else app.state.gimbal.command(body.pitch_deg)
        except ValueError as exc:
            raise HTTPException(409, str(exc))

    @app.get('/api/camera')
    def camera_status():
        return manager.camera.snapshot()

    @app.post('/api/camera')
    def camera_control(body: CameraInput):
        return manager.camera.set_enabled(body.enabled)

    @app.get('/api/camera/frame.jpg')
    def camera_frame(download: bool = False):
        jpeg = manager.camera.frame()
        if jpeg is None:
            raise HTTPException(404, 'Camera tắt hoặc chưa nhận được ảnh. Kiểm tra Gazebo đang Play.')
        headers = {'Content-Disposition':'attachment; filename="uav-camera.jpg"'} if download else {}
        return Response(jpeg, media_type='image/jpeg', headers=headers)

    @app.get('/api/performance')
    def performance():
        return manager.performance.snapshot()

    @app.get('/api/runs')
    def runs():
        return history.list()

    @app.get('/api/runs/{name}')
    def detail(name: str):
        try:
            return history.detail(name)
        except ValueError as exc:
            raise HTTPException(404, str(exc))

    @app.post('/api/runs/{name}/remove')
    def remove_run(name: str):
        state = manager.snapshot()
        if state.get('active') and state.get('run_id') == name:
            raise HTTPException(409, 'Đợi phiên đang chạy kết thúc trước khi xóa.')
        try:
            history.remove(name)
        except ValueError as exc:
            raise HTTPException(404, str(exc))
        return {'id': name}

    @app.get('/api/runs/{name}/download/{filename}')
    def download(name: str, filename: str):
        if filename not in ('telemetry.csv','summary.json','events.jsonl','performance.csv','performance_summary.json'):
            raise HTTPException(404)
        try:
            path = history.folder(name) / filename
            if path.is_symlink() or not path.is_file():
                raise ValueError('File not found')
        except ValueError as exc:
            raise HTTPException(404, str(exc))
        return FileResponse(path, filename=f'{name}_{filename}')

    static = Path(__file__).parent / 'static'
    @app.get('/')
    def home():
        return FileResponse(static / 'index.html')
    app.mount('/static', StaticFiles(directory=static), name='static')
    return app

app = create_app()
