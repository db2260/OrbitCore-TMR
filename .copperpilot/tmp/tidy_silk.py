import pcbnew

PCB_PATH = '.copperpilot/tmp/staging/orbitcore-pcb-02/candidate/OrbitCore-TMR.kicad_pcb'
b = pcbnew.LoadBoard(PCB_PATH)

def mm(v):
    return int(round(v * 1e6))

# Standard compact silkscreen size (passes KiCad min_text_height=0.8, min_text_thickness=0.08)
TEXT_H = mm(0.8)
TEXT_W = mm(0.8)
TEXT_T = mm(0.12)

moved = 0
hidden_to_fab = 0

# Collect all copper pad bboxes (F.Cu / PTH) for silk_over_copper avoidance
pad_boxes = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        pad_boxes.append((bb.GetLeft()/1e6 - 0.15, bb.GetTop()/1e6 - 0.15,
                          bb.GetRight()/1e6 + 0.15, bb.GetBottom()/1e6 + 0.15))

def overlaps_box(a, ob):
    return not (a[2] <= ob[0] or ob[2] <= a[0] or a[3] <= ob[1] or ob[3] <= a[1])

def text_box(fp, ref_item, cx, cy, tw, th):
    return (cx - tw/2, cy - th/2, cx + tw/2, cy + th/2)

# Keep track of placed F.SilkS reference bboxes to avoid silk_overlap
silk_boxes = []

for fp in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
    ref = fp.GetReference()
    ri = fp.Reference()
    if ri is None or not ri.IsVisible():
        continue
    # Leave mounting holes & hidden items alone
    if ref.startswith('H'):
        ri.SetVisible(False)
        hidden_to_fab += 1
        continue
    # Resize to compact legible 0.8 mm
    ri.SetTextSize(pcbnew.VECTOR2I(TEXT_W, TEXT_H))
    ri.SetTextThickness(TEXT_T)
    ri.SetLayer(pcbnew.F_SilkS)
    ri.SetTextAngleDegrees(0)

    # Estimate rendered text width
    tw = max(1.0, len(ref) * 0.62)
    th = 0.95

    pos = fp.GetPosition()
    fx, fy = pos.x/1e6, pos.y/1e6
    # Courtyard height for vertical offset
    cy_pts = [d.GetBoundingBox() for d in fp.GraphicalItems() if d.GetLayer() == pcbnew.F_CrtYd]
    if cy_pts:
        t = min(p.GetTop()/1e6 for p in cy_pts)
        bt = max(p.GetBottom()/1e6 for p in cy_pts)
        l = min(p.GetLeft()/1e6 for p in cy_pts)
        r = max(p.GetRight()/1e6 for p in cy_pts)
    else:
        t, bt, l, r = fy - 1.0, fy + 1.0, fx - 1.0, fx + 1.0

    # Candidate positions around footprint
    candidates = [
        (fx, t - 0.65),
        (fx, bt + 0.65),
        (l - tw/2 - 0.25, fy),
        (r + tw/2 + 0.25, fy),
        (fx, t - 1.35),
        (fx, bt + 1.35),
        (fx, fy),
    ]

    placed = False
    for (cx, cy) in candidates:
        tb = text_box(fp, ri, cx, cy, tw, th)
        # Keep inside board edge with margin
        if tb[0] < 0.8 or tb[2] > 95.2 or tb[1] < 0.8 or tb[3] > 89.2:
            continue
        if any(overlaps_box(tb, pb) for pb in pad_boxes):
            continue
        if any(overlaps_box(tb, sb) for sb in silk_boxes):
            continue
        ri.SetPosition(pcbnew.VECTOR2I(mm(cx), mm(cy)))
        silk_boxes.append(tb)
        moved += 1
        placed = True
        break

    if not placed:
        # On dense SMD passives where no clear F.SilkS spot exists, move ref to F.Fab
        # (standard DFM practice: prevents clipped/unreadable silk over pads)
        ri.SetLayer(pcbnew.F_Fab)
        ri.SetPosition(pcbnew.VECTOR2I(mm(fx), mm(fy)))
        hidden_to_fab += 1

b.Save(PCB_PATH)
print(f'Silkscreen cleanup done: {moved} placed cleanly on F.SilkS, {hidden_to_fab} moved to F.Fab.')
