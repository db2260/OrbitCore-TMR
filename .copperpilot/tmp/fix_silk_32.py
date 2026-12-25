import json, pcbnew

DRC_PATH = '.copperpilot/tmp/review-drc.json'
PCB_PATH = '.copperpilot/tmp/staging/cleanup-fab/candidate/OrbitCore-TMR.kicad_pcb'

d = json.load(open(DRC_PATH))
overlap_refs = set()
for v in d.get('violations', []):
    if v.get('type') != 'silk_overlap':
        continue
    for it in v.get('items', []):
        desc = it.get('description', '')
        if desc.startswith('Reference field of '):
            overlap_refs.add(desc.replace('Reference field of ', '').strip())

b = pcbnew.LoadBoard(PCB_PATH)
moved = []
for fp in b.GetFootprints():
    ref = fp.GetReference()
    if ref in overlap_refs:
        ri = fp.Reference()
        if ri is not None and ri.GetLayer() == pcbnew.F_SilkS:
            ri.SetLayer(pcbnew.F_Fab)
            ri.SetPosition(fp.GetPosition())
            moved.append(ref)

b.Save(PCB_PATH)
print(f'Moved {len(moved)} overlapping F.SilkS references to F.Fab: {sorted(moved)}')
