import pcbnew

board = pcbnew.LoadBoard("OrbitCore-TMR.kicad_pcb")
for z in board.Zones():
    ls = z.GetLayerSet()
    layers = [board.GetLayerName(i) for i in range(64) if ls.Contains(i)]
    print("Zone:", layers, "net=", z.GetNetname(), "filled=", z.IsFilled(), "min_thickness=", pcbnew.ToMM(z.GetMinThickness()))

# Check if there are any tracks on F.Cu overlapping or at acute angles
f_tracks = [t for t in board.GetTracks() if not isinstance(t, pcbnew.PCB_VIA) and board.GetLayerName(t.GetLayer()) == "F.Cu"]
print("Real F.Cu tracks:", len(f_tracks))
# Check zero/tiny-length segments
zero_len = [t for t in f_tracks if pcbnew.ToMM(t.GetLength()) < 0.01]
print("F.Cu segments < 0.01 mm:", len(zero_len))
for t in zero_len:
    print(" ", t.GetNetname(), pcbnew.ToMM(t.GetStart()), "->", pcbnew.ToMM(t.GetEnd()), f"len={pcbnew.ToMM(t.GetLength()):.4f}mm w={pcbnew.ToMM(t.GetWidth()):.3f}mm")
