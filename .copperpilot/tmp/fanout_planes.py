import pcbnew
import math

PCB_PATH = '.copperpilot/tmp/staging/orbitcore-pcb-01/candidate/OrbitCore-TMR.kicad_pcb'
b = pcbnew.LoadBoard(PCB_PATH)

def mm(v):
    return int(round(v * 1e6))

# Tracks already clean before fanout
pass

def in_in2_zone(net, x, y):
    if net == 'GND':
        return 1.0 <= x <= 95.0 and 1.0 <= y <= 89.0
    if net == 'VMCU_A':
        return 5.4 <= x <= 29.6 and 26.4 <= y <= 61.6
    if net == 'VMCU_B':
        return 35.9 <= x <= 60.1 and 26.4 <= y <= 61.6
    if net == 'VMCU_C':
        return 66.4 <= x <= 90.6 and 26.4 <= y <= 61.6
    if net == 'VP_A':
        return 18.4 <= x <= 45.6 and 5.4 <= y <= 22.6
    if net == 'VP_B':
        return 50.4 <= x <= 77.6 and 5.4 <= y <= 22.6
    if net == '+3V3':
        if (4.5 <= x <= 30.5 and 25.5 <= y <= 62.5): return False
        if (35.0 <= x <= 61.0 and 25.5 <= y <= 62.5): return False
        if (65.5 <= x <= 91.5 and 25.5 <= y <= 62.5): return False
        if (17.5 <= x <= 46.5 and 4.5 <= y <= 23.5): return False
        if (49.5 <= x <= 78.5 and 4.5 <= y <= 23.5): return False
        return 1.0 <= x <= 95.0 and 1.0 <= y <= 89.0
    return False

TARGET_NETS = {'GND', '+3V3', 'VMCU_A', 'VMCU_B', 'VMCU_C', 'VP_A', 'VP_B'}

pad_obs = []
for fp in b.GetFootprints():
    ref = fp.GetReference()
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        pad_obs.append((
            bb.GetLeft()/1e6, bb.GetTop()/1e6,
            bb.GetRight()/1e6, bb.GetBottom()/1e6,
            p.GetNetname(),
            p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH,
            ref, p.GetNumber()
        ))

via_pos = []
VIA_DIA = 0.55
VIA_DRILL = 0.30
VIA_R = VIA_DIA / 2.0
CLR = 0.22

def via_clear(vx, vy, net, src_ref, src_num):
    if vx < 1.1 or vx > 94.9 or vy < 1.1 or vy > 88.9:
        return False
    for (x1, y1, x2, y2, pnet, is_npth, ref, pnum) in pad_obs:
        cx = max(x1, min(vx, x2))
        cy = max(y1, min(vy, y2))
        dist = math.hypot(vx - cx, vy - cy)
        if ref == src_ref and pnum == src_num:
            # Keep via strictly outside pad copper (avoid via-in-pad)
            if dist < VIA_R + 0.05:
                return False
        elif pnet != net or is_npth:
            req = VIA_R + (0.35 if is_npth else CLR)
            if dist < req:
                return False
        else:
            if dist < VIA_R + 0.05:
                return False
    for (ox, oy, orad, onet) in via_pos:
        dist = math.hypot(vx - ox, vy - oy)
        req = VIA_R + orad + (0.18 if onet == net else 0.22)
        if dist < req:
            return False
    for (ax1, ay1, ax2, ay2, anet) in stub_segs:
        if anet == net:
            continue
        if dist_pt_seg(vx, vy, ax1, ay1, ax2, ay2) < (VIA_R + 0.11 + CLR):
            return False
    return True

def dist_pt_seg(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx*dx + dy*dy
    if l2 == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1)*dx + (py - y1)*dy) / l2))
    return math.hypot(px - (x1 + t*dx), py - (y1 + t*dy))

stub_segs = []  # (x1, y1, x2, y2, net)

def seg_clear(x1, y1, x2, y2, net, src_ref, src_num):
    for t in (0.2, 0.4, 0.6, 0.8, 0.95):
        sx = x1 + (x2 - x1) * t
        sy = y1 + (y2 - y1) * t
        for (px1, py1, px2, py2, pnet, is_npth, ref, pnum) in pad_obs:
            if pnet == net or (ref == src_ref and pnum == src_num):
                continue
            cx = max(px1, min(sx, px2))
            cy = max(py1, min(sy, py2))
            if math.hypot(sx - cx, sy - cy) < (0.11 + (0.30 if is_npth else CLR)):
                return False
        for (ox, oy, orad, onet) in via_pos:
            if onet == net:
                continue
            if math.hypot(sx - ox, sy - oy) < (orad + 0.11 + CLR):
                return False
        for (ax1, ay1, ax2, ay2, anet) in stub_segs:
            if anet == net:
                continue
            if dist_pt_seg(sx, sy, ax1, ay1, ax2, ay2) < (0.22 + CLR):
                return False
    return True

offsets = []
for dist in (0.75, 0.95, 1.15, 1.35, 1.60, 1.90, 2.25, 2.65, 3.10):
    for ang_deg in range(0, 360, 15):
        a = math.radians(ang_deg)
        offsets.append((dist * math.cos(a), dist * math.sin(a)))

added = 0
skipped = 0
by_net = {}

for fp in b.GetFootprints():
    ref = fp.GetReference()
    fc = fp.GetPosition()
    fcx, fcy = fc.x/1e6, fc.y/1e6
    for p in fp.Pads():
        net = p.GetNetname()
        if net not in TARGET_NETS:
            continue
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        px, py = p.GetPosition().x/1e6, p.GetPosition().y/1e6
        dx_out, dy_out = px - fcx, py - fcy
        out_ang = math.atan2(dy_out, dx_out) if (abs(dx_out) + abs(dy_out) > 0.05) else 0.0
        sorted_offs = sorted(offsets, key=lambda o: (math.hypot(o[0], o[1]), abs(math.atan2(o[1], o[0]) - out_ang)))
        placed = False
        for (ox, oy) in sorted_offs:
            vx, vy = round(px + ox, 3), round(py + oy, 3)
            if not in_in2_zone(net, vx, vy):
                continue
            if not via_clear(vx, vy, net, ref, p.GetNumber()):
                continue
            if not seg_clear(px, py, vx, vy, net, ref, p.GetNumber()):
                continue
            tr = pcbnew.PCB_TRACK(b)
            tr.SetStart(pcbnew.VECTOR2I(mm(px), mm(py)))
            tr.SetEnd(pcbnew.VECTOR2I(mm(vx), mm(vy)))
            tr.SetWidth(mm(0.22))
            tr.SetLayer(pcbnew.F_Cu)
            tr.SetNet(p.GetNet())
            b.Add(tr)

            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pcbnew.VECTOR2I(mm(vx), mm(vy)))
            v.SetWidth(mm(VIA_DIA))
            v.SetDrill(mm(VIA_DRILL))
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(p.GetNet())
            b.Add(v)

            via_pos.append((vx, vy, VIA_R, net))
            stub_segs.append((px, py, vx, vy, net))
            added += 1
            by_net[net] = by_net.get(net, 0) + 1
            placed = True
            break
        if not placed:
            skipped += 1

filler = pcbnew.ZONE_FILLER(b)
filler.Fill(b.Zones())
b.Save(PCB_PATH)
print(f'Added {added} fanout vias+stubs: {by_net}, skipped: {skipped}')
