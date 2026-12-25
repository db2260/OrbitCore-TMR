import pcbnew

b = pcbnew.LoadBoard('OrbitCore-TMR.kicad_pcb')
def mm(v): return round(pcbnew.ToMM(v), 3)

for ref in ['U5', 'U7', 'U11', 'U13', 'U2', 'U4', 'U18', 'U24', 'C31', 'C51', 'C105']:
    fp = b.FindFootprintByReference(ref)
    if not fp: continue
    pos = fp.GetPosition()
    print(f'{ref} ({fp.GetFPIDAsString()}) at ({mm(pos.x)}, {mm(pos.y)}) rot={fp.GetOrientationDegrees()}')
    for p in fp.Pads():
        nn = p.GetNetname()
        if ref in ['U5','U7','U11','U13','C31','C51','C105'] or nn in ['+3V3','VMCU_A','VMCU_B']:
            pp = p.GetPosition()
            sz = p.GetSize()
            print(f'  pad {p.GetNumber():>2} net={nn:<12} pos=({mm(pp.x)},{mm(pp.y)}) sz=({mm(sz.x)},{mm(sz.y)})')
