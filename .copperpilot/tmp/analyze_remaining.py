import json
import math
import pcbnew

board = pcbnew.LoadBoard("OrbitCore-TMR.kicad_pcb")
drc = json.load(open(".copperpilot/tmp/review-drc.json"))

print("=== MOUNTING HOLES ===")
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if ref.startswith("H"):
        print(ref, fp.GetFPID().GetLibItemName(), "attr=", fp.GetAttributes(), "board_only=", fp.IsBoardOnly(), "exclude_bom=", fp.IsExcludedFromBOM(), "exclude_pos=", fp.IsExcludedFromPosFiles())

print("\n=== UNCONNECTED ITEMS & NETCLASSES ===")
for i, u in enumerate(drc.get("unconnected_items", []), 1):
    a, b = u["items"]
    ax, ay = a["pos"]["x"], a["pos"]["y"]
    bx, by = b["pos"]["x"], b["pos"]["y"]
    dist = math.hypot(bx - ax, by - ay)
    net_name = ""
    if "[" in a["description"] and "]" in a["description"]:
        net_name = a["description"].split("[")[1].split("]")[0]
    ni = board.FindNet(net_name)
    nc = ni.GetNetClassName() if ni else "?"
    print(f"{i:2d}. net={net_name} (class={nc}) dist={dist:.3f}mm")
    print(f"    A: {a['description']} @ ({ax:.3f}, {ay:.3f})")
    print(f"    B: {b['description']} @ ({bx:.3f}, {by:.3f})")

print("\n=== CHECK NEARBY PADS FOR BUCK & INA226 ===")
for ref in ["U5", "U7", "U11", "U13", "U2", "U4", "C31", "L4", "U18", "U24", "C51", "C105"]:
    fp = board.FindFootprintByReference(ref)
    if not fp:
        continue
    pos = pcbnew.ToMM(fp.GetPosition())
    print(f"\n{ref} ({fp.GetValue()}) @ ({pos[0]:.3f}, {pos[1]:.3f}) rot={fp.GetOrientationDegrees()}")
    for p in sorted(fp.Pads(), key=lambda x: x.GetNumber()):
        pp = pcbnew.ToMM(p.GetPosition())
        sz = pcbnew.ToMM(p.GetSize())
        print(f"  pad {p.GetNumber():>3s} net={p.GetNetname():<15s} @ ({pp[0]:.3f}, {pp[1]:.3f}) size=({sz[0]:.3f},{sz[1]:.3f})")
