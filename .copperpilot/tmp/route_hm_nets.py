import heapq, math, json, pcbnew

PCB_PATH = r'.copperpilot/tmp/staging/high-med-fixes/candidate/OrbitCore-TMR.kicad_pcb'
DRC_PATH = r'.copperpilot/tmp/drc-fresh-base.json'
MM = 1e6

board = pcbnew.LoadBoard(PCB_PATH)
bb = board.GetBoardEdgesBoundingBox()
XMIN, YMIN = bb.GetLeft()/MM + 0.8, bb.GetTop()/MM + 0.8
XMAX, YMAX = bb.GetRight()/MM - 0.8, bb.GetBottom()/MM - 0.8

# Read unconnected pairs from DRC JSON
drc = json.load(open(DRC_PATH, encoding='utf-8'))
unconn = drc.get('unconnected_items', [])
print(f'Loaded {len(unconn)} unconnected items from DRC')

# Grid parameters: 0.25 mm resolution covers 96x90mm -> 384 x 360 x 2 layers
STEP = 0.25
NX = int((XMAX - XMIN) / STEP) + 1
NY = int((YMAX - YMIN) / STEP) + 1

def to_g(x, y):
    return (int(round((x - XMIN) / STEP)), int(round((y - YMIN) / STEP)))

def to_w(gx, gy):
    return (XMIN + gx * STEP, YMIN + gy * STEP)

# Net clearance helper
def get_clr(net_name):
    # Slightly conservative so DRC always passes cleanly (Power_High needs 0.20mm)
    if net_name in ('GND', '+3V3', '+5V', '+1V8', 'VMCU_A', 'VMCU_B', 'VMCU_C'):
        return 0.24
    return 0.20

VIA_D = 0.50
VIA_DRILL = 0.25
VIA_R = VIA_D / 2.0
TRACK_W = 0.20
PWR_W = 0.25

# Build per-layer list of copper items for fast exact checks
# Each item: (net_name, layer, kind, data)
# Tracks: ('t', x1, y1, x2, y2, hw)
# Vias:   ('v', x, y, r, drill_r)
# Pads:   ('p', x1, y1, x2, y2, is_pth, drill_r)
items = []
for fp in board.GetFootprints():
    for pad in fp.Pads():
        nn = pad.GetNetname()
        p = pad.GetPosition()
        s = pad.GetSize()
        ang = pad.GetOrientationDegrees()
        px, py = p.x/MM, p.y/MM
        sx, sy = s.x/MM, s.y/MM
        if abs((ang % 180) - 90) < 10:
            sx, sy = sy, sx
        is_pth = pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
        dr = pad.GetDrillSize().x/MM/2.0 if is_pth else 0.0
        if is_pth:
            items.append((nn, 0, 'p', (px - sx/2, py - sy/2, px + sx/2, py + sy/2, dr)))
            items.append((nn, 1, 'p', (px - sx/2, py - sy/2, px + sx/2, py + sy/2, dr)))
        else:
            lyr = 0 if pad.IsOnLayer(pcbnew.F_Cu) else 1
            items.append((nn, lyr, 'p', (px - sx/2, py - sy/2, px + sx/2, py + sy/2, 0.0)))

for tr in board.GetTracks():
    nn = tr.GetNetname()
    if isinstance(tr, pcbnew.PCB_VIA):
        vp = tr.GetPosition()
        vr = tr.GetWidth(pcbnew.F_Cu)/MM/2.0
        dr = tr.GetDrillValue()/MM/2.0
        items.append((nn, 0, 'v', (vp.x/MM, vp.y/MM, vr, dr)))
        items.append((nn, 1, 'v', (vp.x/MM, vp.y/MM, vr, dr)))
    elif isinstance(tr, pcbnew.PCB_TRACK):
        l = tr.GetLayer()
        if l not in (pcbnew.F_Cu, pcbnew.B_Cu):
            continue
        lyr = 0 if l == pcbnew.F_Cu else 1
        s, e = tr.GetStart(), tr.GetEnd()
        items.append((nn, lyr, 't', (s.x/MM, s.y/MM, e.x/MM, e.y/MM, tr.GetWidth()/MM/2.0)))

# Also capture In2.Cu zone bounding boxes (to warn/avoid dropping wrong-net vias through In2.Cu islands if needed — actually KiCad auto-clears same-board antipads when refilling zones, so only skip In2.Cu clearance conflicts!)
def point_seg_dist2(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return (px - x1)**2 + (py - y1)**2
    t = max(0.0, min(1.0, ((px - x1)*dx + (py - y1)*dy) / (dx*dx + dy*dy)))
    cx, cy = x1 + t*dx, y1 + t*dy
    return (px - cx)**2 + (py - cy)**2

def seg_min_dist(ax1, ay1, ax2, ay2, bx1, by1, bx2, by2):
    # Check intersection
    def ccw(px, py, qx, qy, rx, ry):
        return (ry - py) * (qx - px) > (qy - py) * (rx - px)
    if (ccw(ax1,ay1,bx1,by1,bx2,by2) != ccw(ax2,ay2,bx1,by1,bx2,by2)) and (ccw(ax1,ay1,ax2,ay2,bx1,by1) != ccw(ax1,ay1,ax2,ay2,bx2,by2)):
        return 0.0
    return math.sqrt(min(
        point_seg_dist2(ax1,ay1,bx1,by1,bx2,by2),
        point_seg_dist2(ax2,ay2,bx1,by1,bx2,by2),
        point_seg_dist2(bx1,by1,ax1,ay1,ax2,ay2),
        point_seg_dist2(bx2,by2,ax1,ay1,ax2,ay2),
    ))

# Build coarse 1mm spatial hash of obstacles per layer for fast A*
HASH = 1.0
grid_hash = [{}, {}]
def hkey(x, y):
    return (int(math.floor(x / HASH)), int(math.floor(y / HASH)))

def register_item(item):
    nn, lyr, kind, d = item
    if kind == 't':
        x1, y1, x2, y2, hw = d
        minx, maxx = min(x1, x2) - hw - 0.35, max(x1, x2) + hw + 0.35
        miny, maxy = min(y1, y2) - hw - 0.35, max(y1, y2) + hw + 0.35
    elif kind == 'v':
        vx, vy, vr, dr = d
        minx, maxx = vx - vr - 0.45, vx + vr + 0.45
        miny, maxy = vy - vr - 0.45, vy + vr + 0.45
    else:
        x1, y1, x2, y2, dr = d
        minx, maxx = x1 - 0.45, x2 + 0.45
        miny, maxy = y1 - 0.45, y2 + 0.45
    for hx in range(int(math.floor(minx/HASH)), int(math.floor(maxx/HASH)) + 1):
        for hy in range(int(math.floor(miny/HASH)), int(math.floor(maxy/HASH)) + 1):
            grid_hash[lyr].setdefault((hx, hy), []).append(item)

for it in items:
    register_item(it)

# Precompute a boolean occupancy grid cache for a given net? Even simpler: lazy memoized cell check!
def cell_blocked(gx, gy, lyr, net_name, hw, clr, is_via=False):
    x, y = to_w(gx, gy)
    if x < XMIN or x > XMAX or y < YMIN or y > YMAX:
        return True
    hx, hy = hkey(x, y)
    cand = grid_hash[lyr].get((hx, hy))
    if not cand:
        return False
    r = VIA_R if is_via else hw
    for nn, _, kind, d in cand:
        if nn == net_name:
            continue
        if kind == 't':
            x1, y1, x2, y2, ohw = d
            req = r + ohw + clr
            if point_seg_dist2(x, y, x1, y1, x2, y2) < req * req:
                return True
        elif kind == 'v':
            vx, vy, vr, odr = d
            req = r + vr + clr
            if is_via:
                req = max(req, VIA_DRILL/2 + odr + 0.34)
            if (x - vx)**2 + (y - vy)**2 < req * req:
                return True
        else:  # pad
            x1, y1, x2, y2, odr = d
            cx = max(x1, min(x2, x))
            cy = max(y1, min(y2, y))
            req = r + clr
            if (x - cx)**2 + (y - cy)**2 < req * req:
                return True
            if is_via and odr > 0:
                if (x - (x1+x2)/2)**2 + (y - (y1+y2)/2)**2 < (VIA_DRILL/2 + odr + 0.34)**2:
                    return True
    return False

def astar_route(net_name, sx, sy, s_lyr, tx, ty, t_lyr, hw):
    clr = get_clr(net_name)
    sg = to_g(sx, sy)
    tg = to_g(tx, ty)
    # Use a tight window around start/target first, expand if needed
    for pad_mm in (6.0, 14.0, 30.0):
        bx1 = max(0, int((min(sx, tx) - pad_mm - XMIN) / STEP))
        bx2 = min(NX - 1, int((max(sx, tx) + pad_mm - XMIN) / STEP))
        by1 = max(0, int((min(sy, ty) - pad_mm - YMIN) / STEP))
        by2 = min(NY - 1, int((max(sy, ty) + pad_mm - YMIN) / STEP))
        blocked_cache = {}
        def is_b(gx, gy, lyr, via=False):
            if gx < bx1 or gx > bx2 or gy < by1 or gy > by2:
                return True
            # Always allow exact start/goal cells
            if (gx == sg[0] and gy == sg[1] and lyr == s_lyr) or (gx == tg[0] and gy == tg[1] and lyr == t_lyr):
                return False
            k = (gx, gy, lyr, via)
            if k not in blocked_cache:
                blocked_cache[k] = cell_blocked(gx, gy, lyr, net_name, hw, clr, via)
            return blocked_cache[k]

        pq = []
        dist = {(sg[0], sg[1], s_lyr): 0.0}
        prev = {}
        def h(gx, gy, lyr):
            return math.hypot(gx - tg[0], gy - tg[1]) + (3.0 if lyr != t_lyr else 0.0)
        heapq.heappush(pq, (h(sg[0], sg[1], s_lyr), 0.0, sg[0], sg[1], s_lyr))
        found = None
        pops = 0
        MAX_POPS = 120000
        dirs = [(1,0,1.0),(-1,0,1.0),(0,1,1.0),(0,-1,1.0),(1,1,1.414),(-1,1,1.414),(1,-1,1.414),(-1,-1,1.414)]
        while pq and pops < MAX_POPS:
            _, g, gx, gy, lyr = heapq.heappop(pq)
            pops += 1
            if gx == tg[0] and gy == tg[1] and lyr == t_lyr:
                found = (gx, gy, lyr)
                break
            if g > dist.get((gx, gy, lyr), 1e18):
                continue
            for dx, dy, cost in dirs:
                nx, ny = gx + dx, gy + dy
                if is_b(nx, ny, lyr, False):
                    continue
                ng = g + cost + (0.2 if lyr == 1 else 0.0)
                key = (nx, ny, lyr)
                if ng < dist.get(key, 1e18):
                    dist[key] = ng
                    prev[key] = (gx, gy, lyr)
                    heapq.heappush(pq, (ng + h(nx, ny, lyr), ng, nx, ny, lyr))
            # Layer change via (avoid start/end pad centers)
            if (gx, gy) != sg and (gx, gy) != tg:
                nl = 1 - lyr
                if not is_b(gx, gy, lyr, True) and not is_b(gx, gy, nl, True):
                    ng = g + 6.0
                    key = (gx, gy, nl)
                    if ng < dist.get(key, 1e18):
                        dist[key] = ng
                        prev[key] = (gx, gy, lyr)
                        heapq.heappush(pq, (ng + h(gx, gy, nl), ng, gx, gy, nl))
        if found is not None:
            path = []
            cur = found
            while cur in prev:
                path.append(cur)
                cur = prev[cur]
            path.append(cur)
            path.reverse()
            return path
    return None

def add_seg(net_name, lyr, x1, y1, x2, y2, w):
    if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
        return
    tr = pcbnew.PCB_TRACK(board)
    tr.SetLayer(pcbnew.F_Cu if lyr == 0 else pcbnew.B_Cu)
    tr.SetWidth(int(w * MM))
    tr.SetNet(board.FindNet(net_name))
    tr.SetStart(pcbnew.VECTOR2I(int(round(x1 * MM)), int(round(y1 * MM))))
    tr.SetEnd(pcbnew.VECTOR2I(int(round(x2 * MM)), int(round(y2 * MM))))
    board.Add(tr)
    register_item((net_name, lyr, 't', (x1, y1, x2, y2, w/2.0)))

def add_via(net_name, x, y):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM))))
    v.SetWidth(int(VIA_D * MM))
    v.SetDrill(int(VIA_DRILL * MM))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNet(board.FindNet(net_name))
    board.Add(v)
    register_item((net_name, 0, 'v', (x, y, VIA_R, VIA_DRILL/2.0)))
    register_item((net_name, 1, 'v', (x, y, VIA_R, VIA_DRILL/2.0)))

def commit_path(net_name, path, sx, sy, s_lyr, tx, ty, t_lyr, w):
    # Simplify collinear points, keeping exact start/end endpoints
    pts = [(sx, sy, s_lyr)]
    for gx, gy, lyr in path[1:-1]:
        wx, wy = to_w(gx, gy)
        pts.append((wx, wy, lyr))
    pts.append((tx, ty, t_lyr))

    # Merge collinear consecutive segments on same layer
    merged = [pts[0]]
    for i in range(1, len(pts) - 1):
        px, py, pl = merged[-1]
        cx, cy, cl = pts[i]
        nx, ny, nl = pts[i + 1]
        if pl == cl == nl:
            dx1, dy1 = cx - px, cy - py
            dx2, dy2 = nx - cx, ny - cy
            if abs(dx1 * dy2 - dy1 * dx2) < 1e-4:
                continue
        merged.append((cx, cy, cl))
    merged.append(pts[-1])

    for i in range(len(merged) - 1):
        x1, y1, l1 = merged[i]
        x2, y2, l2 = merged[i + 1]
        if l1 != l2:
            add_via(net_name, x1, y1)
        else:
            add_seg(net_name, l1, x1, y1, x2, y2, w)

# Helper to find layer of an unconnected DRC item description
def infer_layer(desc):
    if 'B.Cu' in desc and 'F.Cu' not in desc:
        return 1
    return 0

def get_net(u):
    # Parse net name from first item description [...]
    d = u['items'][0]['description']
    if '[' in d and ']' in d:
        return d.split('[', 1)[1].split(']', 1)[0]
    return ''

# Route short items first, then longer ones
def item_dist(u):
    a, b = u['items'][0]['pos'], u['items'][1]['pos']
    return math.hypot(a['x'] - b['x'], a['y'] - b['y'])

unconn_sorted = sorted(unconn, key=item_dist)
routed, failed = 0, []

for idx, u in enumerate(unconn_sorted):
    it0, it1 = u['items'][0], u['items'][1]
    nn = get_net(u)
    if not nn:
        failed.append((idx, nn, 'no net'))
        continue
    p0, p1 = it0['pos'], it1['pos']
    l0, l1 = infer_layer(it0['description']), infer_layer(it1['description'])
    w = PWR_W if nn in ('GND', '+3V3', '+5V', '+1V8', 'VMCU_A', 'VMCU_B', 'VMCU_C') else TRACK_W
    # For GND items, try direct short stub to nearest legal GND via first (since In1.Cu is solid GND)!
    path = astar_route(nn, p0['x'], p0['y'], l0, p1['x'], p1['y'], l1, w/2.0)
    if path is not None:
        commit_path(nn, path, p0['x'], p0['y'], l0, p1['x'], p1['y'], l1, w)
        routed += 1
        print(f'  [{routed:2d}/{len(unconn_sorted)}] ROUTED {nn:14s} ({p0["x"]:5.2f},{p0["y"]:5.2f},L{l0}) -> ({p1["x"]:5.2f},{p1["y"]:5.2f},L{l1}) steps={len(path)}')
    else:
        failed.append((nn, (p0['x'], p0['y'], l0), (p1['x'], p1['y'], l1)))
        print(f'  [FAIL] {nn:14s} ({p0["x"]:5.2f},{p0["y"]:5.2f},L{l0}) -> ({p1["x"]:5.2f},{p1["y"]:5.2f},L{l1})')

pcbnew.SaveBoard(PCB_PATH, board)
print(f'\nDone! Routed {routed}/{len(unconn_sorted)}, failed={len(failed)}')
if failed:
    for f in failed:
        print('  FAILED:', f)
