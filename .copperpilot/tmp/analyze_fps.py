import pcbnew, json
from collections import defaultdict

b = pcbnew.LoadBoard('.copperpilot/tmp/staging/orbitcore-pcb-01/candidate/OrbitCore-TMR.kicad_pcb')

def get_courtyard(fp):
    crtyd_layer = pcbnew.F_CrtYd
    pts = []
    for d in fp.GraphicalItems():
        if d.GetLayer() == crtyd_layer:
            bb = d.GetBoundingBox()
            pts.append((bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
    if pts:
        l = min(p[0] for p in pts)
        t = min(p[1] for p in pts)
        r = max(p[2] for p in pts)
        bt = max(p[3] for p in pts)
        pos = fp.GetPosition()
        return {
            'w': round((r - l) / 1e6, 2),
            'h': round((bt - t) / 1e6, 2),
            'dx': round(((l + r) / 2 - pos.x) / 1e6, 2),
            'dy': round(((t + bt) / 2 - pos.y) / 1e6, 2),
        }
    bb = fp.GetBoundingBox(False, False)
    pos = fp.GetPosition()
    return {
        'w': round(bb.GetWidth() / 1e6, 2),
        'h': round(bb.GetHeight() / 1e6, 2),
        'dx': round((bb.GetCenter().x - pos.x) / 1e6, 2),
        'dy': round((bb.GetCenter().y - pos.y) / 1e6, 2),
    }

fps = []
for fp in b.GetFootprints():
    ref = fp.GetReference()
    cy = get_courtyard(fp)
    nets = sorted(set(p.GetNetname() for p in fp.Pads() if p.GetNetname() and p.GetNetname() != 'GND'))
    fps.append({
        'ref': ref,
        'val': fp.GetValue(),
        'fp': str(fp.GetFPID().GetLibItemName()),
        'x': round(fp.GetPosition().x / 1e6, 2),
        'y': round(fp.GetPosition().y / 1e6, 2),
        'cy': cy,
        'pads': len(fp.Pads()),
        'nets': nets,
    })

fps.sort(key=lambda x: (x['ref'][0], int(''.join(c for c in x['ref'] if c.isdigit()) or 0)))

with open('.copperpilot/tmp/fp_courtyards.json', 'w') as f:
    json.dump(fps, f, indent=1)

# Print connectors, ICs, inductors, crystals, diode
for k in ('J', 'H', 'U', 'L', 'Y', 'D'):
    items = [x for x in fps if x['ref'].startswith(k)]
    print(f'=== {k} ({len(items)}) ===')
    for x in items:
        print(f"  {x['ref']:5s} {x['val']:14s} {x['fp']:30s} {x['cy']['w']:5.2f}x{x['cy']['h']:5.2f} nets={x['nets'][:5]}")
