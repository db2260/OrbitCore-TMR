import heapq, math, shutil
import pcbnew

CAND = '.copperpilot/tmp/staging/fix-13-stubs/candidate/OrbitCore-TMR.kicad_pcb'
BASE = '.copperpilot/tmp/staging/fix-13-stubs/baseline/OrbitCore-TMR.kicad_pcb'

shutil.copy2(BASE, CAND)
board = pcbnew.LoadBoard(CAND)
MM = pcbnew.FromMM
TO_MM = pcbnew.ToMM
F_CU = board.GetLayerID('F.Cu')
B_CU = board.GetLayerID('B.Cu')

# 1. Remove the blocking FB_3V3A vertical wall in front of U7.5 so SW_3V3A stays short on F.Cu
# Keep (36.016, 21.104)->(39.628, 24.716) and reconnect U7.8 (35.74, 17.25) -> (36.016, 21.104)
removed_fb = []
to_del = []
for t in list(board.GetTracks()):
    if t.GetClass() == 'PCB_TRACK' and t.GetNetname() == 'FB_3V3A' and t.GetLayer() == F_CU:
        s, e = t.GetStart(), t.GetEnd()
        x1, y1, x2, y2 = TO_MM(s.x), TO_MM(s.y), TO_MM(e.x), TO_MM(e.y)
        if max(x1, x2) <= 36.5 and min(y1, y2) >= 17.2 and max(y1, y2) <= 21.15:
            removed_fb.append(((round(x1,3), round(y1,3)), (round(x2,3), round(y2,3))))
            to_del.append(t)
for t in to_del:
    board.Delete(t)
print(f"Removed {len(removed_fb)} blocking FB_3V3A segments around U7.5")

# Build obstacle lists
pads_by_layer = {F_CU: [], B_CU: []}
for fp in board.GetFootprints():
    ref = fp.GetReference()
    for p in fp.Pads():
        net = p.GetNetname()
        bb = p.GetBoundingBox()
        x1, y1 = TO_MM(bb.GetLeft()), TO_MM(bb.GetTop())
        x2, y2 = TO_MM(bb.GetRight()), TO_MM(bb.GetBottom())
        ls = p.GetLayerSet()
        if ls.Contains(F_CU):
            pads_by_layer[F_CU].append((net, x1, y1, x2, y2, ref, p.GetNumber()))
        if ls.Contains(B_CU):
            pads_by_layer[B_CU].append((net, x1, y1, x2, y2, ref, p.GetNumber()))

segs_by_layer = {F_CU: [], B_CU: []}
vias = []
for t in board.GetTracks():
    net = t.GetNetname()
    if t.GetClass() == 'PCB_VIA':
        vp = t.GetPosition()
        vx, vy = TO_MM(vp.x), TO_MM(vp.y)
        vd = TO_MM(t.GetWidth(F_CU))
        vias.append((net, vx, vy, vd / 2.0))
    else:
        lay = t.GetLayer()
        if lay in segs_by_layer:
            s, e = t.GetStart(), t.GetEnd()
            w = TO_MM(t.GetWidth())
            segs_by_layer[lay].append((net, TO_MM(s.x), TO_MM(s.y), TO_MM(e.x), TO_MM(e.y), w / 2.0))

def pt_to_rect_dist(px, py, x1, y1, x2, y2):
    dx = max(x1 - px, 0.0, px - x2)
    dy = max(y1 - py, 0.0, py - y2)
    return math.hypot(dx, dy)

def pt_to_seg_dist(px, py, x1, y1, x2, y2):
    vx, vy = x2 - x1, y2 - y1
    l2 = vx * vx + vy * vy
    if l2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * vx + (py - y1) * vy) / l2))
    return math.hypot(px - (x1 + t * vx), py - (y1 + t * vy))

def is_clear(x, y, net, r_copper, clr, local_pads, local_segs, local_vias, is_via=False):
    if x < 1.0 or x > 95.0 or y < 1.0 or y > 89.0:
        return False
    need = r_copper + clr
    for (onet, x1, y1, x2, y2, _, _) in local_pads:
        if onet != net:
            if pt_to_rect_dist(x, y, x1, y1, x2, y2) < need:
                return False
    for (onet, x1, y1, x2, y2, hw) in local_segs:
        if onet != net:
            if pt_to_seg_dist(x, y, x1, y1, x2, y2) < need + hw:
                return False
    for (onet, vx, vy, vr) in local_vias:
        if onet != net:
            # extra hole-to-hole margin if placing a via
            min_d = need + vr
            if is_via:
                min_d = max(min_d, 0.55)  # 0.25 drill + 0.25 hole-to-hole + safety
            if math.hypot(x - vx, y - vy) < min_d:
                return False
        elif is_via:
            # don't stack a new via on top of an existing same-net via
            if 0.01 < math.hypot(x - vx, y - vy) < 0.55:
                return False
    return True

def filter_local(layer, minx, miny, maxx, maxy, pad=1.0):
    minx -= pad; miny -= pad; maxx += pad; maxy += pad
    lp = [p for p in pads_by_layer[layer] if not (p[3] < minx or p[1] > maxx or p[4] < miny or p[2] > maxy)]
    ls = [s for s in segs_by_layer[layer] if not (max(s[1], s[3]) + s[5] < minx or min(s[1], s[3]) - s[5] > maxx or max(s[2], s[4]) + s[5] < miny or min(s[2], s[4]) - s[5] > maxy)]
    lv = [v for v in vias if minx - v[3] <= v[1] <= maxx + v[3] and miny - v[3] <= v[2] <= maxy + v[3]]
    return lp, ls, lv

def astar(net, start, goal, allowed_layers, width_mm, clr_mm, grid=0.1, pad_margin=3.5, via_cost=6.0, via_diam=0.5, via_drill=0.25, goal_on_any=False, start_is_via=False):
    sx, sy = start
    gx, gy = goal
    minx, maxx = min(sx, gx) - pad_margin, max(sx, gx) + pad_margin
    miny, maxy = min(sy, gy) - pad_margin, max(sy, gy) + pad_margin
    r = width_mm / 2.0
    vr = via_diam / 2.0

    loc = {lay: filter_local(lay, minx, miny, maxx, maxy, pad=1.0) for lay in allowed_layers}

    def to_cell(x, y):
        return (round((x - minx) / grid), round((y - miny) / grid))
    def to_xy(ix, iy):
        return (minx + ix * grid, miny + iy * grid)

    sc = to_cell(sx, sy)
    gc = to_cell(gx, gy)
    start_states = [(allowed_layers[0], sc[0], sc[1])]
    if start_is_via and len(allowed_layers) > 1:
        start_states.append((allowed_layers[1], sc[0], sc[1]))

    goal_states = {(allowed_layers[0], gc[0], gc[1])}
    if goal_on_any and len(allowed_layers) > 1:
        goal_states.add((allowed_layers[1], gc[0], gc[1]))

    clear_cache = {}
    def node_ok(lay, ix, iy):
        key = (lay, ix, iy)
        if key not in clear_cache:
            x, y = to_xy(ix, iy)
            if x < minx or x > maxx or y < miny or y > maxy:
                clear_cache[key] = False
            else:
                lp, ls, lv = loc[lay]
                clear_cache[key] = is_clear(x, y, net, r, clr_mm, lp, ls, lv, is_via=False)
        return clear_cache[key]

    def via_ok(ix, iy):
        x, y = to_xy(ix, iy)
        if x < minx or x > maxx or y < miny or y > maxy:
            return False
        for lay in allowed_layers:
            lp, ls, lv = loc[lay]
            if not is_clear(x, y, net, vr, max(clr_mm, 0.16), lp, ls, lv, is_via=True):
                return False
        return True

    for st_s in start_states:
        clear_cache[st_s] = True
    for g_s in goal_states:
        clear_cache[g_s] = True

    moves = [(1,0,1.0),(-1,0,1.0),(0,1,1.0),(0,-1,1.0),(1,1,1.414),(-1,1,1.414),(1,-1,1.414),(-1,-1,1.414)]
    open_q = []
    g_score = {}
    came_from = {}
    for st_s in start_states:
        g_score[st_s] = 0.0
        heapq.heappush(open_q, (0.0, st_s))

    max_iters = 150000
    iters = 0
    while open_q and iters < max_iters:
        iters += 1
        _, cur = heapq.heappop(open_q)
        if cur in goal_states:
            path = [cur]
            while cur in came_from:
                cur = came_from[cur]
                path.append(cur)
            path.reverse()
            pts = []
            for idx, (lay, ix, iy) in enumerate(path):
                if idx == 0:
                    pts.append((lay, sx, sy))
                elif idx == len(path) - 1:
                    pts.append((lay, gx, gy))
                else:
                    pts.append((lay, *to_xy(ix, iy)))
            simp = [pts[0]]
            for p in pts[1:]:
                if len(simp) >= 2 and p[0] == simp[-1][0] == simp[-2][0]:
                    ax, ay = simp[-1][1] - simp[-2][1], simp[-1][2] - simp[-2][2]
                    bx, by = p[1] - simp[-1][1], p[2] - simp[-1][2]
                    if abs(ax * by - ay * bx) < 1e-6:
                        simp[-1] = p
                        continue
                simp.append(p)
            return simp, iters

        lay, ix, iy = cur
        cg = g_score[cur]
        for dx, dy, cost in moves:
            nx, ny = ix + dx, iy + dy
            nxt = (lay, nx, ny)
            if not node_ok(lay, nx, ny):
                continue
            ng = cg + cost * grid
            if ng < g_score.get(nxt, 1e18):
                g_score[nxt] = ng
                came_from[nxt] = cur
                h = math.hypot((gc[0] - nx) * grid, (gc[1] - ny) * grid)
                bpen = 0.05 if lay == B_CU else 0.0
                heapq.heappush(open_q, (ng + h + bpen, nxt))

        if len(allowed_layers) > 1:
            other = allowed_layers[1] if lay == allowed_layers[0] else allowed_layers[0]
            nxt = (other, ix, iy)
            if (ix, iy) != sc and (ix, iy) != gc and via_ok(ix, iy):
                ng = cg + via_cost * grid
                if ng < g_score.get(nxt, 1e18):
                    g_score[nxt] = ng
                    came_from[nxt] = cur
                    h = math.hypot((gc[0] - ix) * grid, (gc[1] - iy) * grid)
                    heapq.heappush(open_q, (ng + h, nxt))
    return None, iters

def add_route(net_name, simp, width_mm, via_diam=0.5, via_drill=0.25):
    net = board.FindNet(net_name)
    ns, nv = 0, 0
    for i in range(len(simp) - 1):
        l1, x1, y1 = simp[i]
        l2, x2, y2 = simp[i + 1]
        if l1 == l2:
            if math.hypot(x2 - x1, y2 - y1) < 1e-4:
                continue
            tr = pcbnew.PCB_TRACK(board)
            tr.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1)))
            tr.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
            tr.SetWidth(MM(width_mm))
            tr.SetLayer(l1)
            tr.SetNet(net)
            board.Add(tr)
            segs_by_layer[l1].append((net_name, x1, y1, x2, y2, width_mm / 2.0))
            ns += 1
        else:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(MM(x1), MM(y1)))
            v.SetWidth(MM(via_diam))
            v.SetDrill(MM(via_drill))
            v.SetLayerPair(F_CU, B_CU)
            v.SetNet(net)
            board.Add(v)
            vias.append((net_name, x1, y1, via_diam / 2.0))
            nv += 1
    return ns, nv

# (label, net, start, goal, layers, width_mm, clr_mm, grid, margin, goal_on_any, start_is_via)
TASKS = [
    ("SW_5B U11.5->trk",   "SW_5B",   (68.74, 8.25),   (68.6697, 8.8947), [F_CU],       0.15, 0.13, 0.05, 1.5, False, False),
    ("SW_5A U5.5->C11.2",  "SW_5A",   (35.74, 8.25),   (36.825, 10.05),   [F_CU],       0.15, 0.13, 0.05, 2.0, False, False),
    ("SW_3V3A U7.5->trk",  "SW_3V3A", (35.74, 18.75),  (37.8983, 18.5),   [F_CU],       0.15, 0.13, 0.05, 2.0, False, False),
    ("FB_3V3A U7.8->trk",  "FB_3V3A", (35.74, 17.25),  (36.016, 21.104),  [F_CU, B_CU], 0.15, 0.15, 0.08, 3.0, False, False),
    ("SW_3V3B U13.5->C31", "SW_3V3B", (68.74, 18.75),  (69.825, 20.72),   [F_CU],       0.15, 0.13, 0.05, 2.0, False, False),
    ("SW_3V3B C31.2->L4",  "SW_3V3B", (69.825, 20.72), (72.425, 18.5),    [F_CU],       0.30, 0.20, 0.10, 2.5, False, False),
    ("FB_5A U5.8->trk",    "FB_5A",   (35.74, 6.75),   (36.204, 11.3027), [F_CU, B_CU], 0.15, 0.15, 0.08, 3.0, False, False),
    ("VMCU_B U24.11->trk", "VMCU_B",  (40.325, 42.5),  (40.325, 40.0),    [F_CU, B_CU], 0.20, 0.151, 0.05, 3.5, False, False),
    ("VMCU_A U18.11->trk", "VMCU_A",  (9.825, 42.5),   (7.73, 41.575),    [F_CU, B_CU], 0.20, 0.151, 0.05, 3.5, False, False),
    ("VMCU_A C51.1->via",  "VMCU_A",  (2.835, 47.96),  (5.536, 45.951),   [F_CU, B_CU], 0.20, 0.151, 0.10, 3.5, True,  False),
    ("+3V3 U4.6->U4.2",    "+3V3",    (59.65, 17.0),   (55.35, 15.5),     [F_CU, B_CU], 0.15, 0.205, 0.10, 4.0, False, False),
    ("+3V3 U4.2->via",     "+3V3",    (55.35, 15.5),   (49.368, 17.32),   [F_CU, B_CU], 0.15, 0.205, 0.10, 4.0, True,  False),
    ("+3V3 C105.1->trk",   "+3V3",    (53.135, 33.73), (59.0877, 35.9827),[F_CU, B_CU], 0.18, 0.205, 0.10, 6.0, False, False),
    ("+3V3 U2.6->via",     "+3V3",    (26.65, 17.0),   (34.977, 30.05),   [F_CU, B_CU], 0.15, 0.205, 0.15, 5.0, True,  False),
]

ok = 0
for label, net, st, go, lays, w, clr, grid, margin, go_any, st_via in TASKS:
    simp, iters = astar(net, st, go, lays, w, clr, grid=grid, pad_margin=margin, goal_on_any=go_any, start_is_via=st_via)
    if simp is None:
        print(f"FAIL  {label} ({iters} iters)")
    else:
        ns, nv = add_route(net, simp, w)
        lay_used = sorted(set(board.GetLayerName(p[0]) for p in simp))
        print(f"OK    {label}: {ns} segs, {nv} vias, layers={lay_used}, iters={iters}")
        ok += 1

print(f"\nRouted {ok}/{len(TASKS)} tasks.")
board.Save(CAND)
print("Saved candidate:", CAND)
