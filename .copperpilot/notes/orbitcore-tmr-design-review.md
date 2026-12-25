# Design Review: OrbitCore-TMR

**Scope:** Non-mutating schematic, netlist, datasheet, and live-PCB DRC review of `OrbitCore-TMR.kicad_sch` (6 sub-sheets, 234 schematic components, 389 nets) and `OrbitCore-TMR.kicad_pcb` (4-layer, 238 footprints).

**Verification runs (KiCad 10.0.1):**
- Netlist export: `.copperpilot/tmp/review-netlist.xml` (234 components, 389 nets)
- Schematic ERC: `.copperpilot/tmp/erc-run-8ef463ae52fc.json` (0 errors, 234 `lib_symbol_issues` warnings — missing `obc` library table entry)
- Live PCB DRC (with `--schematic-parity`): `.copperpilot/tmp/review-drc-live.json` (13 `unconnected_items` errors, 2 `copper_sliver` warnings, 4 `extra_footprint` parity warnings for `H1`–`H4`)

---

## 1. What Is Done Well

| Area | Verification |
|---|---|
| **Cross-MCU UART ring** (`U18`, `U24`, `U30`) | All 3 links cross `TX -> RX` through 1 kΩ series resistors (`R19/R20/R30/R31/R41/R42`). Valid `STM32H743VI` AF7 pins: `PD8 (USART3_TX)`, `PD9 (USART3_RX)`, `PD5 (USART2_TX)`, `PD6 (USART2_RX)`. |
| **2-of-3 Critical Command Voter** (`U44`, `U45`) | Verified across all 8 input states: exact majority `CMD_OUT = (A·B) + (B·C) + (C·A)`. `R66` (100 kΩ) pulls `CMD_OUT` down to keep it defined at reset. |
| **TMR Health Voter & Bus Arbiter** (`U41`–`U43`) | Truth table verified: single dissent cannot kill an MCU; killing A hands SPI (`OE_B_N`) and I2C (`DRV_B`) to B; killing A+B hands both to C. `TCAN330` `SHDN` (active-HIGH) driven by `KILL_x`; `74LVC125A` `OE` (active-LOW) driven by `KILL_A`/`OE_B_N`/`OE_C_N`; `TCA9517A` `EN` (active-HIGH) driven by `EN_A`/`DRV_B`/`DRV_C`. |
| **Redundant Ideal-Diode ORing** (`U6`, `U8`, `U10`, `U12`, `U14`, `U16`) | `LM66100` `CE` (pin 3) tied to `VOUT` (pin 6) matches TI SLVSF29's documented automatic ideal-diode ORing configuration for reverse-current protection across redundant A/B rails (`+5V`, `+3V3`, `+1V8`). |
| **eFuse Programming** (`U1`, `U3` — `TPS26600`) | 3-resistor ladder (`787k` / `127k` / `88.7k`) sets `UVLO ≈ 5.58 V` (5.53–5.62 V) and `OVP ≈ 13.57 V` (13.45–13.68 V) for the 6–12 V input. `R4`/`R9` = 12 kΩ sets `I_LIM ≈ 1.0 A`. `C_dVdT`, `R_OVP`, and `R_ILIM` properly return to `RTN` (not `GND`). |
| **Buck Feedback Dividers** (`U5/U7/U11/U13` — `TPS62933`) | `52.3k / 10k` -> **4.984 V** (5 V rails); `31.6k / 10k` -> **3.328 V** (3.3 V rails) for `V_FB = 0.8 V`. |
| **Current Monitors** (`U2`, `U4` — `INA226`) | Distinct I2C addresses (`0x40` and `0x41`). `IN+` on supply side (`EF_x`), `IN-` and `VBUS` on load side (`VP_x`). 50 mΩ shunt gives `1.638 A` full-scale (`0.05 W` at 1 A). |
| **STM32H743VI Pinout & VCAP** | LQFP-100 pinout verified: `VCAP` on pins 48 & 73 with 2.2 µF each, `VSSA`/`VREF+`/`VDDA` on 19/20/21, `BOOT0` on 94 with 10 kΩ pull-down, `FDCAN1` (`PD0/PD1`, AF9), `FDCAN2` (`PB5/PB6`, AF9), `SPI1` (`PA4–PA7` to MRAM), `SPI2` (`PB12–PB15` to payload), `I2C1` (`PB7/PB8`, AF4), `SWD` (`PA13/PA14`). |
| **MRAM & Shared Bus Conditioning** | `MR25H40` (`U20/U26/U32`) has `CS` pulled up (10 kΩ) and `WP`/`HOLD` tied high to `VMCU_x`. Both sides of `TCA9517A` have 4.7 kΩ pull-ups, `BUS_CS` has 10 kΩ pull-up, and `BUS_MISO` has 1 kΩ series isolation resistors. |
| **PCB Cleanliness (non-routing)** | Live `OrbitCore-TMR.kicad_pcb` has `0` `shorting_items`, `0` `clearance`, `0` `track_width`, `0` `courtyards_overlap`, and `0` `silk_overlap` violations. |

---

## 2. Prioritized Fix List

| ID | Severity | Classification | Location | Issue & Mechanism | Recommendation |
|---|---|---|---|---|---|
| **PCB-001** | **CRITICAL** | **FIXED & VERIFIED** | `OrbitCore-TMR.kicad_pcb` | All 13 prior unconnected items and 2 `copper_sliver` warnings resolved (`0` errors, `0` unconnected, `0` slivers). | Complete (`.copperpilot/tmp/drc-primary-after-hm.json`). |
| **SCH-001** | **HIGH** | VERIFIED / DATASHEET CORRECTION | `U1`, `U3` (`TPS26600`) | **Corrected per TI SLVSDG2:** `MODE` (pin 6) open is a valid, documented configuration (circuit-breaker with auto-retry; 402 kΩ to `RTN` selects latch-off). Thermal pad (pin 17) is already connected to `RTN_A`/`RTN_B`. Only `SHDN` (pin 7) remains open (`no_connect`). | No urgent fix required for `MODE` or pad 17. Optionally add a pull-up or external shutdown control for `SHDN` if deterministic fault reset is needed. |
| **SCH-002** | **HIGH** | VERIFIED / DATASHEET CORRECTION | `U5`, `U7`, `U11`, `U13` (`TPS62933`) | **Critical correction per TI SLUSEA4:** `EN` (pin 2) has an **internal pull-up current source**, so leaving it open enables the device. **`EN` max recommended voltage is 5.5 V (abs max 6 V)** — tying `EN` directly to `VP_x` (6–12 V) would **damage** the regulator. | Do **not** tie `EN` to `VP_x`. Leave `EN` open (current safe config) or use a resistor divider keeping `V_EN <= 5.5 V` at `V_IN(max)` if UVLO control is desired. |
| **SCH-003** | **HIGH** | **FIXED & VERIFIED** | `U19`, `U25`, `U31` (`TPS3828-33`) | Added 3× external `10 kΩ` 0603 pull-up resistors (`R67` -> `A_NRST`/`VMCU_A`, `R68` -> `B_NRST`/`VMCU_B`, `R69` -> `C_NRST`/`VMCU_C`). `MPN: RC0603FR-0710KL`. | Complete (placed on `F.Cu` near `U19`/`U25`/`U31`, routed, ERC/DRC/parity clean). |
| **SCH-004** | **HIGH** | **FIXED & VERIFIED** | `R27`, `R38`, `R49` (`U17`, `U23`, `U29` — `TPS2553`) | Was `100k` (~238–267 mA limit). **Updated to `49.9k`** on `mcu_a.kicad_sch`, `mcu_b.kicad_sch`, `mcu_c.kicad_sch`, and `OrbitCore-TMR.kicad_pcb`. Per TI SLVS841, `R_ILIM = 49.9 kΩ` sets **490 mA min / 520 mA typ / 550 mA max** at `T_J = 25°C`. | Complete (ERC: 0 errors; PCB footprint Value updated to `49.9k`). |
| **SCH-005** | **MEDIUM** | **CONFIRMED — NO CHANGE** | `U42` (`74LVC00`) | **User-confirmed design decision:** Keep `U42` (`74LVC00`) unchanged so MCU C stays enabled on the shared bus as a **last-resort failover** if `EN_A=EN_B=EN_C=0`. | Documented; no schematic or PCB edit. |
| **SCH-006** | **MEDIUM** | **FIXED & VERIFIED** | `R64`, `R65` (`buses.kicad_sch`) | **Set KiCad `dnp = true` attribute** on both schematic symbols (`(dnp yes)`) and PCB footprints (`(attr smd dnp)`). | Complete (automated BOM/CPL exports will now exclude `R64`/`R65`). |
| **SCH-007** | **MEDIUM** | **FIXED & VERIFIED** | `J5`–`J8` (`buses.kicad_sch`, `logic.kicad_sch`) | Added ESD/TVS protection at **external connectors only** (`J2`–`J4` internal SWD unchanged): `D2` (`NUP2105L`, `SOT-23`) at `J5` (`CANA_H/L`), `D3` (`NUP2105L`, `SOT-23`) at `J6` (`CANB_H/L`), `D4` (`SRV05-4`, `SOT-23-6`) on `BUS_CS/SCK/MOSI/MISO`, `D5` (`SRV05-4`, `SOT-23-6`) on `BUS_SCL/SDA` (spares NC, `VP=+3V3`), `D7` (`PESD5V0S1BA`, `D_SOD-323`) on `+5V`, `D8` (`PESD3V3L1BA`, `D_SOD-323`) on `+1V8`, and `D6` (`PESD3V3L1BA`, `D_SOD-323`) on `J8` (`CMD_OUT`). | Complete. **Verify exact `NUP2105LT1G` ordering datasheet revision before ordering** (SOT-23 Case 318 Style 27 vs common-node diagram). |
| **SCH-008** | **MEDIUM** | **FIXED & VERIFIED** | `U18`, `U24`, `U30`, `U2`, `U4` | Split `VREF+`/`VDDA` (pins 20/21) onto filtered `A_VDDA`/`B_VDDA`/`C_VDDA` via `FB1`/`FB2`/`FB3` (`BLM18PG600SN1D`, `600R@100MHz`) + `1 µF` (`C108`/`C110`/`C112`) + `100 nF` (`C109`/`C111`/`C113`). Connected `U2.3` (`ALERT_A_N`) and `U4.3` (`ALERT_B_N`) with `10 kΩ` pull-ups to `+3V3` (`R70`/`R71`) and `1 kΩ` fault-isolation series resistors (`R72`/`R73`) to `U18.3` (`PE4`, FT) and `U24.3` (`PE4`, FT). Old `VMCU_x` -> `VDDA` vias removed. | Complete (placed on `F.Cu`, routed, zones refilled, DRC/ERC/parity clean). |
| **SCH-009** | **LOW** | CONVENTION | All sheets (`obc` library) | **234 `lib_symbol_issues` ERC warnings:** symbol library `obc` is not in the active `sym-lib-table` (embedded symbols still export netlists cleanly, but library updates are broken). | Register the `obc` library in `sym-lib-table` if it exists, or migrate symbols to a project-local library. |
| **SCH-010** | **LOW** | DOCUMENTATION | All 234 symbols | **Missing `MPN` and `Datasheet` fields** across the schematic, blocking automated BOM/CPL verification and exact part-number checks (notably `Y1`–`Y3` Abracon ABM3 8 MHz crystal `CL`). | Populate exact MPNs on all BOM items. Confirm `Y1`–`Y3` specifies `CL ≈ 18 pF` to match the `27 pF`/`27 pF` load caps (`13.5 pF + 3–5 pF stray`). |
| **SCH-011** | **LOW** | CONVENTION | `OrbitCore-TMR.kicad_pcb` & `.kicad_sch` | 4 `extra_footprint` parity warnings for mounting holes `H1`–`H4`; all 6 schematic sheets use **0 wires** (global-label-only netlist style). | Optionally add `H1`–`H4` mechanical symbols to the schematic for clean parity, and add wires/module frames for readability when revising. |

---

## 3. Evidence Consulted
- **TI TPS26600** (SLVSDG2) — 60 V, 2 A eFuse pinout, `UVLO`/`OVP` 3-resistor ladder, `ILIM`, `MODE`/`SHDN`/`RTN`/`IMON`
- **TI TPS62933** — SOT-583-8 pinout, `V_FB = 0.8 V`, `RT` floating = 500 kHz, `EN` handling
- **TI LM66100** (SLVSF29) — SC-70/DCK pinout, `CE` active-LOW ideal-diode ORing with `CE = VOUT`
- **TI TPS2553** (SLVS841) — `I_OS` equation for `R_ILIM = 100 kΩ` (~238–267 mA)
- **TI TPS3828-33** (SLVS165) — open-drain `RESET`, `MR` pull-up requirement
- **TI TCAN330** (SLLSEM8) — `SHDN` (pin 5, active-HIGH) and `S` (pin 8, active-HIGH silent mode)
- **TI TCA9517A** — VSSOP-8 pinout, `VCCA <= VCCB`, external pull-ups, `EN` active-HIGH
- **TI INA226** — VSSOP-10 pinout, address strapping (`A1/A0`), `IN+`/`IN-`/`VBUS`, 81.92 mV full-scale shunt
- **Everspin MR25H40** — DFN-8 pinout, `WP`/`HOLD` tie-high
- **ST STM32H743VI** (DS12110) — LQFP-100 pinout, `VCAP` (2× 2.2 µF on pins 48/73), `AF4`/`AF5`/`AF7`/`AF9` mappings

*Updated after completing the approved high/medium fixes plan (`SCH-003`, `SCH-005` confirmed, `SCH-007`, `SCH-008`). Primary ERC: **0 errors**, **234 pre-existing `obc` `lib_symbol_issues` warnings** (`.copperpilot/tmp/erc-primary-after-hm.json`). Primary DRC + schematic parity: **0 errors**, **0 unconnected items**, **0 schematic-parity issues**, **0 `copper_sliver` warnings**, 234 cosmetic silkscreen warnings (`117 silk_over_copper`, `114 silk_overlap`, `3 silk_edge_clearance`) (`.copperpilot/tmp/drc-primary-after-hm.json`). Total board parts: 261 footprints (238 prior + 23 new SMD on `F.Cu`).*
