import heapq, math, pcbnew

PCB_PATH = r'.copperpilot/tmp/staging/high-med-fixes/candidate/OrbitCore-TMR.kicad_pcb'
MM = 1e6
board = pcbnew.LoadBoard(PCB_PATH)

# 1. Deduplicate exact co-located same-net vias
seen_vias = {}
dup_vias = []
for tr in board.GetTracks():
    if isinstance(tr, pcbnew.PCB_VIA):
        vp = tr.GetPosition()
        k = (tr.GetNetname(), round(vp.x/MM, 2), round(vp.y/MM, 2))
        if k in seen_vias:
            dup_vias.append(tr)
        else:
            seen_vias[k] = tr
for v in dup_vias:
    print(f'Removed co-located via: {v.GetNetname()} ({v.GetPosition().x/MM:.2f},{v.GetPosition().y/MM:.2f})')
    board.Remove(v)

# 2. Remove redundant same-net vias too close to existing via/PTH, redirecting attached tracks
redirects = [
    ('GND',      (58.75, 72.25), (58.925, 72.625)),
    ('GND',      (34.00, 52.00), (34.092, 52.319)),
    ('GND',      (19.00, 84.50), (19.080, 85.000)),
    ('VMCU_C',   (86.50, 37.25), (86.705, 36.970)),
    ('BUS_MOSI', (57.25, 84.75), (57.240, 85.000)),
    ('VMCU_B',   (63.50, 29.00), (63.500, 29.350)),
]

all_tracks = board.GetTracks()
to_del = []
for tr in all_tracks:
    nn = tr.GetNetname()
    for rnn, (ox, oy), (nx, ny) in redirects:
        if nn != rnn:
            continue
        if isinstance(tr, pcbnew.PCB_VIA):
            vp = tr.GetPosition()
            if abs(vp.x/MM - ox) < 0.05 and abs(vp.y/MM - oy) < 0.05:
                if rnn == 'VMCU_B':
                    tr.SetPosition(pcbnew.VECTOR2I(int(round(nx*MM)), int(round(ny*MM))))
                    print(f'Moved via {rnn}: ({ox},{oy}) -> ({nx},{ny})')
                else:
                    to_del.append(tr)
                    print(f'Removing redundant via {rnn}: ({ox},{oy}) -> redirecting to ({nx},{ny})')
        elif isinstance(tr, pcbnew.PCB_TRACK):
            s, e = tr.GetStart(), tr.GetEnd()
            if abs(s.x/MM - ox) < 0.05 and abs(s.y/MM - oy) < 0.05:
                tr.SetStart(pcbnew.VECTOR2I(int(round(nx*MM)), int(round(ny*MM))))
            if abs(e.x/MM - ox) < 0.05 and abs(e.y/MM - oy) < 0.05:
                tr.SetEnd(pcbnew.VECTOR2I(int(round(nx*MM)), int(round(ny*MM))))
for v in to_del:
    board.Remove(v)

# 3. Route the final 3 unconnected items with tight A* (0.16mm grid, 0.14mm signal / 0.205mm +3V3 clearance)
bb = board.GetBoardEdgesBoundingBox()
XMIN, YMIN = bb.GetLeft()/MM + 0.8, bb.GetTop()/MM + 0.8
XMAX, YMAX = bb.GetRight()/MM - 0.8, bb.GetBottom()/MM - 0.8
STEP = 0.20
NX = int((XMAX - XMIN) / STEP) + 1
NY = int((YMAX - YMIN) / STEP) + 1
VIA_D, VIA_DRILL = 0.50, 0.25
VIA_R = VIA_D / 2.0

def to_g(x, y): return (int(round((x - XMIN)/STEP)), int(round((y - YMIN)/STEP)))
def to_w(gx, gy): return (XMIN + gx*STEP, YMIN + gy*STEP)

HASH = 1.0
grid_hash = [{}, {}]
def register_item(item):
    nn, lyr, kind, d = item
    if kind == 't':
        x1,y1,x2,y2,hw = d
        minx,maxx = min(x1,x2)-hw-0.35, max(x1,x2)+hw+0.35
        miny,maxy = min(y1,y2)-hw-0.35, max(y1,y2)+hw+0.35
    elif kind == 'v':
        vx,vy,vr,dr = d
        minx,maxx = vx-vr-0.45, vx+vr+0.45
        miny,maxy = vy-vr-0.45, vy+vr+0.45
    else:
        x1,y1,x2,y2,dr = d
        minx,maxx = x1-0.45, x2+0.45
        miny,maxy = y1-0.45, y2+0.45
    for hx in range(int(math.floor(minx/HASH)), int(math.floor(maxx/HASH))+1):
        for hy in range(int(math.floor(miny/HASH)), int(math.floor(maxy/HASH))+1):
            grid_hash[lyr].setdefault((hx,hy), []).append(item)

for fp in board.GetFootprints():
    for pad in fp.Pads():
        nn = pad.GetNetname()
        p = pad.GetPosition()
        s = pad.GetSize()
        px, py = p.x/MM, p.y/MM
        sx, sy = s.x/MM, s.y/MM
        if abs((pad.GetOrientationDegrees() % 180) - 90) < 10:
            sx, sy = sy, sx
        is_pth = pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
        dr = pad.GetDrillSize().x/MM/2.0 if is_pth else 0.0
        if is_pth:
            register_item((nn, 0, 'p', (px-sx/2, py-sy/2, px+sx/2, py+sy/2, dr)))
            register_item((nn, 1, 'p', (px-sx/2, py-sy/2, px+sx/2, py+sy/2, dr)))
        else:
            register_item((nn, 0 if pad.IsOnLayer(pcbnew.F_Cu) else 1, 'p', (px-sx/2, py-sy/2, px+sx/2, py+sy/2, 0.0)))

for tr in board.GetTracks():
    nn = tr.GetNetname()
    if isinstance(tr, pcbnew.PCB_VIA):
        vp = tr.GetPosition()
        vr = tr.GetWidth(pcbnew.F_Cu)/MM/2.0
        dr = tr.GetDrillValue()/MM/2.0
        register_item((nn, 0, 'v', (vp.x/MM, vp.y/MM, vr, dr)))
        register_item((nn, 1, 'v', (vp.x/MM, vp.y/MM, vr, dr)))
    elif isinstance(tr, pcbnew.PCB_TRACK) and tr.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu):
        s, e = tr.GetStart(), tr.GetEnd()
        register_item((nn, 0 if tr.GetLayer()==pcbnew.F_Cu else 1, 't', (s.x/MM, s.y/MM, e.x/MM, e.y/MM, tr.GetWidth()/MM/2.0)))

def pt_seg_d2(px, py, x1, y1, x2, y2):
    dx, dy = x2-x1, y2-y1
    if dx==0 and dy==0: return (px-x1)**2 + (py-y1)**2
    t = max(0.0, min(1.0, ((px-x1)*dx + (py-y1)*dy)/(dx*dx+dy*dy)))
    return (px-(x1+t*dx))**2 + (py-(y1+t*dy))**2

def cell_blocked(gx, gy, lyr, net_name, hw, clr, is_via=False):
    x, y = to_w(gx, gy)
    if x < XMIN or x > XMAX or y < YMIN or y > YMAX:
        return True
    cand = grid_hash[lyr].get((int(math.floor(x/HASH)), int(math.floor(y/HASH))))
    if not cand: return False
    r = VIA_R if is_via else hw
    for nn, _, kind, d in cand:
        if kind == 'v' and is_via:
            vx, vy, vr, odr = d
            if (x-vx)**2 + (y-vy)**2 < (VIA_DRILL/2 + odr + 0.30)**2:
                return True
        if kind == 'p' and is_via:
            x1, y1, x2, y2, odr = d
            if odr > 0 and (x-(x1+x2)/2)**2 + (y-(y1+y2)/2)**2 < (VIA_DRILL/2 + odr + 0.30)**2:
                return True
        if nn == net_name:
            continue
        if kind == 't':
            x1,y1,x2,y2,ohw = d
            req = r + ohw + clr
            if pt_seg_d2(x, y, x1, y1, x2, y2) < req*req:
                return True
        elif kind == 'v':
            vx,vy,vr,odr = d
            req = r + vr + clr
            if (x-vx)**2 + (y-vy)**2 < req*req:
                return True
        else:
            x1,y1,x2,y2,odr = d
            cx, cy = max(x1,min(x2,x)), max(y1,min(y2,y))
            req = r + clr
            if (x-cx)**2 + (y-cy)**2 < req*req:
                return True
    return False

def astar(net_name, sx, sy, s_lyr, tx, ty, t_lyr, hw, clr):
    sg, tg = to_g(sx, sy), to_g(tx, ty)
    for pad_mm in (10.0, 22.0, 38.0):
        bx1 = max(0, int((min(sx,tx)-pad_mm-XMIN)/STEP))
        bx2 = min(NX-1, int((max(sx,tx)+pad_mm-XMIN)/STEP))
        by1 = max(0, int((min(sy,ty)-pad_mm-YMIN)/STEP))
        by2 = min(NY-1, int((max(sy,ty)+pad_mm-YMIN)/STEP))
        cache = {}
        def is_b(gx, gy, lyr, via=False):
            if gx<bx1 or gx>bx2 or gy<by1 or gy>by2: return True
            if (gx==sg[0] and gy==sg[1] and lyr==s_lyr) or (gx==tg[0] and gy==tg[1] and lyr==t_lyr): return False
            k=(gx,gy,lyr,via)
            if k not in cache: cache[k] = cell_blocked(gx,gy,lyr,net_name,hw,clr,via)
            return cache[k]
        pq = [(math.hypot(sg[0]-tg[0], sg[1]-tg[1]), 0.0, sg[0], sg[1], s_lyr)]
        dist = {(sg[0],sg[1],s_lyr): 0.0}
        prev = {}
        pops = 0
        dirs = [(1,0,1.0),(-1,0,1.0),(0,1,1.0),(0,-1,1.0),(1,1,1.414),(-1,1,1.414),(1,-1,1.414),(-1,-1,1.414)]
        while pq and pops < 200000:
            _, g, gx, gy, lyr = heapq.heappop(pq)
            pops += 1
            if gx==tg[0] and gy==tg[1] and lyr==t_lyr:
                p = []
                cur = (gx,gy,lyr)
                while cur in prev:
                    p.append(cur); cur = prev[cur]
                p.append(cur); p.reverse()
                return p
            if g > dist.get((gx,gy,lyr), 1e18): continue
            for dx, dy, cost in dirs:
                nx, ny = gx+dx, gy+dy
                if is_b(nx, ny, lyr, False): continue
                ng = g + cost
                k = (nx, ny, lyr)
                if ng < dist.get(k, 1e18):
                    dist[k]=ng; prev[k]=(gx,gy,lyr)
                    heapq.heappush(pq, (ng+math.hypot(nx-tg[0],ny-tg[1]), ng, nx, ny, lyr))
            if (gx,gy)!=sg and (gx,gy)!=tg:
                nl = 1-lyr
                if not is_b(gx,gy,lyr,True) and not is_b(gx,gy,nl,True):
                    ng = g + 5.0
                    k = (gx,gy,nl)
                    if ng < dist.get(k, 1e18):
                        dist[k]=ng; prev[k]=(gx,gy,lyr)
                        heapq.heappush(pq, (ng+math.hypot(gx-tg[0],gy-tg[1]), ng, gx, gy, nl))
    return None

def commit(net_name, path, sx, sy, sl, tx, ty, tl, w):
    pts = [(sx,sy,sl)] + [(*to_w(gx,gy), l) for gx,gy,l in path[1:-1]] + [(tx,ty,tl)]
    merged = [pts[0]]
    for i in range(1, len(pts)-1):
        px,py,pl = merged[-1]; cx,cy,cl = pts[i]; nx,ny,nl = pts[i+1]
        if pl==cl==nl and abs((cx-px)*(ny-cy)-(cy-py)*(nx-cx)) < 1e-4:
            continue
        merged.append((cx,cy,cl))
    merged.append(pts[-1])
    for i in range(len(merged)-1):
        x1,y1,l1 = merged[i]; x2,y2,l2 = merged[i+1]
        if l1 != l2:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(int(round(x1*MM)), int(round(y1*MM))))
            v.SetWidth(int(VIA_D*MM)); v.SetDrill(int(VIA_DRILL*MM))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(board.FindNet(net_name))
            board.Add(v)
            register_item((net_name, 0, 'v', (x1,y1,VIA_R,VIA_DRILL/2.0)))
            register_item((net_name, 1, 'v', (x1,y1,VIA_R,VIA_DRILL/2.0)))
        else:
            tr = pcbnew.PCB_TRACK(board)
            tr.SetLayer(pcbnew.F_Cu if l1==0 else pcbnew.B_Cu)
            tr.SetWidth(int(w*MM))
            tr.SetNet(board.FindNet(net_name))
            tr.SetStart(pcbnew.VECTOR2I(int(round(x1*MM)), int(round(y1*MM))))
            tr.SetEnd(pcbnew.VECTOR2I(int(round(x2*MM)), int(round(y2*MM))))
            board.Add(tr)
            register_item((net_name, l1, 't', (x1,y1,x2,y2,w/2.0)))

finals = [
    ('+3V3',        61.25, 78.25, 0, 59.30, 70.025, 0, 0.25, 0.21),
    ('B_VDDA',      40.325, 47.50, 0, 30.50, 47.7125, 0, 0.20, 0.145),
    ('B_ALERT_B_N', 34.325, 33.50, 0, 40.325, 38.50, 0, 0.18, 0.145),
]
for nn, sx, sy, sl, tx, ty, tl, w, clr in finals:
    p = astar(nn, sx, sy, sl, tx, ty, tl, w/2.0, clr)
    if p is not None:
        commit(nn, p, sx, sy, sl, tx, ty, tl, w)
        print(f'ROUTED {nn}: steps={len(p)}')
    else:
        print(f'FAILED {nn}!')

pcbnew.SaveBoard(PCB_PATH, board)
print('Saved finished staged PCB!')
