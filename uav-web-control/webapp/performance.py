"""WSL process monitoring; CPU time-based sampling, not message latency."""
import copy
import csv
import json
import os
import threading
import time
from collections import deque
from pathlib import Path
import psutil

GROUPS=('backend','gazebo','ardupilot','rviz','dds','bridge')


def classify_process(pid, name, argv, backend_pid):
    if pid==backend_pid:return 'backend'
    base=(name or '').lower()
    tokens=[os.path.basename(str(t)).lower() for t in (argv or [])]
    if base.startswith('arducopter') or any(t=='arducopter' for t in tokens):return 'ardupilot'
    if base.startswith('rviz'):return 'rviz'
    if base.startswith('micro_ros') or 'micro_ros_agent' in tokens:return 'dds'
    if base=='parameter_bridge' or 'parameter_bridge' in tokens:return 'bridge'
    # Gazebo's Ruby launcher can put the entire process title in argv[0].
    if base.startswith('ruby') and argv:
        title = argv[0].split(maxsplit=2)
        if len(title) >= 2 and os.path.basename(title[0]).lower() == 'gz' and title[1].lower() == 'sim':
            return 'gazebo'
    if 'gz-sim' in base or any('gz-sim' in t for t in tokens) or any(t=='gz' and i+1<len(tokens) and tokens[i+1]=='sim' for i,t in enumerate(tokens)):
        return 'gazebo'
    return None


class Rates:
    def __init__(self):
        self.lock=threading.Lock();self.started=time.monotonic();self.events={}
    def note(self, name):
        with self.lock:self.events.setdefault(name,deque(maxlen=4000)).append(time.monotonic())
    def snapshot(self):
        now=time.monotonic();span=min(5.,max(.1,now-self.started))
        with self.lock:
            values={}
            for name in ('pose','status','camera','camera_jpeg'):
                q=self.events.setdefault(name,deque(maxlen=4000))
                while q and q[0]<now-5:q.popleft()
                values[name]=len(q)/span
            return values


def real_time_factor(prev_wall,prev_sim,wall,sim):
    if prev_sim is None or sim is None or prev_wall is None or wall<=prev_wall or sim<prev_sim:return None
    return (sim-prev_sim)/(wall-prev_wall)


class Performance:
    def __init__(self, snapshot, camera):
        self.get_state=snapshot;self.camera=camera
        self.rates=Rates();self.lock=threading.RLock();self.stop_event=threading.Event()
        self.current={};self.series=deque(maxlen=180);self.thread=None
        self.previous_wall=self.previous_sim=None
        self.seen={};self.primed=False
        self.file=self.writer=self.folder=None;self.rows=[];self.record_start=None
        self.error=None
    def start(self):
        self.thread=threading.Thread(target=self.worker,name='performance',daemon=True);self.thread.start()
    def begin(self, folder):
        with self.lock:
            self.folder=Path(folder);self.rows=[];self.record_start=time.monotonic()
            self.file=(self.folder/'performance.csv').open('w',newline='',encoding='utf-8')
            self.writer=csv.writer(self.file)
            self.writer.writerow(['wall_elapsed_s','sim_s','phase','rtf','wsl_cpu_percent','wsl_ram_used_mb',
                'camera_enabled','pose_hz_wall','status_hz_wall','camera_hz_wall','jpeg_fps_wall',
                *[g+'_cpu_percent_1core' for g in GROUPS],*[g+'_rss_mb' for g in GROUPS]])
    def end(self):
        with self.lock:
            if self.file is None:return
            self.file.close();self.file=self.writer=None
            def avg(key):
                vals=[r[key] for r in self.rows if r.get(key) is not None]
                return sum(vals)/len(vals) if vals else None
            def peak(key):
                vals=[r[key] for r in self.rows if r.get(key) is not None]
                return max(vals) if vals else None
            summary=dict(samples=len(self.rows),rtf_mean=avg('rtf'),wsl_cpu_mean=avg('wsl_cpu'),
                wsl_cpu_peak=peak('wsl_cpu'),ram_mean_mb=avg('ram'),ram_peak_mb=peak('ram'),
                camera_enabled_samples=sum(r['camera_enabled'] for r in self.rows),
                groups={g:dict(cpu_percent_1core_mean=avg(g+'_cpu'),rss_mb_mean=avg(g+'_rss')) for g in GROUPS},
                note='WSL only. Process CPU: 100%=one logical core. RSS sums can double-count shared pages. Rates measured at backend per wall second; not latency. RTF includes pauses during this run if any.')
            (self.folder/'performance_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
            self.folder=None
    def sample(self):
        state=self.get_state();now=time.monotonic();sim=state.get('sim_s')
        rtf=real_time_factor(self.previous_wall,self.previous_sim,now,sim)
        self.previous_wall,self.previous_sim=now,sim
        rates=self.rates.snapshot();groups={g:dict(cpu_percent_1core=None,rss_mb=0.,count=0) for g in GROUPS}
        processes=[];seen_now=set();cpu_ready=set()
        for proc in psutil.process_iter(['pid','name','cmdline','create_time']):
            try:
                info=proc.info;group=classify_process(info['pid'],info['name'],info['cmdline'],os.getpid())
                if group is None:continue
                key=(info['pid'],info['create_time']);seen_now.add(key)
                was_seen=key in self.seen
                p=self.seen.get(key,proc);self.seen[key]=p
                cpu=p.cpu_percent(interval=None);rss=p.memory_info().rss/(1024**2)
                g=groups[group];g['count']+=1;g['rss_mb']+=rss
                if was_seen:
                    cpu_ready.add(group);g['cpu_percent_1core']=(g['cpu_percent_1core'] or 0)+cpu
                processes.append(dict(pid=info['pid'],name=info['name'],group=group,cpu_percent_1core=cpu if was_seen else None,rss_mb=rss))
            except (psutil.Error,OSError):continue
        self.seen={k:v for k,v in self.seen.items() if k in seen_now}
        system_cpu=psutil.cpu_percent(interval=None);memory=psutil.virtual_memory()
        if not self.primed:system_cpu=None;self.primed=True
        item=dict(wall_time_s=now,sim_s=sim,rtf=rtf,wsl_cpu_percent=system_cpu,
            wsl_ram_used_mb=memory.used/1024**2,wsl_ram_total_mb=memory.total/1024**2,
            logical_cpus=psutil.cpu_count(),groups=groups,processes=processes,rates=rates,camera=self.camera.snapshot(),
            phase=state.get('phase'),simulation_paused=state.get('simulation_paused'))
        with self.lock:
            self.current=item;self.error=None
            self.series.append({k:item[k] for k in ('wall_time_s','sim_s','rtf','wsl_cpu_percent','wsl_ram_used_mb')})
            if self.writer:
                cam=item['camera']['enabled']
                self.writer.writerow([now-self.record_start,sim,state.get('phase'),rtf,system_cpu,memory.used/1024**2,
                    cam,rates['pose'],rates['status'],rates['camera'],rates['camera_jpeg'],
                    *[groups[g]['cpu_percent_1core'] for g in GROUPS],*[groups[g]['rss_mb'] for g in GROUPS]])
                self.file.flush()
                self.rows.append(dict(rtf=rtf,wsl_cpu=system_cpu,ram=memory.used/1024**2,camera_enabled=cam,
                    **{g+'_cpu':groups[g]['cpu_percent_1core'] for g in GROUPS},
                    **{g+'_rss':groups[g]['rss_mb'] if groups[g]['count'] else None for g in GROUPS}))
    def snapshot(self):
        with self.lock:
            return dict(current=copy.deepcopy(self.current),series=list(self.series),error=self.error)
    def worker(self):
        while not self.stop_event.is_set():
            try:self.sample()
            except Exception as exc:
                with self.lock:self.error=str(exc)
            self.stop_event.wait(1.)
    def stop(self):
        self.stop_event.set()
        if self.thread:self.thread.join(timeout=5)
        self.end()
