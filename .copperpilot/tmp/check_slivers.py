import pcbnew
board = pcbnew.LoadBoard("OrbitCore-TMR.kicad_pcb")
fcu_tracks = [t for t in board.GetTracks() if t.GetLayerName() == "F.Cu"]
print("Total F.Cu tracks:", len(fcu_tracks))
# Check very short tracks (< 0.05 mm) or duplicate segments
tiny = []
for t in fcu_tracks:
    if isinstance(t, pcbnew.PCB_VIA):
        continue
    length = pcbnew.ToMM(t.GetLength())
    if length < 0.05:
        s = pcbnew.ToMM(t.GetStart())
        e = pcbnew.ToMM(t.GetEnd())
        tiny.append((length, t.GetNetname(), s, e, pcbnew.ToMM(t.GetWidth())))
print(f"Tiny tracks (<0.05mm): {len(tiny)}")
for x in sorted(tiny)[:20]:
    print(" ", x)
# Check footprints with zones or custom shapes on F.Cu
fp_zones = []
for fp in board.GetFootprints():
    for z in fp.Zones():
        fp_zones.append((fp.GetReference(), z.GetLayerName()))
print("Footprint zones:", fp_zones)
# Check teardrops or board shapes on F.Cu
fcu_shapes = [d for d in board.GetDrawings() if d.GetLayerName() == "F.Cu"]
print("Board drawings on F.Cu:", len(fcu_shapes))
# Check filled zones on all layers
for z in board.Zones():
    print("Zone:", z.GetLayerName(), z.GetNetname(), "filled:", z.IsFilled(), "sliver_islands:", z.GetIslandRemovalMode())
