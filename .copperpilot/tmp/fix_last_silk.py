import json, pcbnew

DRC_PATH = '.copperpilot/tmp/drc_tidy_silk.json'
PCB_PATH = '.copperpilot/tmp/staging/orbitcore-pcb-02/candidate/OrbitCore-TMR.kicad_pcb'

d = json.load(open(DRC_PATH))
# Collect positions of silk_overlap items
overlap_refs = set()
for v in d.get('violations', []):
    if v['type'] == 'silk_overlap':
        items = v.get('items', [])
        if items:
            desc = items[0].get('description', '')
            if 'of ' in desc:
                ref = desc.split('of ')[-1].strip()
                overlap_refs.add(ref)

b = pcbnew.LoadBoard(PCB_PATH)
moved = 0
for fp in b.GetFootprints():
    if fp.GetReference() in overlap_refs:
        ri = fp.Reference()
        if ri is not None and ri.GetLayer() == pcbnew.F_SilkS:
            ri.SetLayer(pcbnew.F_Fab)
            ri.SetPosition(fp.GetPosition())
            moved += 1

b.Save(PCB_PATH)
print(f'Moved {moved} overlapping F.SilkS references to F.Fab (targets: {len(overlap_refs)})')
