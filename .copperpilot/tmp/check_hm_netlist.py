import xml.etree.ElementTree as ET

tree = ET.parse('.copperpilot/tmp/hm-cand-netlist.xml')
root = tree.getroot()
comps = {c.attrib['ref']: (c.findtext('value'), c.findtext('footprint')) for c in root.findall('.//components/comp')}
print(f'Total components: {len(comps)}')

new_refs = ['R67','R68','R69','R70','R71','R72','R73','FB1','FB2','FB3','C108','C109','C110','C111','C112','C113','D2','D3','D4','D5','D6','D7','D8']
print('\n=== New Components ===')
for r in new_refs:
    print(f'  {r}: {comps.get(r, "MISSING!")}')

print('\n=== Relevant Nets ===')
want = {'A_NRST','B_NRST','C_NRST','A_VDDA','B_VDDA','C_VDDA','ALERT_A_N','ALERT_B_N','A_ALERT_A_N','B_ALERT_B_N','CANA_H','CANA_L','CANB_H','CANB_L','BUS_CS','BUS_SCK','BUS_MOSI','BUS_MISO','BUS_SCL','BUS_SDA','CMD_OUT','+5V','+1V8'}
for net in root.findall('.//nets/net'):
    name = net.attrib['name'].lstrip('/')
    nodes = [f"{n.attrib['ref']}.{n.attrib['pin']}" for n in net.findall('node')]
    if name in want or any(n.split('.')[0] in new_refs for n in nodes):
        if name in want or name in ('GND', '+3V3', 'VMCU_A', 'VMCU_B', 'VMCU_C'):
            short = [nd for nd in nodes if nd.split('.')[0] in new_refs or nd.split('.')[0] in ('U18','U24','U30','U2','U4','J5','J6','J7','J8','U19','U25','U31')]
            print(f'  {net.attrib["name"]}: ({len(nodes)} nodes) -> {short}')
        else:
            print(f'  {net.attrib["name"]}: ({len(nodes)} nodes) -> {nodes}')
