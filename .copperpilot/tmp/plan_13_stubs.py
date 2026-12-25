import json, math
import pcbnew

CAND = '.copperpilot/tmp/staging/fix-13-stubs/candidate/OrbitCore-TMR.kicad_pcb'
DRC = '.copperpilot/tmp/drc-pre-13stubs.json'

board = pcbnew.LoadBoard(CAND)
to_mm = pcbnew.ToMM
drc = json.load(open(DRC))

unconn = drc.get('unconnected_items', [])
print(f'Total unconnected items: {len(unconn)}')

def items_near(x, y, r=3.5):
    res = {'pads': [], 'tracks': [], 'vias': []}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        for p in fp.Pads():
            px, py = to_mm(p.GetPosition().x), to_mm(p.GetPosition().y)
            if abs(px - x) <= r and abs(py - y) <= r:
                sx, sy = to_mm(p.GetSize().x), to_mm(p.GetSize().y)
                res['pads'].append((ref, p.GetNumber(), p.GetNetname(), round(px,3), round(py,3), round(sx,3), round(sy,3), p.GetOrientationDegrees()))
    for t in board.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            vx, vy = to_mm(t.GetPosition().x), to_mm(t.GetPosition().y)
            if abs(vx - x) <= r and abs(vy - y) <= r:
                res['vias'].append((t.GetNetname(), round(vx,3), round(vy,3), round(to_mm(t.GetWidth()),3), round(to_mm(t.GetDrill()),3)))
        else:
            x1, y1 = to_mm(t.GetStart().x), to_mm(t.GetStart().y)
            x2, y2 = to_mm(t.GetEnd().x), to_mm(t.GetEnd().y)
            mx, my = (x1+x2)/2, (y1+y2)/2
            if (abs(x1-x)<=r and abs(y1-y)<=r) or (abs(x2-x)<=r and abs(y2-y)<=r) or (abs(mx-x)<=r and abs(my-y)<=r):
                res['tracks'].append((board.GetLayerName(t.GetLayer()), t.GetNetname(), round(to_mm(t.GetWidth()),3), (round(x1,3),round(y1,3)), (round(x2,3),round(y2,3))))
    return res

for i, u in enumerate(unconn, 1):
    it0, it1 = u['items'][0], u['items'][1]
    x0, y0 = it0['pos']['x'], it0['pos']['y']
    x1, y1 = it1['pos']['x'], it1['pos']['y']
    dist = math.hypot(x1-x0, y1-y0)
    print(f"\n=== #{i} [{it0['description']}] -> [{it1['description']}]  dist={dist:.3f} mm ===")
    print(f"  FROM: ({x0}, {y0})  TO: ({x1}, {y1})")
    near = items_near((x0+x1)/2, (y0+y1)/2, r=max(3.0, dist/2 + 1.5))
    # Print pads of same net or very close to endpoints
    for p in near['pads']:
        d0 = math.hypot(p[3]-x0, p[4]-y0)
        d1 = math.hypot(p[3]-x1, p[4]-y1)
        if d0 < 2.2 or d1 < 2.2:
            print(f"  PAD: {p[0]}.{p[1]} [{p[2]}] at ({p[3]},{p[4]}) size=({p[5]},{p[6]}) rot={p[7]}")
    for v in near['vias']:
        d0 = math.hypot(v[1]-x0, v[2]-y0)
        d1 = math.hypot(v[1]-x1, v[2]-y1)
        if d0 < 2.2 or d1 < 2.2:
            print(f"  VIA: [{v[0]}] at ({v[1]},{v[2]}) w={v[3]} d={v[4]}")
    for tr in near['tracks']:
        print(f"  TRK: {tr[0]} [{tr[1]}] w={tr[2]} {tr[3]}->{tr[4]}")
