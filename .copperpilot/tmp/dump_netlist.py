import xml.etree.ElementTree as ET

tree = ET.parse('.copperpilot/tmp/review-netlist.xml')
root = tree.getroot()

comps = {}
for c in root.findall('./components/comp'):
    ref = c.attrib['ref']
    val = c.findtext('value') or ''
    fp = c.findtext('footprint') or ''
    ls = c.find('libsource')
    part = ls.attrib.get('part', '') if ls is not None else ''
    comps[ref] = (val, part, fp)

netmap = {}
for net in root.findall('./nets/net'):
    nname = net.attrib['name']
    for node in net.findall('node'):
        r = node.attrib['ref']
        p = node.attrib['pin']
        pf = node.attrib.get('pinfunction', '')
        pt = node.attrib.get('pintype', '')
        netmap[(r, p)] = (nname, pf, pt)

targets = [
    'U1','U2','U3','U4','U5','U6','U7','U8','U9','U10','U11','U12','U13','U14','U15','U16',
    'U17','U18','U19','U20','U21','U22',
    'U35','U36','U37','U38','U39','U40',
    'U41','U42','U43','U44','U45',
    'J1','J2','J3','J4','J5','J6','J7','J8'
]
for ref in targets:
    val, part, fp = comps.get(ref, ('', '', ''))
    print(f'=== {ref} ({val}, {fp}) ===')
    pins = sorted([(p, info) for (r, p), info in netmap.items() if r == ref],
                  key=lambda x: int(x[0]) if x[0].isdigit() else 999)
    for p, (nn, pf, pt) in pins:
        if nn.startswith('unconnected-') and part == 'STM32H743VI':
            continue
        print(f'  pin {p:>3} [{pf:>10}] ({pt:>13}) -> {nn}')
