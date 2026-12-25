import re, pathlib

pcb = pathlib.Path('.copperpilot/tmp/staging/high-med-fixes/candidate/OrbitCore-TMR.kicad_pcb').read_text(encoding='utf-8')

# Parse top-level footprints with at/ref/pads summary
fps = []
pos = 0
while True:
    i = pcb.find('\n\t(footprint "', pos)
    if i < 0:
        break
    # find matching closing paren
    depth = 0
    j = i + 1
    in_str = False
    esc = False
    while j < len(pcb):
        ch = pcb[j]
        if esc:
            esc = False
        elif ch == '\\':
            esc = True
        elif ch == '"':
            in_str = not in_str
        elif not in_str:
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
                if depth == 0:
                    break
        j += 1
    blk = pcb[i+1:j+1]
    pos = j + 1
    rm = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', blk)
    am = re.search(r'\(at\s+([\d.-]+)\s+([\d.-]+)(?:\s+([\d.-]+))?\)', blk)
    if rm and am:
        ref = rm.group(1)
        x, y = float(am.group(1)), float(am.group(2))
        rot = float(am.group(3)) if am.group(3) else 0.0
        fps.append((ref, x, y, rot))

fp_map = {r: (x, y, rot) for r, x, y, rot in fps}
print(f'Total footprints: {len(fps)}')
for target in ['U18','U19','U24','U25','U30','U31','U2','U4','J5','J6','J7','J8','C53','C71','C89']:
    print(f'  {target}: {fp_map.get(target)}')
