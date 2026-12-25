import shutil, pathlib

stage = pathlib.Path('.copperpilot/tmp/staging/high-med-fixes')
if stage.exists():
    shutil.rmtree(stage)

files = [
    'OrbitCore-TMR.kicad_pro',
    'OrbitCore-TMR.kicad_sch',
    'OrbitCore-TMR.kicad_pcb',
    'OrbitCore-TMR.kicad_dru',
    'buses.kicad_sch',
    'logic.kicad_sch',
    'mcu_a.kicad_sch',
    'mcu_b.kicad_sch',
    'mcu_c.kicad_sch',
    'power.kicad_sch',
]
for sub in ('baseline', 'candidate'):
    d = stage / sub
    d.mkdir(parents=True, exist_ok=True)
    for fn in files:
        shutil.copy2(fn, d / fn)

print('Staged successfully:', sorted(p.name for p in (stage / 'candidate').iterdir()))
