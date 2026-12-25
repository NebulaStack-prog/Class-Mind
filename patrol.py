"""Coordinates are shared by the rendered scene and the discrete simulation."""
from functools import lru_cache
from math import hypot, cos, sin, radians, atan2

ROUTES = ("Змейка", "По периметру", "Чередование")
REACH, HALF = 108, radians(39)
PATHS = (
    [(200,54),(50,54),(50,283),(110,283),(110,54),(170,54),(170,283),
     (230,283),(230,54),(290,54),(290,283),(350,283),(350,54)],
    [(200,54),(350,54),(350,283),(50,283),(50,54)],
    [(200,54),(170,54),(170,283),(290,283),(290,54),(110,54),(110,283),
     (230,283),(230,54),(350,54),(350,283),(50,283),(50,54)]
)

@lru_cache(maxsize=64)
def seats(n):
    columns = min(5,n)
    rows = (n+4)//5
    return tuple((80+60*((5-columns)//2+i%5), 78+36*((6-rows)//2+i//5)) for i in range(n))

def pose(route, time):
    path = PATHS[route]
    edges = list(zip(path,path[1:]+path[:1]))
    distance = time*8 % sum(hypot(a-c,b-d) for (a,b),(c,d) in edges)
    for (x,y),(u,v) in edges:
        length = hypot(u-x,v-y)
        if distance < length:
            angle = atan2(v-y,u-x)
            return x+distance*cos(angle), y+distance*sin(angle), angle
        distance -= length
    return pose(route,0)

@lru_cache(maxsize=4096)
def visible(route,n,t):
    x,y,a = pose(route,t)
    dx,dy = cos(a),sin(a)
    def inside(u,v):
        dist = hypot(u,v)
        return dist <= REACH and u*dx+v*dy >= dist*cos(HALF)
    return tuple(inside(u-x,v-y) for u,v in seats(n))
