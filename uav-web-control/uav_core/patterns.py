"""Bounded mission templates, ENU offsets in metres. No ROS dependency."""
import math


def bounded(value, lo, hi):
    if not isinstance(value, (float, int)) or not math.isfinite(value) or not lo <= value <= hi:
        raise ValueError(f'Tham số phải trong khoảng {lo}–{hi}.')
    return float(value)


def validate_levels(levels):
    if not isinstance(levels, (list, tuple)) or not 1 <= len(levels) <= 6:
        raise ValueError('Cần 1–6 mức cao.')
    return [bounded(v, 1, 10) for v in levels]


def pattern_points(kind, config):
    if kind == 'circle':
        radius = bounded(config.get('radius', 3), 1, 5)
        # Start and finish at the takeoff XY; circle centre is one radius east.
        # Stop-and-settle waypoints intentionally retain the proven controller.
        return [(round(radius-radius*math.cos(i*2*math.pi/24),5),
                 round(radius*math.sin(i*2*math.pi/24),5)) for i in range(1,25)]
    length = bounded(config.get('length', 6), 2, 10)
    width = bounded(config.get('width', 4), 2, 10)
    if kind == 'rectangle':
        return [(length,0),(length,width),(0,width),(0,0)]
    if kind == 'survey':
        lanes = config.get('lanes',4)
        if not isinstance(lanes,int) or not 2 <= lanes <= 6:
            raise ValueError('Cần 2–6 đường quét.')
        points=[]
        for i in range(lanes):
            y=width*i/(lanes-1)
            ends=(0,length) if i%2==0 else (length,0)
            points.extend((x,y) for x in ends)
        return points + [(0,0)]
    raise ValueError('Loại nhiệm vụ không hợp lệ.')


def comparable_config(config):
    """Only parameters used by the selected mission affect equivalence."""
    kind=config.get('mission_type')
    result={k:config.get(k) for k in ('mission_type','altitude','hold')}
    fields={'square':('side',),'waypoints':('points',)}
    for key in fields.get(kind,()): result[key]=config.get(key)
    defaults={'length':6,'width':4,'radius':3,'lanes':4,'levels':[2,4,3]}
    for key in {'rectangle':('length','width'),'circle':('radius',),'survey':('length','width','lanes'),'altitude_steps':('levels',)}.get(kind,()):
        result[key]=(config.get('pattern') or {}).get(key,defaults[key])
    return result
