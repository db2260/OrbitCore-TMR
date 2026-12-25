import pcbnew
BASE = '.copperpilot/tmp/staging/fix-13-stubs/baseline/OrbitCore-TMR.kicad_pcb'
b = pcbnew.LoadBoard(BASE)
to_mm = pcbnew.ToMM
print("Around U7.5 (35.74, 18.75):")
for t in b.GetTracks():
    if t.GetClass() == 'PCB_TRACK' and t.GetNetname() in ('FB_3V3A','BST_3V3A','SW_3V3A','SS_3V3A'):
        s,e = t.GetStart(), t.GetEnd()
        x1,y1,x2,y2 = to_mm(s.x),to_mm(s.y),to_mm(e.x),to_mm(e.y)
        if 34 <= min(x1,x2) <= 40 and 16 <= min(y1,y2) <= 22:
            print(f"  {b.GetLayerName(t.GetLayer())} [{t.GetNetname()}] w={to_mm(t.GetWidth()):.2f} ({x1:.3f},{y1:.3f})->({x2:.3f},{y2:.3f})")
