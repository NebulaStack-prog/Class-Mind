"""Coordinates are shared by the rendered scene and the discrete simulation."""
from functools import lru_cache
from math import pi, hypot, cos, sin, radians, atan2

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

@lru_cache(maxsize=3)
def track(route):
    path = PATHS[route]
    return tuple((x,y,hypot(u-x,v-y),atan2(v-y,u-x))
                 for (x,y),(u,v) in zip(path,path[1:]+path[:1]))


@lru_cache(maxsize=1024)
def pause(seed, index, block):
    from random import Random
    rng = Random(f"{seed}/{index}/{block}")
    return rng.randint(6,15), rng.choice((-1,1))


def teacher(route,t,index=0,count=1,seed=28):
    """One reproducible four-second scan during each 22-second block."""
    block,offset = divmod(t,22)
    begin,side = pause(seed,index,block)
    elapsed = offset-begin
    stopped = 0 <= elapsed < 4
    walk = block*18 + offset - min(4,max(0,elapsed))
    edges = track(route)
    length = sum(edge[2] for edge in edges)
    distance = (walk*8 + length*index/count) % length
    for x,y,size,angle in edges:
        if distance < size:
            turn = side*radians(82)*sin(elapsed*pi/2) if stopped else 0
            return x+distance*cos(angle), y+distance*sin(angle), angle+turn, stopped
        distance -= size
    raise ArithmeticError("Invalid patrol distance")


def pose(route,time):
    return teacher(route,time)[:3]


@lru_cache(maxsize=8192)
def visible(route,n,t,count=1,seed=28):
    seen = [False]*n
    for j in range(count):
        x,y,a,_ = teacher(route,t,j,count,seed)
        dx,dy = cos(a),sin(a)
        for i,(u,v) in enumerate(seats(n)):
            dist = hypot(u-x,v-y)
            if dist <= REACH and (u-x)*dx+(v-y)*dy >= dist*cos(HALF):
                seen[i] = True
    return tuple(seen)


@lru_cache(maxsize=4096)
def sweep(route,n,t,count,seed):
    """Check the whole action interval, including both endpoints."""
    frames = [visible(route,n,t+k/20,count,seed) for k in range(21)]
    return tuple(map(any,zip(*frames)))
