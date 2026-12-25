import xml.etree.ElementTree as ET
import pcbnew

PCB_PATH = r'.copperpilot/tmp/staging/high-med-fixes/candidate/OrbitCore-TMR.kicad_pcb'
NET_PATH = r'.copperpilot/tmp/hm-cand-netlist.xml'
FP_ROOT = r'C:\Users\test1\AppData\Local\Programs\KiCad\10.0\share\kicad\footprints'
MM = 1e6

# Parse XML netlist
tree = ET.parse(NET_PATH)
root = tree.getroot()
comp_meta = {}
for c in root.findall('.//components/comp'):
    ref = c.attrib['ref']
    comp_meta[ref] = {
        'value': c.findtext('value') or '',
        'footprint': c.findtext('footprint') or '',
        'sheetfile': c.find('sheetpath').attrib.get('names', '') if c.find('sheetpath') is not None else '',
        'mpn': '',
    }
    for f in c.findall('.//fields/field'):
        if f.attrib.get('name') == 'MPN':
            comp_meta[ref]['mpn'] = f.text or ''

pad_nets = {}  # (ref, pad_num) -> net_name
for net in root.findall('.//nets/net'):
    nname = net.attrib['name']
    for nd in net.findall('node'):
        pad_nets[(nd.attrib['ref'], nd.attrib['pin'])] = nname

board = pcbnew.LoadBoard(PCB_PATH)
bb = board.GetBoardEdgesBoundingBox()

def get_or_create_net(name):
    ni = board.FindNet(name)
    if ni is not None and ni.GetNetCode() != 0:
        return ni
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    return ni

# 1. Update changed pad nets on existing footprints
changed_pads = [
    ('U18', '20'), ('U18', '21'), ('U18', '3'),
    ('U24', '20'), ('U24', '21'), ('U24', '3'),
    ('U30', '20'), ('U30', '21'),
    ('U2', '3'), ('U4', '3'),
]
fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
print('=== Updating changed existing pad nets ===')
for ref, pnum in changed_pads:
    fp = fps[ref]
    new_net = pad_nets[(ref, pnum)]
    ni = get_or_create_net(new_net)
    for pad in fp.Pads():
        if pad.GetNumber() == pnum:
            old_net = pad.GetNetname()
            pad.SetNet(ni)
            pp = pad.GetPosition()
            print(f'  {ref}.{pnum} ({pp.x/MM:.2f},{pp.y/MM:.2f}): "{old_net}" -> "{new_net}"')
            # Check for existing tracks touching this pad
            for tr in board.GetTracks():
                if isinstance(tr, pcbnew.PCB_TRACK) and not isinstance(tr, pcbnew.PCB_VIA):
                    s, e = tr.GetStart(), tr.GetEnd()
                    if (abs(s.x - pp.x) < 100000 and abs(s.y - pp.y) < 100000) or (abs(e.x - pp.x) < 100000 and abs(e.y - pp.y) < 100000):
                        print(f'    TRACK touching {ref}.{pnum}: net="{tr.GetNetname()}" layer={tr.GetLayerName()} ({s.x/MM:.3f},{s.y/MM:.3f})->({e.x/MM:.3f},{e.y/MM:.3f}) w={tr.GetWidth()/MM:.3f}')

# Build current courtyard list for collision-free placement
def fp_crt(fp):
    r = fp.GetCourtyard(pcbnew.F_Cu)
    if not r.IsEmpty():
        b = r.BBox()
        return (b.GetLeft()/MM, b.GetTop()/MM, b.GetRight()/MM, b.GetBottom()/MM)
    b = fp.GetBoundingBox(False, False)
    return (b.GetLeft()/MM, b.GetTop()/MM, b.GetRight()/MM, b.GetBottom()/MM)

occupied = [fp_crt(fp) for fp in board.GetFootprints()]

def is_free(x, y, w, h, margin=0.25):
    x1, y1, x2, y2 = x - w/2 - margin, y - h/2 - margin, x + w/2 + margin, y + h/2 + margin
    if x1 < bb.GetLeft()/MM + 1.0 or x2 > bb.GetRight()/MM - 1.0 or y1 < bb.GetTop()/MM + 1.0 or y2 > bb.GetBottom()/MM - 1.0:
        return False
    for bx1, by1, bx2, by2 in occupied:
        if x1 < bx2 and x2 > bx1 and y1 < by2 and y2 > by1:
            return False
    return True

def find_free(tx, ty, w, h, max_r=16.0, step=0.4):
    best, best_d = None, 1e9
    n = int(max_r / step)
    for ix in range(-n, n + 1):
        for iy in range(-n, n + 1):
            x = round(tx + ix * step, 2)
            y = round(ty + iy * step, 2)
            d = (x - tx) ** 2 + (y - ty) ** 2
            if d >= best_d:
                continue
            if is_free(x, y, w, h):
                best_d = d
                best = (x, y)
    if best is None:
        raise RuntimeError(f'No free slot near ({tx},{ty}) for {w}x{h}')
    return best

# New parts: (ref, target_x, target_y, rot_deg)
new_plan = [
    # SCH-003 NRST pull-ups
    ('R67', 28.0, 28.8, 0),
    ('R68', 59.5, 28.8, 0),
    ('R69', 89.0, 28.8, 0),
    # SCH-008 INA226 ALERT pull-ups + MCU series resistors
    ('R70', 21.0, 19.0, 0),
    ('R71', 53.5, 19.0, 0),
    ('R72',  6.5, 38.5, 0),
    ('R73', 37.0, 38.5, 0),
    # SCH-008 VDDA/VREF+ filters
    ('FB1',  6.5, 47.0, 0),
    ('C108', 6.5, 49.0, 0),
    ('C109', 6.5, 51.0, 0),
    ('FB2', 37.0, 47.0, 0),
    ('C110',37.0, 49.0, 0),
    ('C111',37.0, 51.0, 0),
    ('FB3', 67.5, 47.0, 0),
    ('C112',67.5, 49.0, 0),
    ('C113',67.5, 51.0, 0),
    # SCH-007 External ESD/TVS
    ('D2',  14.5, 80.5, 0),
    ('D3',  25.5, 80.5, 0),
    ('D7',  42.0, 80.5, 0),
    ('D8',  47.0, 80.5, 0),
    ('D4',  56.0, 80.5, 0),
    ('D5',  63.5, 80.5, 0),
    ('D6',  78.0, 80.5, 0),
]

print('\n=== Placing 23 new footprints ===')
for ref, tx, ty, rot in new_plan:
    meta = comp_meta[ref]
    lib, fpname = meta['footprint'].split(':', 1)
    fp = pcbnew.FootprintLoad(f'{FP_ROOT}\\{lib}.pretty', fpname)
    fp.SetReference(ref)
    fp.SetValue(meta['value'])
    fp.SetFPID(pcbnew.LIB_ID(lib, fpname))
    fp.SetOrientationDegrees(rot)
    # Hide value silkscreen, keep ref clean & small (0.8mm)
    fp.Value().SetVisible(False)
    ref_txt = fp.Reference()
    ref_txt.SetTextSize(pcbnew.VECTOR2I(int(0.8*MM), int(0.8*MM)))
    ref_txt.SetTextThickness(int(0.15*MM))
    ref_txt.SetVisible(False)  # Avoid crowding silkscreen on dense 96x90mm board; visible in Fab layer
    # Find courtyard size
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    c = fp_crt(fp)
    w, h = c[2] - c[0], c[3] - c[1]
    px, py = find_free(tx, ty, w, h)
    fp.SetPosition(pcbnew.VECTOR2I(int(px*MM), int(py*MM)))
    # Assign nets
    for pad in fp.Pads():
        pn = pad.GetNumber()
        key = (ref, pn)
        if key in pad_nets:
            nn = pad_nets[key]
            pad.SetNet(get_or_create_net(nn))
    if meta['mpn']:
        fp.SetField('MPN', meta['mpn'])
    board.Add(fp)
    occupied.append(fp_crt(fp))
    print(f'  {ref:4s} ({meta["value"]:11s}, {fpname:18s}) placed at ({px:5.2f}, {py:5.2f}) size={w:.2f}x{h:.2f}')

pcbnew.SaveBoard(PCB_PATH, board)
print('\nSaved staged candidate PCB successfully!')
