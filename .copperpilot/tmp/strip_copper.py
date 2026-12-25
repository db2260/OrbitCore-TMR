p = '.copperpilot/tmp/staging/orbitcore-pcb-01/candidate/OrbitCore-TMR.kicad_pcb'
lines = open(p, 'r', encoding='utf-8').read().splitlines()
out = []
removed = 0
i = 0
while i < len(lines):
    l = lines[i].lstrip()
    if l.startswith('(segment') or l.startswith('(via'):
        d = lines[i].count('(') - lines[i].count(')')
        while d > 0 and i + 1 < len(lines):
            i += 1
            d += lines[i].count('(') - lines[i].count(')')
        removed += 1
    else:
        out.append(lines[i])
    i += 1
open(p, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print(f'Removed {removed} segment/via blocks cleanly.')
