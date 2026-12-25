import pcbnew
import math
import json

PCB_PATH = '.copperpilot/tmp/staging/orbitcore-pcb-01/candidate/OrbitCore-TMR.kicad_pcb'
board = pcbnew.LoadBoard(PCB_PATH)

def mm(val):
    return int(round(val * 1e6))

def get_local_cy(fp):
    """Return local courtyard box (l, t, r, b) in mm relative to fp origin at rot=0."""
    # Save state
    old_pos = fp.GetPosition()
    old_ang = fp.GetOrientationDegrees()
    fp.SetOrientationDegrees(0)
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    pts = []
    for d in fp.GraphicalItems():
        if d.GetLayer() == pcbnew.F_CrtYd:
            bb = d.GetBoundingBox()
            pts.append((bb.GetLeft()/1e6, bb.GetTop()/1e6, bb.GetRight()/1e6, bb.GetBottom()/1e6))
    if pts:
        res = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[2] for p in pts), max(p[3] for p in pts))
    else:
        bb = fp.GetBoundingBox(False, False)
        res = (bb.GetLeft()/1e6, bb.GetTop()/1e6, bb.GetRight()/1e6, bb.GetBottom()/1e6)
    fp.SetPosition(old_pos)
    fp.SetOrientationDegrees(old_ang)
    return res

def rot_box(box, deg):
    l, t, r, b = box
    rad = math.radians(deg)
    # KiCad PCB Y is down, positive rotation is CCW
    c, s = math.cos(rad), math.sin(rad)
    corners = [(l, t), (r, t), (r, b), (l, b)]
    rc = [(x*c + y*s, -x*s + y*c) for (x, y) in corners]
    return (min(p[0] for p in rc), min(p[1] for p in rc), max(p[0] for p in rc), max(p[1] for p in rc))

def abs_box(box, x, y, deg):
    rl, rt, rr, rb = rot_box(box, deg)
    return (x + rl, y + rt, x + rr, y + rb)

def overlaps(a, b, gap=0.25):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0] or a[3] + gap <= b[1] or b[3] + gap <= a[1])

def inside_board(a, margin=1.2):
    # Board is [0, 0, 96, 90] with R3 corners
    return a[0] >= margin and a[1] >= margin and a[2] <= 96.0 - margin and a[3] <= 90.0 - margin

fps_by_ref = {fp.GetReference(): fp for fp in board.GetFootprints()}
local_cy = {ref: get_local_cy(fp) for ref, fp in fps_by_ref.items()}

placed_boxes = {}  # ref -> abs_box

def place_exact(ref, x, y, rot=0, check=True):
    fp = fps_by_ref[ref]
    box = abs_box(local_cy[ref], x, y, rot)
    if check:
        if not inside_board(box, 0.8):
            print(f'WARN: {ref} box {tuple(round(v,2) for v in box)} near/outside edge')
        for oref, obox in placed_boxes.items():
            if ref.startswith('H') or oref.startswith('H'):
                g = 0.1
            else:
                g = 0.15
            if overlaps(box, obox, g):
                print(f'OVERLAP: {ref} {tuple(round(v,2) for v in box)} vs {oref} {tuple(round(v,2) for v in obox)}')
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    placed_boxes[ref] = box

def place_nearest(ref, tx, ty, rot_prefs=(0, 90), gap=0.22, min_margin=1.1, x_range=(2, 94), y_range=(2, 88)):
    """Spiral search for closest non-overlapping legal position near (tx, ty)."""
    fp = fps_by_ref[ref]
    # Try exact target first, then spiral out in 0.5 mm steps
    for max_r in (40.0,):
        steps = [0.0]
        step = 0.6
        r = step
        while r <= max_r:
            steps.append(r)
            r += step
        for radius in steps:
            if radius == 0.0:
                candidates = [(tx, ty)]
            else:
                n = max(12, int(2 * math.pi * radius / 0.9))
                candidates = [(tx + radius * math.cos(2*math.pi*i/n), ty + radius * math.sin(2*math.pi*i/n)) for i in range(n)]
            for cx, cy in candidates:
                cx = round(cx, 2)
                cy = round(cy, 2)
                for rot in rot_prefs:
                    box = abs_box(local_cy[ref], cx, cy, rot)
                    if box[0] < x_range[0] or box[2] > x_range[1] or box[1] < y_range[0] or box[3] > y_range[1]:
                        continue
                    if not inside_board(box, min_margin):
                        continue
                    ok = True
                    for oref, obox in placed_boxes.items():
                        if overlaps(box, obox, gap):
                            ok = False
                            break
                    if ok:
                        fp.SetOrientationDegrees(rot)
                        fp.SetPosition(pcbnew.VECTOR2I(mm(cx), mm(cy)))
                        placed_boxes[ref] = box
                        return (cx, cy, rot)
    # Fallback with smaller gap
    for gap2 in (0.12, 0.05):
        for r in [i * 0.5 for i in range(0, 120)]:
            n = max(12, int(2 * math.pi * max(r, 0.5) / 0.8))
            for i in range(n):
                cx = round(tx + r * math.cos(2*math.pi*i/n), 2)
                cy = round(ty + r * math.sin(2*math.pi*i/n), 2)
                for rot in rot_prefs:
                    box = abs_box(local_cy[ref], cx, cy, rot)
                    if not inside_board(box, 0.6):
                        continue
                    if not any(overlaps(box, ob, gap2) for ob in placed_boxes.values()):
                        fp.SetOrientationDegrees(rot)
                        fp.SetPosition(pcbnew.VECTOR2I(mm(cx), mm(cy)))
                        placed_boxes[ref] = box
                        return (cx, cy, rot)
    print(f'FAILED TO PLACE: {ref}')
    return None

# 1. Mounting holes (fixed corners)
place_exact('H1', 4.0, 4.0, 0, check=False)
place_exact('H2', 92.0, 4.0, 0, check=False)
place_exact('H3', 4.0, 86.0, 0, check=False)
place_exact('H4', 92.0, 86.0, 0, check=False)

# 2. Edge Connectors (fixed mechanical anchors)
# J1 VIN 6-12V (1x02, vertical 3.6x6.1 -> rot=90 horizontal)
place_exact('J1', 12.0, 4.2, 90)
# Bottom edge connectors (rot=90 horizontal, pin 1 left)
place_exact('J5', 14.0, 85.0, 90)   # CAN A (1x03)
place_exact('J6', 25.0, 85.0, 90)   # CAN B (1x03)
place_exact('J7', 42.0, 85.0, 90)   # PAYLOAD (1x10, 26.45 mm wide -> centered ~53.4)
place_exact('J8', 78.0, 85.0, 90)   # CRITICAL CMD (1x02)

# 3. Power Stage (Top band Y = 4..23 mm)
# Left half: Rail A (VIN -> D1 -> U1 eFuse -> U2 INA226 -> U5/L1 5V, U7/L2 3V3 -> U6/U8 OR-ing -> U9/U10 1V8)
place_exact('D1', 15.0, 10.0, 0)
place_exact('U1', 24.5, 9.0, 0)
place_exact('U2', 24.5, 16.0, 0)
place_exact('U5', 35.0, 7.5, 0)
place_exact('L1', 41.5, 7.5, 0)
place_exact('U6', 41.5, 13.5, 0)
place_exact('U7', 35.0, 18.0, 0)
place_exact('L2', 41.5, 18.5, 0)
place_exact('U8', 48.0, 18.5, 0)
place_exact('U9', 48.0, 13.0, 0)
place_exact('U10', 48.0, 7.5, 0)

# Right half: Rail B (U3 eFuse -> U4 INA226 -> U11/L3 5V, U13/L4 3V3 -> U12/U14 OR-ing -> U15/U16 1V8)
place_exact('U3', 57.5, 9.0, 0)
place_exact('U4', 57.5, 16.0, 0)
place_exact('U11', 68.0, 7.5, 0)
place_exact('L3', 74.5, 7.5, 0)
place_exact('U12', 74.5, 13.5, 0)
place_exact('U13', 68.0, 18.0, 0)
place_exact('L4', 74.5, 18.5, 0)
place_exact('U14', 81.5, 18.5, 0)
place_exact('U15', 81.5, 13.0, 0)
place_exact('U16', 81.5, 7.5, 0)

# 4. Three Symmetric TMR MCU Domains (Y = 25..62 mm)
domains = [
    ('A', 17.5, 'J2', 'U17', 'U18', 'U19', 'U20', 'U21', 'U22', 'Y1'),
    ('B', 48.0, 'J3', 'U23', 'U24', 'U25', 'U26', 'U27', 'U28', 'Y2'),
    ('C', 78.5, 'J4', 'U29', 'U30', 'U31', 'U32', 'U33', 'U34', 'Y3'),
]
for name, cx, swd, pwr_sw, mcu, wdog, fram, can1, can2, xtal in domains:
    # SWD header above MCU (horizontal rot=90)
    place_exact(swd, cx - 5.0, 26.8, 90)
    # Power switch & watchdog tucked at top corners of MCU
    place_exact(pwr_sw, cx - 10.5, 31.8, 0)
    place_exact(wdog, cx + 10.5, 31.8, 0)
    # Main STM32H743 LQFP-100 centered
    place_exact(mcu, cx, 43.5, 0)
    # 8 MHz crystal directly below-left of MCU (near OSC_IN/OSC_OUT side)
    place_exact(xtal, cx - 8.5, 55.2, 0)
    # MR25H40 FRAM below-right of MCU
    place_exact(fram, cx + 5.5, 55.5, 0)
    # Dual TCAN330 transceivers facing bottom CAN bus
    place_exact(can1, cx - 5.0, 62.0, 0)
    place_exact(can2, cx + 5.0, 62.0, 0)

# 5. Bus Buffers, I2C Translators & 2-of-3 Voter Logic (Y = 67..79 mm)
place_exact('U35', 14.0, 71.0, 0)   # 74LVC125A A
place_exact('U36', 23.5, 71.0, 0)   # TCA9517A A
place_exact('U37', 34.0, 71.0, 0)   # 74LVC125A B
place_exact('U38', 43.5, 71.0, 0)   # TCA9517A B
place_exact('U39', 53.0, 71.0, 0)   # 74LVC125A C
place_exact('U40', 61.5, 71.0, 0)   # TCA9517A C

# Voter logic grouped on right side above J8 (CRITICAL CMD)
place_exact('U41', 71.0, 69.5, 0)   # 74LVC00
place_exact('U42', 79.8, 69.5, 0)   # 74LVC00
place_exact('U43', 71.0, 76.2, 0)   # 74LVC00
place_exact('U44', 79.8, 76.2, 0)   # 74LVC08
place_exact('U45', 89.2, 74.0, 90)  # 74LVC32 rotated vertically to clear right edge

# 6. Place all remaining passives (R*, C*) near their primary connected IC/connector!
# Priority order: critical small caps (VCAP, crystal load, BST, SS) first so they get closest spots.
remaining = [ref for ref in fps_by_ref if ref not in placed_boxes]

def passive_priority(ref):
    nets = [p.GetNetname() for p in fps_by_ref[ref].Pads() if p.GetNetname()]
    if any('OSC_' in n for n in nets): return 0
    if any('VCAP' in n for n in nets): return 1
    if any('BST_' in n or 'SS_' in n or 'FB_' in n or 'SW_' in n for n in nets): return 2
    if any('CANA_' in n or 'CANB_' in n for n in nets): return 3
    if any('NRST' in n or 'ILIM' in n or 'DVDT' in n or 'OV_' in n or 'UV_' in n for n in nets): return 4
    # Larger caps next
    cy = local_cy[ref]
    area = (cy[2]-cy[0]) * (cy[3]-cy[1])
    return 5 if area > 5.0 else 6

remaining.sort(key=lambda r: (passive_priority(r), r[0], int(''.join(c for c in r if c.isdigit()) or 0)))

# Build map of net -> list of (ref, pad_x, pad_y) for placed parts
def get_target_for_passive(ref):
    fp = fps_by_ref[ref]
    xs, ys = [], []
    # Check non-GND nets first for tighter IC coupling
    non_gnd_nets = [p.GetNetname() for p in fp.Pads() if p.GetNetname() and p.GetNetname() not in ('GND', '+3V3')]
    search_nets = non_gnd_nets if non_gnd_nets else [p.GetNetname() for p in fp.Pads() if p.GetNetname() and p.GetNetname() != 'GND']
    for n in search_nets:
        for oref in placed_boxes:
            if oref == ref: continue
            ofp = fps_by_ref[oref]
            for op in ofp.Pads():
                if op.GetNetname() == n:
                    px, py = op.GetPosition().x / 1e6, op.GetPosition().y / 1e6
                    xs.append(px)
                    ys.append(py)
    if xs:
        return (sum(xs)/len(xs), sum(ys)/len(ys))
    return (48.0, 45.0)

# Special anchors for CAN termination resistors R64/R65
if 'R64' in remaining:
    place_nearest('R64', 14.0, 80.5, rot_prefs=(0, 90))
    remaining.remove('R64')
if 'R65' in remaining:
    place_nearest('R65', 25.0, 80.5, rot_prefs=(0, 90))
    remaining.remove('R65')

placed_passives = 0
failed = []
for ref in remaining:
    tx, ty = get_target_for_passive(ref)
    res = place_nearest(ref, tx, ty, rot_prefs=(0, 90), gap=0.22, min_margin=1.1)
    if res is not None:
        placed_passives += 1
    else:
        failed.append(ref)

print(f'Placed {len(placed_boxes)} / {len(fps_by_ref)} footprints ({placed_passives} passives auto-packed, {len(failed)} failed).')
if failed:
    print('Failed:', failed)

# Final overlap check across ALL 238 footprints
overlap_pairs = []
refs = sorted(placed_boxes.keys())
for i in range(len(refs)):
    for j in range(i+1, len(refs)):
        ra, rb = refs[i], refs[j]
        if overlaps(placed_boxes[ra], placed_boxes[rb], gap=0.0):
            overlap_pairs.append((ra, rb))
print(f'Final courtyard overlaps: {len(overlap_pairs)}')
if overlap_pairs:
    print(overlap_pairs[:20])

# Save staged board
board.Save(PCB_PATH)
print('Saved staged candidate PCB.')
