"""ENU route geometry. XY offsets from takeoff; Z is height above home."""
import math


def validate_points(points, limit=8):
    if not isinstance(points,(list,tuple)) or not 1 <= len(points) <= limit:
        raise ValueError(f'Cần 1 đến {limit} điểm bay.')
    result=[]
    for point in points:
        if not isinstance(point,(list,tuple)) or len(point) not in (2,3):
            raise ValueError('Mỗi điểm cần X, Y hoặc X, Y, độ cao.')
        if any(not isinstance(v,(int,float)) or not math.isfinite(v) for v in point):
            raise ValueError('Tọa độ phải là số hữu hạn.')
        if any(abs(v)>10 for v in point[:2]):
            raise ValueError('X và Y phải trong khoảng -10 đến 10 mét.')
        if len(point)==3 and not 1 <= point[2] <= 10:
            raise ValueError('Độ cao mỗi điểm phải trong khoảng 1–10 mét.')
        result.append(tuple(point))
    return result


def world_route(points, x, y, altitude):
    route=[(x+p[0],y+p[1],p[2] if len(p)==3 else altitude) for p in points]
    if route and route[-1][:2] != (x,y):
        route.append((x,y,route[-1][2]))
    return route
