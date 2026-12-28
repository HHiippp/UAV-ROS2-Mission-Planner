import csv
import math
from .routes import world_route


def evaluate(path, config):
    with path.open(encoding='utf-8') as stream:
        rows=list(csv.DictReader(stream))
    samples=[]
    for row in rows:
        try:
            values=[float(row[k]) for k in ('sim_s','x_m','y_m','z_m')]
            if all(math.isfinite(v) for v in values): samples.append((row,values))
        except (ValueError,KeyError): continue
    altitude=float(config.get('altitude',3))
    origin=tuple(samples[0][1][1:3]) if samples else (0,0)
    route=[]
    if config.get('mission_type')=='square':
        x,y=origin;side=float(config.get('side',3))
        route=[(x+side,y,altitude),(x+side,y+side,altitude),(x,y+side,altitude),(x,y,altitude)]
    elif config.get('mission_type') in ('waypoints','rectangle','circle','survey'):
        route=world_route(config.get('points') or [],*origin,altitude)
    errors=[];route_errors=[];route3d_errors=[]
    def segment_distance(p,a,b):
        delta=[end-start for start,end in zip(a,b)]
        den=sum(v*v for v in delta)
        t=max(0,min(1,sum((v-start)*d for v,start,d in zip(p,a,delta))/den)) if den else 0
        return math.sqrt(sum((v-start-t*d)**2 for v,start,d in zip(p,a,delta)))
    for row,values in samples:
        phase=row['phase'];target=None
        if phase=='HOLD': target=altitude
        elif phase.startswith('LEVEL_'):
            try: target=config['pattern']['levels'][int(phase.split('_')[-1])-1]
            except (KeyError,IndexError,ValueError,TypeError): pass
        elif phase.startswith('WAYPOINT_'):
            target=altitude
            try: i=int(phase.split('_')[-1])-1
            except ValueError: i=-1
            if 0<=i<len(route):
                a=(*origin,altitude) if i==0 else route[i-1]
                b=route[i];target=b[2]
                route_errors.append(segment_distance(values[1:3],a[:2],b[:2]))
                route3d_errors.append(segment_distance(values[1:],a,b))
        if target is not None: errors.append(values[3]-target)
    def rmse(values):return math.sqrt(sum(v*v for v in values)/len(values)) if values else None
    wall=[]
    for row,_ in samples:
        try:
            t=float(row['wall_elapsed_s'])
            if math.isfinite(t):wall.append(t)
        except (KeyError,ValueError):pass
    return dict(duration_wall_s=max(0,wall[-1]-wall[0]) if wall else None,
        route_max_error_m=max(route_errors) if route_errors else None,route_rmse_m=rmse(route_errors),
        route_3d_rmse_m=rmse(route3d_errors),route_3d_max_error_m=max(route3d_errors) if route3d_errors else None,
        route_error_samples=len(route_errors),samples=len(samples),
        duration_sim_s=max(0,samples[-1][1][0]-samples[0][1][0]) if samples else None,
        altitude_rmse_m=rmse(errors),altitude_max_error_m=max(map(abs,errors)) if errors else None,
        altitude_samples=len(errors),distance_sampled_m=sum(math.dist(a[1][1:],b[1][1:]) for a,b in zip(samples,samples[1:])),
        note='Altitude error uses the target height of the current HOLD/WAYPOINT/LEVEL, including transitions. XY and 3D route errors are distance to the active planned segment, including vertical segments. Distance and duration are sampled estimates.')
