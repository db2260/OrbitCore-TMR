import re, pathlib

CAND = pathlib.Path('.copperpilot/tmp/staging/high-med-fixes/candidate')

prefix_re = re.compile(r'C:\\\\Users\\\\test1\\\\AppData\\\\Local\\\\Programs\\\\KiCad\\\\10\.0\\\\share\\\\kicad\\\\symbols\\\\')
for fn in ['mcu_a.kicad_sch', 'mcu_b.kicad_sch', 'mcu_c.kicad_sch', 'power.kicad_sch', 'buses.kicad_sch', 'logic.kicad_sch']:
    p = CAND / fn
    t = p.read_text(encoding='utf-8')
    n = len(prefix_re.findall(t))
    t2 = prefix_re.sub('', t)
    # Also fix (hide yes) -> hide in our added global_label Intersheetrefs if KiCad 10 cares? No, KiCad 10 accepts both, let's leave and verify
    # Check if 'C:\\' remains anywhere
    rem = re.findall(r'C:\\+[^\s"\)]+', t2)
    p.write_text(t2, encoding='utf-8')
    print(f'{fn}: stripped {n} Windows lib_id prefixes, remaining={rem[:3]}')
