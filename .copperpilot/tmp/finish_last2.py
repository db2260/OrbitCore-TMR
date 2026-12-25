import heapq, math, pcbnew

PCB_PATH = r'.copperpilot/tmp/staging/high-med-fixes/candidate/OrbitCore-TMR.kicad_pcb'
MM = 1e6
board = pcbnew.LoadBoard(PCB_PATH)

# 1. Remove zero-length crossing stub(s)
to_rm = []
for tr in board.GetTracks():
    if isinstance(tr, pcbnew.PCB_TRACK) and not isinstance(tr, pcbnew.PCB_VIA):
        if tr.GetLength() < 5000:  # < 0.005 mm
            to_rm.append(tr)
for tr in to_rm:
    print(f'Removed zero-len stub: {tr.GetNetname()} ({tr.GetStart().x/MM:.3f},{tr.GetStart().y/MM:.3f})')
    board.Remove(tr)

# 2. A* helper (0.15 mm grid, exact clearance)
bb = board.GetBoardEdgesBoundingBox()
XMIN, YMIN = bb.GetLeft()/MM + 0.8, bb.GetTop()/MM + 0.8
XMAX, YMAX = bb.GetRight()/MM - 0.8, bb.GetBottom()/MM - 0.8
STEP = 0.15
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
        p, s = pad.GetPosition(), pad.GetSize()
        px, py, sx, sy = p.x/MM, p.y/MM, s.x/MM, s.y/MM
        if abs((pad.GetOrientationDegrees() % 180) - 90) < 10: sx, sy = sy, sx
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
    if x < XMIN or x > XMAX or y < YMIN or y > YMAX: return True
    cand = grid_hash[lyr].get((int(math.floor(x/HASH)), int(math.floor(y/HASH))))
    if not cand: return False
    r = VIA_R if is_via else hw
    for nn, _, kind, d in cand:
        if kind == 'v' and is_via:
            vx, vy, vr, odr = d
            if (x-vx)**2 + (y-vy)**2 < (VIA_DRILL/2 + odr + 0.28)**2: return True
        if kind == 'p' and is_via:
            x1, y1, x2, y2, odr = d
            if odr > 0 and (x-(x1+x2)/2)**2 + (y-(y1+y2)/2)**2 < (VIA_DRILL/2 + odr + 0.28)**2: return True
        if nn == net_name: continue
        if kind == 't':
            x1,y1,x2,y2,ohw = d
            if pt_seg_d2(x, y, x1, y1, x2, y2) < (r + ohw + clr)**2: return True
        elif kind == 'v':
            vx,vy,vr,odr = d
            if (x-vx)**2 + (y-vy)**2 < (r + vr + clr)**2: return True
        else:
            x1,y1,x2,y2,odr = d
            cx, cy = max(x1,min(x2,x)), max(y1,min(y2,y))
            if (x-cx)**2 + (y-cy)**2 < (r + clr)**2: return True
    return False

def astar(net_name, sx, sy, s_lyr, tx, ty, t_lyr, hw, clr):
    sg, tg = to_g(sx, sy), to_g(tx, ty)
    for pad_mm in (10.0, 22.0):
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
        while pq and pops < 250000:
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
                    ng = g + 4.0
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
        if pl==cl==nl and abs((cx-px)*(ny-cy)-(cy-py)*(nx-cx)) < 1e-4: continue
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

# Route +3V3 from D4.5 (57.1375, 80.50) to J7.2 (44.54, 85.00) or (59.30, 70.025)
for target in [(44.54, 85.00, 0), (44.54, 85.00, 1), (59.30, 70.025, 0)]:
    p = astar('+3V3', 57.1375, 80.50, 0, target[0], target[1], target[2], 0.125, 0.205)
    if p is not None:
        commit('+3V3', p, 57.1375, 80.50, 0, target[0], target[1], target[2], 0.25)
        print(f'ROUTED +3V3 -> {target}: steps={len(p)}')
        break
else:
    print('FAILED +3V3!')

p = astar('B_ALERT_B_N', 34.325, 33.50, 0, 40.325, 38.50, 0, 0.08, 0.135)
if p is not None:
    commit('B_ALERT_B_N', p, 34.325, 33.50, 0, 40.325, 38.50, 0, 0.16)
    print(f'ROUTED B_ALERT_B_N: steps={len(p)}')
else:
    print('FAILED B_ALERT_B_N!')

pcbnew.SaveBoard(PCB_PATH, board)
print('Saved!')
