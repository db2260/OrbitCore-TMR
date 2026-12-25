import xml.etree.ElementTree as ET

tree = ET.parse('.copperpilot/tmp/review-netlist.xml')
root = tree.getroot()

comps = {}
for c in root.findall('./components/comp'):
    ref = c.attrib['ref']
    val = c.findtext('value') or ''
    fp = c.findtext('footprint') or ''
    comps[ref] = (val, fp)

nets = {}
netmap = {}
for net in root.findall('./nets/net'):
    nname = net.attrib['name']
    nodes = [(n.attrib['ref'], n.attrib['pin'], n.attrib.get('pinfunction', '')) for n in net.findall('node')]
    nets[nname] = nodes
    for r, p, pf in nodes:
        netmap[(r, p)] = nname

print("=== 1. VOTER / ARBITER LOGIC TRUTH TABLE ===")
def eval_logic(va_b, va_c, vb_a, vb_c, vc_a, vc_b):
    en_a = int(not (vb_a and vc_a))
    en_b = int(not (va_b and vc_b))
    en_c = int(not (va_c and vb_c))
    kill_a = int(not (en_a and en_a))
    kill_b = int(not (en_b and en_b))
    kill_c = int(not (en_c and en_c))
    oe_b_n = int(not (kill_a and en_b))
    oe_c_n = int(not (kill_a and kill_b))
    drv_b = int(not (oe_b_n and oe_b_n))
    drv_c = int(not (oe_c_n and oe_c_n))
    return en_a, en_b, en_c, kill_a, kill_b, kill_c, int(not kill_a), int(not oe_b_n), int(not oe_c_n), drv_b, drv_c

cases = [
    ("All healthy (no kill votes)", (0,0,0,0,0,0)),
    ("A voted dead by B+C",         (0,0,1,0,1,0)),
    ("B voted dead by A+C",         (1,0,0,0,0,1)),
    ("C voted dead by A+B",         (0,1,0,1,0,0)),
    ("A & B voted dead",            (1,0,1,0,1,1)),
    ("ALL 3 voted dead (byz/fault)",(1,1,1,1,1,1)),
    ("Single dissent (only B kills A)", (0,0,1,0,0,0)),
]
print(f"{'Case':<34} EN(A,B,C) KILL(A,B,C) SPI_ACT(A,B,C) I2C_DRV(B,C)")
for label, args in cases:
    en_a, en_b, en_c, ka, kb, kc, sa, sb, sc, db, dc = eval_logic(*args)
    print(f"{label:<34} ({en_a},{en_b},{en_c})   ({ka},{kb},{kc})     ({sa},{sb},{sc})        ({db},{dc})")

print("\n=== 2. CHECK 2-of-3 CMD_OUT VOTER ===")
for ca in (0, 1):
    for cb in (0, 1):
        for cc in (0, 1):
            ab = ca & cb
            bc = cb & cc
            c_a = cc & ca
            out = (ab | bc) | c_a
            maj = int((ca + cb + cc) >= 2)
            assert out == maj, f"Mismatch at {ca},{cb},{cc}"
print("CMD_OUT voter matches 2-of-3 majority for all 8 input states (OK).")

print("\n=== 3. CHECK CROSS-MCU UART LINKS ===")
uarts = ['U18', 'U24', 'U30']
for u in uarts:
    print(u, "PD8(55):", netmap[(u,'55')], "PD9(56):", netmap[(u,'56')],
             "PD5(86):", netmap[(u,'86')], "PD6(87):", netmap[(u,'87')])
for r in ['R19','R20','R30','R31','R41','R42']:
    print(r, comps[r][0], "1:", netmap[(r,'1')], "2:", netmap[(r,'2')])

print("\n=== 4. CHECK POWER CALCULATIONS ===")
# TPS26600 UVLO/OVP (V_REF = 1.19V..1.21V, typ 1.20V)
R1, R2, R3 = 787e3, 127e3, 88.7e3
for vref in (1.19, 1.20, 1.21):
    v_uv = vref * (R1 + R2 + R3) / (R2 + R3)
    v_ov = vref * (R1 + R2 + R3) / R3
    print(f"TPS26600 (Vref={vref:.2f}V): UVLO={v_uv:.2f}V, OVP={v_ov:.2f}V")
# TPS26600 ILIM: I_LIM = 12000 / R_ILIM (approx, R=12k -> 1.0A)
print(f"TPS26600 ILIM (R4=12k): ~{12000/12000:.2f} A")
# TPS62933 VOUT (V_REF = 0.8V)
print(f"TPS62933 5V (R11=52.3k, R12=10k): {0.8*(1+52.3/10):.3f} V")
print(f"TPS62933 3V3 (R13=31.6k, R14=10k): {0.8*(1+31.6/10):.3f} V")
# INA226 shunt (R5=50mOhm, max Vshunt=81.92mV)
print(f"INA226 (R5=50mOhm): I_fullscale = {81.92/50:.3f} A, P_at_1A = {1**2*0.05:.3f} W")
# Crystal CL = (C1*C2)/(C1+C2) + Cstray
c_load = (27*27)/(27+27)
print(f"XTAL 8MHz (27pF, 27pF): C_series={c_load:.1f}pF, +3..5pF stray -> {c_load+3:.1f}..{c_load+5:.1f}pF")

print("\n=== 5. CHECK POWER SUPPLY OF U36/U38/U40 (TCA9517A) AND U2/U4 (INA226) ===")
for u in ['U2','U4','U36','U38','U40']:
    print(u, {p: netmap[(u,p)] for p in sorted([k[1] for k in netmap if k[0]==u], key=int)})

print("\n=== 6. CHECK UNCONNECTED/MISSING-PULL NETS & R64/R65 ===")
for r in ['R64','R65','R61','R62','R63','R66','R28','R39','R50','R29','R40','R51','R52','R55','R58']:
    print(r, comps[r], "1:", netmap[(r,'1')], "2:", netmap[(r,'2')])
print("Single-node nets (excluding unconnected-*):")
for nn, nodes in sorted(nets.items()):
    if not nn.startswith('unconnected-') and len(nodes) == 1:
        print("  SINGLE:", nn, nodes)
