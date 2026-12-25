import math, pcbnew

PCB_PATH = r'.copperpilot/tmp/staging/high-med-fixes/candidate/OrbitCore-TMR.kicad_pcb'
MM = 1e6
board = pcbnew.LoadBoard(PCB_PATH)
bb = board.GetBoardEdgesBoundingBox()
fps = {fp.GetReference(): fp for fp in board.GetFootprints()}

# 1. Remove old VMCU_x -> VDDA/VREF+ via stubs on U18/U24/U30 (now A_VDDA/B_VDDA/C_VDDA)
bad_vias = [
    (11.129, 47.349), (11.470, 46.550),  # A_VDDA
    (41.629, 47.349), (42.575, 47.500),  # B_VDDA
    (72.129, 47.349), (73.075, 47.500),  # C_VDDA
]
to_remove = []
for tr in board.GetTracks():
    if isinstance(tr, pcbnew.PCB_VIA):
        vp = tr.GetPosition()
        vx, vy = vp.x/MM, vp.y/MM
        for bx, by in bad_vias:
            if abs(vx - bx) < 0.05 and abs(vy - by) < 0.05:
                to_remove.append(tr)
                break
    elif isinstance(tr, pcbnew.PCB_TRACK):
        nn = tr.GetNetname()
        if nn in ('A_VDDA', 'B_VDDA', 'C_VDDA'):
            to_remove.append(tr)
        else:
            s, e = tr.GetStart(), tr.GetEnd()
            for bx, by in bad_vias:
                if (abs(s.x/MM - bx) < 0.05 and abs(s.y/MM - by) < 0.05) or (abs(e.x/MM - bx) < 0.05 and abs(e.y/MM - by) < 0.05):
                    to_remove.append(tr)
                    break

seen = set()
for item in to_remove:
    uid = item.m_Uuid.AsString()
    if uid in seen:
        continue
    seen.add(uid)
    print(f'  Removed old VDDA stub: {type(item).__name__} net="{item.GetNetname()}"')
    board.Remove(item)

# 2. Match Datasheet field on D2-D5 to eliminate parity warnings
ds_map = {
    'D2': 'https://www.onsemi.com/pub_link/Collateral/NUP2105L-D.PDF',
    'D3': 'https://www.onsemi.com/pub_link/Collateral/NUP2105L-D.PDF',
    'D4': 'http://www.onsemi.com/pub/Collateral/SRV05-4-D.PDF',
    'D5': 'http://www.onsemi.com/pub/Collateral/SRV05-4-D.PDF',
}
for ref, ds in ds_map.items():
    if ref in fps:
        fps[ref].SetField('Datasheet', ds)

# 3. Build obstacle index for F.Cu (courtyards + tracks + vias + pads)
new_refs = ['R67','R68','R69','R70','R71','R72','R73','FB1','FB2','FB3','C108','C109','C110','C111','C112','C113','D2','D3','D7','D8','D4','D5','D6']
new_set = set(new_refs)

def fp_crt(fp):
    r = fp.GetCourtyard(pcbnew.F_Cu)
    if not r.IsEmpty():
        b = r.BBox()
        return (b.GetLeft()/MM, b.GetTop()/MM, b.GetRight()/MM, b.GetBottom()/MM)
    b = fp.GetBoundingBox(False, False)
    return (b.GetLeft()/MM, b.GetTop()/MM, b.GetRight()/MM, b.GetBottom()/MM)

crt_obs = [fp_crt(fp) for ref, fp in fps.items() if ref not in new_set]
# Collect F.Cu segments as (x1, y1, x2, y2, half_w) and all vias as (x, y, r)
f_segs = []
vias = []
for tr in board.GetTracks():
    if isinstance(tr, pcbnew.PCB_VIA):
        vp = tr.GetPosition()
        vias.append((vp.x/MM, vp.y/MM, tr.GetWidth(pcbnew.F_Cu)/MM/2.0))
    elif isinstance(tr, pcbnew.PCB_TRACK) and tr.GetLayer() == pcbnew.F_Cu:
        s, e = tr.GetStart(), tr.GetEnd()
        f_segs.append((s.x/MM, s.y/MM, e.x/MM, e.y/MM, tr.GetWidth()/MM/2.0))

def seg_hits_rect(x1, y1, x2, y2, rx1, ry1, rx2, ry2):
    # Quick bbox reject
    if max(x1, x2) < rx1 or min(x1, x2) > rx2 or max(y1, y2) < ry1 or min(y1, y2) > ry2:
        return False
    # Sample points along segment
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    steps = max(2, int(L / 0.2) + 1)
    for k in range(steps + 1):
        t = k / steps
        px, py = x1 + t * dx, y1 + t * dy
        if rx1 <= px <= rx2 and ry1 <= py <= ry2:
            return True
    return False

def is_clean(x, y, w, h, crt_pad=0.25, cu_pad=0.35):
    # Courtyard check
    cx1, cy1, cx2, cy2 = x - w/2 - crt_pad, y - h/2 - crt_pad, x + w/2 + crt_pad, y + h/2 + crt_pad
    if cx1 < bb.GetLeft()/MM + 0.8 or cx2 > bb.GetRight()/MM - 0.8 or cy1 < bb.GetTop()/MM + 0.8 or cy2 > bb.GetBottom()/MM - 0.8:
        return False
    for bx1, by1, bx2, by2 in crt_obs:
        if cx1 < bx2 and cx2 > bx1 and cy1 < by2 and cy2 > by1:
            return False
    # Copper check on F.Cu (tracks + vias) inside pad/body box + cu_pad
    px1, py1, px2, py2 = x - w/2 - cu_pad, y - h/2 - cu_pad, x + w/2 + cu_pad, y + h/2 + cu_pad
    for vx, vy, vr in vias:
        if px1 - vr <= vx <= px2 + vr and py1 - vr <= vy <= py2 + vr:
            return False
    for sx1, sy1, sx2, sy2, hw in f_segs:
        if seg_hits_rect(sx1, sy1, sx2, sy2, px1 - hw, py1 - hw, px2 + hw, py2 + hw):
            return False
    return True

def find_clean(fp, tx, ty, max_r=22.0, step=0.5):
    best = None
    best_score = 1e9
    for rot in (0.0, 90.0):
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(pcbnew.VECTOR2I(0, 0))
        c = fp_crt(fp)
        w, h = c[2] - c[0], c[3] - c[1]
        n = int(max_r / step)
        for ix in range(-n, n + 1):
            x = round(tx + ix * step, 2)
            dx2 = (x - tx) ** 2
            if dx2 >= best_score:
                continue
            for iy in range(-n, n + 1):
                y = round(ty + iy * step, 2)
                d2 = dx2 + (y - ty) ** 2
                if d2 >= best_score:
                    continue
                if is_clean(x, y, w, h):
                    best_score = d2
                    best = (x, y, rot, w, h)
    if best is None:
        raise RuntimeError(f'No copper-free F.Cu slot for {fp.GetReference()} near ({tx},{ty})')
    return best

targets = [
    ('R67', 28.0, 28.8),
    ('R68', 59.5, 28.8),
    ('R69', 89.0, 28.8),
    ('R70', 22.0, 18.5),
    ('R71', 55.0, 18.5),
    ('R72',  7.0, 38.5),
    ('R73', 37.5, 38.5),
    ('FB1',  6.5, 47.0),
    ('C108', 6.5, 49.0),
    ('C109', 6.5, 51.0),
    ('FB2', 37.0, 47.0),
    ('C110',37.0, 49.0),
    ('C111',37.0, 51.0),
    ('FB3', 67.5, 47.0),
    ('C112',67.5, 49.0),
    ('C113',67.5, 51.0),
    ('D2',  15.0, 80.5),
    ('D3',  26.0, 80.5),
    ('D7',  42.0, 80.5),
    ('D8',  47.0, 80.5),
    ('D4',  56.0, 80.5),
    ('D5',  63.5, 80.5),
    ('D6',  78.0, 80.5),
]

print('\n=== Re-placing 23 parts on copper-free F.Cu spots ===')
for ref, tx, ty in targets:
    fp = fps[ref]
    x, y, rot, w, h = find_clean(fp, tx, ty)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(int(x*MM), int(y*MM)))
    crt_obs.append(fp_crt(fp))
    d = math.hypot(x - tx, y - ty)
    print(f'  {ref:4s} -> ({x:5.2f}, {y:5.2f}) rot={rot:4.0f} dist={d:4.2f} mm')

pcbnew.SaveBoard(PCB_PATH, board)
print('\nSaved updated candidate PCB!')
