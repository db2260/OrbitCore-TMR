import pcbnew

PCB_PATH = '.copperpilot/tmp/staging/orbitcore-pcb-01/candidate/OrbitCore-TMR.kicad_pcb'
b = pcbnew.LoadBoard(PCB_PATH)

def mm(v):
    return int(round(v * 1e6))

def find_net(name):
    ni = b.FindNet(name)
    if ni is None:
        raise ValueError(f'Net not found: {name}')
    return ni

def add_zone(net_name, layer, x1, y1, x2, y2, priority=0, clearance=0.2, min_thick=0.2):
    z = pcbnew.ZONE(b)
    z.SetNet(find_net(net_name))
    z.SetLayer(layer)
    z.SetAssignedPriority(priority)
    z.SetLocalClearance(mm(clearance))
    z.SetMinThickness(mm(min_thick))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.25))
    z.SetThermalReliefSpokeWidth(mm(0.3))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    outline = z.Outline()
    outline.NewOutline()
    for (x, y) in [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]:
        outline.Append(mm(x), mm(y))
    b.Add(z)
    print(f'Added zone {net_name} on {b.GetLayerName(layer)} [{x1},{y1}]-[{x2},{y2}] prio={priority}')

# Skip removing if already clean, or clear zones via RemoveAll
for i in range(b.GetAreaCount()):
    pass
while b.GetAreaCount() > 0:
    b.Remove(b.GetArea(0))
# Clear any leftover tracks/vias
for t in list(b.Tracks()):
    b.Delete(t)

# In1.Cu: solid GND reference plane
add_zone('GND', pcbnew.In1_Cu, 0.5, 0.5, 95.5, 89.5, priority=0, clearance=0.2, min_thick=0.2)

# In2.Cu: +3V3 main backbone + isolated domain/rail islands
add_zone('+3V3', pcbnew.In2_Cu, 0.5, 0.5, 95.5, 89.5, priority=0, clearance=0.2, min_thick=0.2)
add_zone('VMCU_A', pcbnew.In2_Cu, 5.0, 26.0, 30.0, 62.0, priority=2, clearance=0.25, min_thick=0.2)
add_zone('VMCU_B', pcbnew.In2_Cu, 35.5, 26.0, 60.5, 62.0, priority=2, clearance=0.25, min_thick=0.2)
add_zone('VMCU_C', pcbnew.In2_Cu, 66.0, 26.0, 91.0, 62.0, priority=2, clearance=0.25, min_thick=0.2)
add_zone('VP_A', pcbnew.In2_Cu, 18.0, 5.0, 46.0, 23.0, priority=2, clearance=0.25, min_thick=0.2)
add_zone('VP_B', pcbnew.In2_Cu, 50.0, 5.0, 78.0, 23.0, priority=2, clearance=0.25, min_thick=0.2)

# Refill zones cleanly
filler = pcbnew.ZONE_FILLER(b)
filler.Fill(b.Zones())

b.Save(PCB_PATH)
print('Saved board with filled In1.Cu GND & In2.Cu split power planes.')
