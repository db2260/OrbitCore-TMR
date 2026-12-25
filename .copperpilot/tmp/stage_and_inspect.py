import os, shutil, json, math
import pcbnew

base = '.copperpilot/tmp/staging/fix-13-stubs'
if os.path.exists(base):
    shutil.rmtree(base)
os.makedirs(os.path.join(base, 'baseline'), exist_ok=True)
os.makedirs(os.path.join(base, 'candidate'), exist_ok=True)
files = [
    'OrbitCore-TMR.kicad_pcb',
    'OrbitCore-TMR.kicad_pro',
    'OrbitCore-TMR.kicad_dru',
    'OrbitCore-TMR.kicad_sch',
    'buses.kicad_sch',
    'logic.kicad_sch',
    'mcu_a.kicad_sch',
    'mcu_b.kicad_sch',
    'mcu_c.kicad_sch',
    'power.kicad_sch',
]
for f in files:
    if os.path.exists(f):
        shutil.copy2(f, os.path.join(base, 'baseline', f))
        shutil.copy2(f, os.path.join(base, 'candidate', f))
print('Staged', len(files), 'files to', base)

board = pcbnew.LoadBoard(os.path.join(base, 'candidate', 'OrbitCore-TMR.kicad_pcb'))
to_mm = pcbnew.ToMM

micro = []
for t in board.GetTracks():
    if t.GetClass() == 'PCB_TRACK':
        ln = to_mm(t.GetLength())
        if ln < 0.05:
            micro.append({
                'layer': board.GetLayerName(t.GetLayer()),
                'net': t.GetNetname(),
                'len_mm': round(ln, 5),
                'w_mm': round(to_mm(t.GetWidth()), 4),
                'start': (round(to_mm(t.GetStart().x), 4), round(to_mm(t.GetStart().y), 4)),
                'end': (round(to_mm(t.GetEnd().x), 4), round(to_mm(t.GetEnd().y), 4)),
                'uuid': str(t.m_Uuid.AsString()),
            })
print(f'Micro-segments (<0.05mm): {len(micro)}')
for m in micro[:30]:
    print(' ', m)

print('\nZones:')
for z in board.Zones():
    layers = [board.GetLayerName(l) for l in z.GetLayerSet().CuStack()]
    bb = z.GetBoundingBox()
    print(f"  net={z.GetNetname()} layers={layers} bbox=({to_mm(bb.GetLeft()):.2f},{to_mm(bb.GetTop()):.2f})-({to_mm(bb.GetRight()):.2f},{to_mm(bb.GetBottom()):.2f})")
