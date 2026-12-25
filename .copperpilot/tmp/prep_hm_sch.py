import re, pathlib

CAND = pathlib.Path('.copperpilot/tmp/staging/high-med-fixes/candidate')

def remove_nc(fn, targets):
    p = CAND / fn
    txt = p.read_text(encoding='utf-8')
    removed = 0
    for tx, ty in targets:
        # Match full (no_connect (at X Y) (uuid "..."))
        pat = re.compile(
            r'\n?\s*\(no_connect\s+\(at\s+' + f'{tx:g}' + r'(?:\.0+)?\s+' + f'{ty:g}' + r'(?:\.0+)?\)\s*\(uuid\s+"[^"]+"\)\s*\)'
        )
        m = pat.search(txt)
        if not m:
            # try exact string with regex float match
            pat2 = re.compile(r'\n?\s*\(no_connect\s+\(at\s+([\d.-]+)\s+([\d.-]+)\)\s*\(uuid\s+"[^"]+"\)\s*\)')
            for m2 in pat2.finditer(txt):
                if abs(float(m2.group(1)) - tx) < 0.05 and abs(float(m2.group(2)) - ty) < 0.05:
                    txt = txt[:m2.start()] + txt[m2.end():]
                    removed += 1
                    break
        else:
            txt = txt[:m.start()] + txt[m.end():]
            removed += 1
    p.write_text(txt, encoding='utf-8')
    print(f'{fn}: removed {removed}/{len(targets)} no_connects')

def rename_global_label_at(fn, tx, ty, old_name, new_name):
    p = CAND / fn
    txt = p.read_text(encoding='utf-8')
    pat = re.compile(
        r'(\(global_label\s+")' + re.escape(old_name) + r'("[\s\S]*?\(at\s+([\d.-]+)\s+([\d.-]+))'
    )
    hits = 0
    out = []
    pos = 0
    for m in pat.finditer(txt):
        lx, ly = float(m.group(3)), float(m.group(4))
        if abs(lx - tx) < 0.05 and abs(ly - ty) < 0.05:
            out.append(txt[pos:m.start()])
            out.append(m.group(1) + new_name + m.group(2))
            pos = m.end()
            hits += 1
    out.append(txt[pos:])
    if hits != 1:
        raise RuntimeError(f'{fn}: expected 1 match for {old_name} at ({tx},{ty}), got {hits}')
    p.write_text(''.join(out), encoding='utf-8')
    print(f'{fn}: renamed {old_name} -> {new_name} at ({tx},{ty})')

remove_nc('mcu_a.kicad_sch', [(54.61, 68.58)])
remove_nc('mcu_b.kicad_sch', [(55.88, 74.93)])
remove_nc('power.kicad_sch', [(52.07, 73.66), (52.07, 134.62)])

rename_global_label_at('mcu_a.kicad_sch', 54.61, 111.76, 'VMCU_A', 'A_VDDA')
rename_global_label_at('mcu_a.kicad_sch', 54.61, 114.30, 'VMCU_A', 'A_VDDA')
rename_global_label_at('mcu_b.kicad_sch', 55.88, 118.11, 'VMCU_B', 'B_VDDA')
rename_global_label_at('mcu_b.kicad_sch', 55.88, 120.65, 'VMCU_B', 'B_VDDA')
rename_global_label_at('mcu_c.kicad_sch', 55.88, 114.30, 'VMCU_C', 'C_VDDA')
rename_global_label_at('mcu_c.kicad_sch', 55.88, 116.84, 'VMCU_C', 'C_VDDA')
