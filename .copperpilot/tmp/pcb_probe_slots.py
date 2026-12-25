import pcbnew

board = pcbnew.LoadBoard(r'.copperpilot/tmp/staging/high-med-fixes/candidate/OrbitCore-TMR.kicad_pcb')
MM = 1e6

# Board outline bbox
bb = board.GetBoardEdgesBoundingBox()
print(f'Board bbox: X=[{bb.GetLeft()/MM:.2f}..{bb.GetRight()/MM:.2f}] Y=[{bb.GetTop()/MM:.2f}..{bb.GetBottom()/MM:.2f}]')

def fp_box(fp):
    b = fp.GetBoundingBox(False, False)
    # Better: pad + courtyard bbox
    r = fp.GetCourtyard(pcbnew.F_Cu)
    if not r.IsEmpty():
        rb = r.BBox()
        return (rb.GetLeft()/MM, rb.GetTop()/MM, rb.GetRight()/MM, rb.GetBottom()/MM)
    return (b.GetLeft()/MM, b.GetTop()/MM, b.GetRight()/MM, b.GetBottom()/MM)

fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
for ref in ['U18','U19','U24','U25','U30','U31','U2','U4','J5','J6','J7','J8']:
    fp = fps[ref]
    p = fp.GetPosition()
    print(f'{ref:4s} at ({p.x/MM:5.2f}, {p.y/MM:5.2f}) rot={fp.GetOrientationDegrees():5.1f}  box={tuple(round(v,2) for v in fp_box(fp))}')
    for pad in fp.Pads():
        if pad.GetNumber() in ('1','2','3','4','5','6','7','8','9','10','14','19','20','21') or ref in ('J5','J6','J7','J8','U19','U25','U31','U2','U4'):
            if ref in ('U18','U24','U30') and pad.GetNumber() not in ('3','4','14','19','20','21'):
                continue
            pp = pad.GetPosition()
            print(f'   pad {pad.GetNumber():>2s} ({pp.x/MM:5.2f}, {pp.y/MM:5.2f}) net="{pad.GetNetname()}"')

# Check free rectangular slots on F.Cu using simple grid occupancy
boxes = [fp_box(fp) for fp in board.GetFootprints()]
def is_free(x, y, w, h, pad=0.25):
    x1, y1, x2, y2 = x - w/2 - pad, y - h/2 - pad, x + w/2 + pad, y + h/2 + pad
    if x1 < bb.GetLeft()/MM + 1.5 or x2 > bb.GetRight()/MM - 1.5 or y1 < bb.GetTop()/MM + 1.5 or y2 > bb.GetBottom()/MM - 1.5:
        return False
    for bx1, by1, bx2, by2 in boxes:
        if x1 < bx2 and x2 > bx1 and y1 < by2 and y2 > by1:
            return False
    return True

def find_nearest_free(tx, ty, w, h, max_r=18.0, step=0.5):
    best = None
    best_d = 1e9
    r = 0.0
    for dx_i in range(-int(max_r/step), int(max_r/step)+1):
        for dy_i in range(-int(max_r/step), int(max_r/step)+1):
            x = tx + dx_i * step
            y = ty + dy_i * step
            d = (x-tx)**2 + (y-ty)**2
            if d >= best_d:
                continue
            if is_free(x, y, w, h):
                best_d = d
                best = (round(x,2), round(y,2))
    return best, round(best_d**0.5, 2) if best else None

print('\n=== Candidate free slots (0603 = 3.0x1.5, SOT-23 = 3.2x3.4, SOT-23-6 = 4.1x3.4, SOD-323 = 3.2x1.9) ===')
queries = [
    ('R67 (U19.1)', 28.0, 31.8, 3.0, 1.5),
    ('R68 (U25.1)', 58.5, 31.8, 3.0, 1.5),
    ('R69 (U31.1)', 89.0, 31.8, 3.0, 1.5),
    ('R70 (U2.3)',  24.5, 16.0, 3.0, 1.5),
    ('R71 (U4.3)',  57.5, 16.0, 3.0, 1.5),
    ('D2 (J5)',     14.0, 81.0, 3.2, 3.4),
    ('D3 (J6)',     25.0, 81.0, 3.2, 3.4),
    ('D4 (J7)',     42.0, 80.5, 4.1, 3.4),
    ('D5 (J7)',     47.0, 80.5, 4.1, 3.4),
    ('D7 (J7 +5V)', 38.0, 80.5, 3.2, 1.9),
    ('D8 (J7 +1V8)',51.0, 80.5, 3.2, 1.9),
    ('D6 (J8)',     78.0, 80.5, 3.2, 1.9),
]
for label, tx, ty, w, h in queries:
    pos, dist = find_nearest_free(tx, ty, w, h)
    print(f'  {label:14s}: target=({tx:4.1f},{ty:4.1f}) -> free={pos} (dist={dist} mm)')
