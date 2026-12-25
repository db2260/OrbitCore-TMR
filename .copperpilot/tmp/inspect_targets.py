import re, pathlib

def find_label_near(fn, x, y, tol=1.0):
    t = pathlib.Path(fn).read_text(encoding='utf-8')
    hits = []
    for m in re.finditer(r'\(global_label\s+"([^"]+)"[\s\S]*?\(at\s+([\d.-]+)\s+([\d.-]+)', t):
        lx, ly = float(m.group(2)), float(m.group(3))
        if abs(lx - x) < tol and abs(ly - y) < tol:
            hits.append((m.group(1), lx, ly))
    ncs = []
    for m in re.finditer(r'\(no_connect\s+\(at\s+([\d.-]+)\s+([\d.-]+)\)', t):
        nx, ny = float(m.group(1)), float(m.group(2))
        if abs(nx - x) < tol and abs(ny - y) < tol:
            ncs.append((nx, ny))
    return hits, ncs

for fn, desc, pts in [
    ('mcu_a.kicad_sch', 'U18 PE4/VREF+/VDDA', [(54.61, 68.58), (54.61, 111.76), (54.61, 114.3)]),
    ('mcu_b.kicad_sch', 'U24 PE4/VREF+/VDDA', [(55.88, 74.93), (55.88, 118.11), (55.88, 120.65)]),
    ('mcu_c.kicad_sch', 'U30 VREF+/VDDA', [(55.88, 114.3), (55.88, 116.84)]),
    ('power.kicad_sch', 'U2/U4 ALERT', [(52.07, 73.66), (52.07, 134.62)]),
]:
    print(f'=== {fn}: {desc} ===')
    for x, y in pts:
        print(f'  ({x},{y}):', find_label_near(fn, x, y))

# Also print sheet max Y for each sheet so we place new blocks in open space cleanly
print('\n=== Sheet occupied Y ranges ===')
for fn in ['mcu_a.kicad_sch', 'mcu_b.kicad_sch', 'mcu_c.kicad_sch', 'power.kicad_sch', 'buses.kicad_sch', 'logic.kicad_sch']:
    t = pathlib.Path(fn).read_text(encoding='utf-8')
    ys = [float(m.group(2)) for m in re.finditer(r'\(symbol\s+\(lib_id[^\)]+\)\s+\(at\s+([\d.-]+)\s+([\d.-]+)', t)]
    xs = [float(m.group(1)) for m in re.finditer(r'\(symbol\s+\(lib_id[^\)]+\)\s+\(at\s+([\d.-]+)\s+([\d.-]+)', t)]
    if xs:
        print(f'  {fn}: X=[{min(xs):.1f}..{max(xs):.1f}], Y=[{min(ys):.1f}..{max(ys):.1f}]')
    paper = re.search(r'\(paper\s+"([^"]+)"\)', t)
    print(f'    paper={paper.group(1) if paper else "unknown"}')
