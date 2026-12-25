import pathlib, uuid

CAND = pathlib.Path('.copperpilot/tmp/staging/high-med-fixes/candidate')

def make_global_label(name, x, y, rot=0):
    justify = 'left' if rot in (0, 90) else 'right'
    uid = str(uuid.uuid4())
    return f'''
	(global_label "{name}"
		(shape bidirectional)
		(at {x:g} {y:g} {rot})
		(fields_autoplaced yes)
		(effects
			(font
				(size 1.27 1.27)
			)
			(justify {justify})
		)
		(uuid "{uid}")
		(property "Intersheetrefs" "${{INTERSHEET_REFS}}"
			(at {x:g} {y:g} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
	)'''

additions = {
    'mcu_a.kicad_sch': [
        ('GND', 317.5, 118.11, 270),
        ('GND', 342.9, 118.11, 270),
    ],
    'mcu_b.kicad_sch': [
        ('GND', 317.5, 118.11, 270),
        ('GND', 342.9, 118.11, 270),
    ],
    'mcu_c.kicad_sch': [
        ('GND', 317.5, 118.11, 270),
        ('GND', 342.9, 118.11, 270),
    ],
    'power.kicad_sch': [
        ('+3V3', 453.39, 63.5, 180),
        ('+3V3', 453.39, 127.0, 180),
    ],
    'buses.kicad_sch': [
        ('GND', 266.7, 195.58, 270),
        ('GND', 317.5, 195.58, 270),
        ('GND', 266.7, 254.0, 270),
        ('+3V3', 266.7, 228.6, 90),
        ('GND', 342.9, 254.0, 270),
        ('+3V3', 342.9, 228.6, 90),
        ('+5V', 262.89, 292.1, 180),
        ('GND', 270.51, 292.1, 0),
        ('+1V8', 313.69, 292.1, 180),
        ('GND', 321.31, 292.1, 0),
    ],
    'logic.kicad_sch': [
        ('GND', 181.61, 280.67, 0),
    ],
}

for fn, items in additions.items():
    p = CAND / fn
    txt = p.read_text(encoding='utf-8')
    # Insert just before final closing ')' of the schematic
    idx = txt.rfind(')')
    if idx < 0:
        raise RuntimeError(f'No closing paren in {fn}')
    block = ''.join(make_global_label(n, x, y, r) for n, x, y, r in items) + '\n'
    p.write_text(txt[:idx] + block + txt[idx:], encoding='utf-8')
    print(f'{fn}: added {len(items)} rail global labels')
