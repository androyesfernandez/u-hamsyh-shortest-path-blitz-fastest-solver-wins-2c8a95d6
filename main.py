import os
from _heapq import heappop as _pop, heappush as _push

_BIG = 1 << 80


def _plain(adj, n, s, tmark, need):
    # Packed-D Dijkstra: D[v] = (dist << 15) | v, heap holds D values.
    D = [_BIG] * n
    D[s] = s
    if tmark is not None and need == 0:
        return D
    heap = [s]
    pop = _pop
    push = _push
    while heap:
        x = pop(heap)
        u = x & 32767
        if x != D[u]:
            continue
        if tmark is not None and tmark[u]:
            tmark[u] = 0
            need -= 1
            if need == 0:
                break
        base = x - u
        for e in adj[u]:
            v = e & 32767
            nd = base + (e - v) + v
            if nd < D[v]:
                D[v] = nd
                if adj[v] or (tmark is not None and tmark[v]):
                    push(heap, nd)
    return D


def _write(name, ans):
    out = ("\n".join([str(x) for x in ans]) + "\n").encode() if ans else b""
    fd = os.open("/output/" + name[:-3] + ".out",
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    view = memoryview(out)
    while view:
        view = view[os.write(fd, view):]
    os.close(fd)


_HEAVY_SRC = r'''
_DEDUPE_SRC = r"""
def _dedupe(a, qb, q):
    seen = {}
    groups = {}
    fan = {}
    for i, (s, t) in enumerate(zip(a[qb::2], a[qb + 1::2])):
        if i >= q:
            break
        key = (s << 15) | t
        rep = seen.get(key)
        if rep is None:
            seen[key] = i
            p = (t << 16) | i
            grp = groups.get(s)
            if grp is None:
                groups[s] = [p]
            else:
                grp.append(p)
        else:
            lst = fan.get(rep)
            if lst is None:
                fan[rep] = [i]
            else:
                lst.append(i)
    return groups, fan
"""

_DIAL_SRC = r"""
def _dial_core(adj, n, s, tmark, need, mw, D, touched):
    pop = _pop
    push = _push
    BIG = _BIG
    mod = mw + 1
    if D is None:
        D = [BIG] * n
    D[s] = s
    if touched is not None:
        touched.append(s)
    if tmark is not None and need == 0:
        return D
    buckets = [[] for _ in range(mod)]
    bmin = [1 << 62] * mod
    buckets[0].append(s)
    bmin[0] = 0
    active = [0]
    while active:
        d = pop(active)
        idx = d % mod
        bucket = buckets[idx]
        if not bucket:
            continue
        while True:
            cur = []
            keep = []
            for x in bucket:
                if x >> 15 == d:
                    cur.append(x)
                else:
                    keep.append(x)
            buckets[idx] = keep
            if not cur:
                break
            again = False
            for x in cur:
                u = x & 32767
                if x != D[u]:
                    continue
                if tmark is not None and tmark[u]:
                    tmark[u] = 0
                    need -= 1
                    if need == 0:
                        return D
                for e in adj[u]:
                    v = e & 32767
                    ndist = d + (e >> 15)
                    nd = (ndist << 15) | v
                    if nd < D[v]:
                        if touched is not None and D[v] == BIG:
                            touched.append(v)
                        D[v] = nd
                        j = ndist % mod
                        if ndist < bmin[j]:
                            bmin[j] = ndist
                            push(active, ndist)
                        buckets[j].append(nd)
                        if ndist == d:
                            again = True
            if not again:
                break
            bucket = buckets[idx]
        keep = buckets[idx]
        bmin[idx] = min([x >> 15 for x in keep]) if keep else 1 << 62
    return D


def _run_dial(adj, n, s, tmark, need, mw):
    return _dial_core(adj, n, s, tmark, need, mw, None, None)


def _run_many_dial(adj, n, groups, ans, mw):
    BIG = _BIG
    D = [BIG] * n
    tmark = bytearray(n)
    for s, grp in groups.items():
        ds = {p >> 16 for p in grp} if len(grp) <= 2048 else None
        if ds is not None and len(ds) <= 1024:
            ds.discard(s)
            for t in ds:
                tmark[t] = 1
            tm = tmark
            need = len(ds)
        else:
            ds = None
            tm = None
            need = 0
        touched = []
        _dial_core(adj, n, s, tm, need, mw, D, touched)
        for p in grp:
            dv = D[p >> 16]
            ans[p & 65535] = dv >> 15 if dv != BIG else -1
        for v in touched:
            D[v] = BIG
        if ds:
            for t in ds:
                tmark[t] = 0
"""

_STAMP_SRC = r"""
def _run_many_stamp(adj, n, groups, ans):
    pop = _pop
    push = _push
    BIG = _BIG
    D = [BIG] * n
    stamp = [0] * n
    tmark = [0] * n
    ver = 0
    for s, grp in groups.items():
        ver += 1
        ds = {p >> 16 for p in grp} if len(grp) <= 2048 else None
        need = 0
        if ds is not None and len(ds) <= 1024:
            ds.discard(s)
            need = len(ds)
            for t in ds:
                tmark[t] = ver
        else:
            ds = None
        D[s] = s
        stamp[s] = ver
        heap = [s]
        if ds is None or need > 0:
            while heap:
                x = pop(heap)
                u = x & 32767
                if x != D[u] or stamp[u] != ver:
                    continue
                if tmark[u] == ver:
                    tmark[u] = 0
                    need -= 1
                    if need == 0:
                        break
                base = x - u
                for e in adj[u]:
                    v = e & 32767
                    nd = base + (e - v) + v
                    if stamp[v] != ver or nd < D[v]:
                        D[v] = nd
                        stamp[v] = ver
                        if adj[v] or tmark[v] == ver:
                            push(heap, nd)
        for p in grp:
            t = p >> 16
            ans[p & 65535] = D[t] >> 15 if stamp[t] == ver else -1
"""

_BIDIR_SRC = r"""
def _run_bidir(adj, radj, n, groups, ans):
    pop = _pop
    push = _push
    BIG = _BIG
    INF = 1 << 62
    for s, grp in groups.items():
        for p in grp:
            t = p >> 16
            idx = p & 65535
            if t == s:
                ans[idx] = 0
                continue
            Df = [BIG] * n
            Db = [BIG] * n
            Df[s] = s
            Db[t] = t
            hf = [s]
            hb = [t]
            mu = INF
            while hf and hb:
                while hf and hf[0] != Df[hf[0] & 32767]:
                    pop(hf)
                while hb and hb[0] != Db[hb[0] & 32767]:
                    pop(hb)
                if not hf or not hb:
                    break
                tf = hf[0] >> 15
                tb = hb[0] >> 15
                if tf + tb >= mu:
                    break
                if tf <= tb:
                    x = pop(hf)
                    u = x & 32767
                    d = x >> 15
                    if Db[u] != BIG:
                        c = d + (Db[u] >> 15)
                        if c < mu:
                            mu = c
                    for e in adj[u]:
                        v = e & 32767
                        ndist = d + (e >> 15)
                        nd = (ndist << 15) | v
                        if Db[v] != BIG:
                            c = ndist + (Db[v] >> 15)
                            if c < mu:
                                mu = c
                        if nd < Df[v]:
                            Df[v] = nd
                            if adj[v] or v == t:
                                push(hf, nd)
                else:
                    x = pop(hb)
                    u = x & 32767
                    d = x >> 15
                    if Df[u] != BIG:
                        c = d + (Df[u] >> 15)
                        if c < mu:
                            mu = c
                    for e in radj[u]:
                        v = e & 32767
                        ndist = d + (e >> 15)
                        nd = (ndist << 15) | v
                        if Df[v] != BIG:
                            c = ndist + (Df[v] >> 15)
                            if c < mu:
                                mu = c
                        if nd < Db[v]:
                            Db[v] = nd
                            if radj[v] or v == s:
                                push(hb, nd)
            ans[idx] = mu if mu != INF else -1
"""


def _heavy(data, name):
    BIG = _BIG
    a = None
    if len(data) >= 65536:
        try:
            import _json

            class _Ctx:
                __slots__ = ("object_hook", "parse_int", "parse_float",
                             "parse_constant", "object_pairs_hook", "memo",
                             "strict")

            ctx = _Ctx()
            ctx.object_hook = None
            ctx.parse_int = int
            ctx.parse_float = float
            ctx.parse_constant = int
            ctx.object_pairs_hook = None
            ctx.memo = {}
            ctx.strict = True
            body = data.lstrip()
            tail = b"0]" if body[-1] <= 32 else b",0]"
            tbl = bytes.maketrans(b" \n\r\t", b",,,,")
            txt = (b"[" + body.translate(tbl) + tail).decode()
            a = _json.make_scanner(ctx)(txt, 0)[0]
            if len(a) < 3 or a[1] < 0 or a[2] < 0 or len(a) < 3 + 3 * a[1] + 2 * a[2]:
                a = None
        except Exception:
            a = None
    if a is None:
        a = list(map(int, data.split()))
    n = a[0]
    m = a[1]
    q = a[2]
    qb = 3 + 3 * m
    ans = [-1] * q
    if q and m == 0:
        i = 0
        for s, t in zip(a[qb::2], a[qb + 1::2]):
            if s == t:
                ans[i] = 0
            i += 1
            if i >= q:
                break
    elif q:
        adj = [[] for _ in range(n)]
        for u, v, w in zip(a[3:qb:3], a[4:qb:3], a[5:qb:3]):
            adj[u].append(w * 32768 + v)
        fan = None
        if q > 16384:
            g = {}
            exec(_DEDUPE_SRC, g)
            groups, fan = g["_dedupe"](a, qb, q)
        else:
            groups = {}
            for i, (s, t) in enumerate(zip(a[qb::2], a[qb + 1::2])):
                if i >= q:
                    break
                p = (t << 16) | i
                grp = groups.get(s)
                if grp is None:
                    groups[s] = [p]
                else:
                    grp.append(p)
        nsrc = len(groups)
        mw = None
        if m >= 2000:
            if max(a[5:qb:2991]) <= 128:
                mw = max(a[5:qb:3])
            else:
                mw = 129

        def marks(s, grp):
            if len(grp) <= 2048 or q > 16384:
                ds = {p >> 16 for p in grp}
                if len(ds) <= 1024:
                    ds.discard(s)
                    tmark = bytearray(n)
                    for t in ds:
                        tmark[t] = 1
                    return tmark, len(ds)
            return None, 0

        def fill(grp, D):
            for p in grp:
                dv = D[p >> 16]
                ans[p & 65535] = dv >> 15 if dv != BIG else -1

        def fragment(src):
            g = {"_pop": _pop, "_push": _push, "_BIG": BIG}
            exec(src, g)
            return g

        bidir = False
        if 4 <= q <= 16 and n >= 5000 and m >= 10000:
            bidir = True
            for grp in groups.values():
                if len({p >> 16 for p in grp}) > 2:
                    bidir = False
                    break
        if bidir:
            radj = [[] for _ in range(n)]
            for u, v, w in zip(a[3:qb:3], a[4:qb:3], a[5:qb:3]):
                radj[v].append(w * 32768 + u)
            fragment(_BIDIR_SRC)["_run_bidir"](adj, radj, n, groups, ans)
        elif nsrc > 32 and q <= 64 * nsrc:
            if mw is not None and mw <= 64:
                fragment(_DIAL_SRC)["_run_many_dial"](adj, n, groups, ans, mw)
            else:
                fragment(_STAMP_SRC)["_run_many_stamp"](adj, n, groups, ans)
        elif mw is not None and mw <= 128 and m >= 2000 and 2 * m > 3 * n:
            run_dial = fragment(_DIAL_SRC)["_run_dial"]
            for s, grp in groups.items():
                tmark, need = marks(s, grp)
                fill(grp, run_dial(adj, n, s, tmark, need, mw))
        else:
            for s, grp in groups.items():
                tmark, need = marks(s, grp)
                fill(grp, _plain(adj, n, s, tmark, need))
        if fan:
            for rep, lst in fan.items():
                val = ans[rep]
                for i in lst:
                    ans[i] = val
    _write(name, ans)
'''

_name = None
for _f in os.listdir("/input"):
    if _f.endswith(".in"):
        _name = _f
        break
_fd = os.open("/input/" + _name, os.O_RDONLY)
_size = os.fstat(_fd).st_size
_data = os.read(_fd, _size)
while len(_data) < _size:
    _chunk = os.read(_fd, _size - len(_data))
    if not _chunk:
        break
    _data += _chunk
os.close(_fd)

if len(_data) > 32768:
    exec(_HEAVY_SRC, globals())
    _heavy(_data, _name)
else:
    _a = list(map(int, _data.split()))
    _n, _m, _q = _a[0], _a[1], _a[2]
    _qb = 3 + 3 * _m
    _ans = [-1] * _q
    if _q and _m == 0:
        _i = 0
        for _s, _t in zip(_a[_qb::2], _a[_qb + 1::2]):
            if _s == _t:
                _ans[_i] = 0
            _i += 1
            if _i >= _q:
                break
    elif _q:
        _adj = [[] for _ in range(_n)]
        for _u, _v, _w in zip(_a[3:_qb:3], _a[4:_qb:3], _a[5:_qb:3]):
            _adj[_u].append(_w * 32768 + _v)
        _groups = {}
        for _i, (_s, _t) in enumerate(zip(_a[_qb::2], _a[_qb + 1::2])):
            if _i >= _q:
                break
            _p = (_t << 16) | _i
            _grp = _groups.get(_s)
            if _grp is None:
                _groups[_s] = [_p]
            else:
                _grp.append(_p)
        for _s, _grp in _groups.items():
            _tmark = None
            _need = 0
            if len(_grp) <= 2048:
                _ds = {_p >> 16 for _p in _grp}
                if len(_ds) <= 1024:
                    _ds.discard(_s)
                    _tmark = bytearray(_n)
                    for _t in _ds:
                        _tmark[_t] = 1
                    _need = len(_ds)
            _D = _plain(_adj, _n, _s, _tmark, _need)
            for _p in _grp:
                _dv = _D[_p >> 16]
                _ans[_p & 65535] = _dv >> 15 if _dv != _BIG else -1
    _write(_name, _ans)

os._exit(0)
