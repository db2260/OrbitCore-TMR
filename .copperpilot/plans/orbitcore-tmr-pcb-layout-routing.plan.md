---
name: OrbitCore-TMR PCB Layout and Routing
overview: >-
  Complete the 4-layer PCB layout, placement, copper planes, and autorouting for OrbitCore-TMR (KiCad 10.0.1) on a 96 x
  90 mm CubeSat-style board with 4x M3 corner mounting holes and R3 mm corners. Target JLCPCB 4-layer standard rules
  with F.Cu-only SMD assembly preferred (B.Cu allowed only if congestion requires it). All mutations execute through
  staged candidate bundles with fresh baseline ERC/DRC checks before promotion.
todos:
  - id: staging-and-stackup
    content: >-
      Create fresh staged bundle, configure 4-layer stackup (F.Cu/In1.Cu/In2.Cu/B.Cu), seed default design settings, and
      apply JLCPCB 4-layer rules & netclasses
    status: open
  - id: board-outline-and-holes
    content: Draw 96 x 90 mm Edge.Cuts outline with R3 mm corners and place 4x M3 corner mounting holes with copper keepouts
    status: open
  - id: floorplan-and-connectors
    content: >-
      Place edge connectors (J1 VIN, J5/J6 CAN A/B, J7 PAYLOAD, J8 CRITICAL CMD) and SWD headers (J2-J4) aligned to
      their TMR domains
    status: open
  - id: power-stage-placement
    content: >-
      Place input protection (D1), eFuses (U1/U3), INA226 monitors (U2/U4), 4x TPS62933 buck stages (U5/U7/U11/U13 +
      L1-L4) with tight hot loops, LM66100 OR-ing (U6/U8/U10/U12/U14/U16), and TLV75518P LDOs (U9/U15)
    status: open
  - id: tmr-domains-placement
    content: >-
      Place TMR MCU domains A (U18), B (U24), and C (U30) symmetrically with local decoupling, VCAP caps, 8 MHz crystals
      (Y1-Y3), MR25H40 FRAM (U20/U26/U32), TPS3828 watchdogs, TPS2553 switches, and TCAN330 transceivers
    status: open
  - id: bus-and-voter-placement
    content: >-
      Place bus buffers/translators (U35-U40), 2-of-3 voter logic (U41-U45), and CAN termination resistors (R64/R65)
      between the TMR domains and payload/command edge
    status: open
  - id: autoroute-critical-and-power
    content: >-
      Install/run KiCad FreeRouting skill headless by net group (SW/BST/FB/OSC first, then CAN/SPI/I2C/SWD, then power
      rails, then remaining signals and TMR cross-links)
    status: open
  - id: planes-and-stitching
    content: >-
      Add In1.Cu solid GND plane, In2.Cu split power pours (+3V3, +5V, +1V8, VMCU_A/B/C, VP_A/B), and B.Cu/F.Cu local
      GND/buck pours; refill zones and inspect connectivity
    status: open
  - id: drc-dfm-and-promotion
    content: >-
      Run full KiCad DRC + schematic parity check + visual region renders, resolve violations, promote verified staged
      board, and re-verify primary files
    status: open
overall_status: done
---

# OrbitCore-TMR PCB Layout & Routing Plan

## Scope & Confirmed Decisions

- **In scope**: KiCad 10.0.1 PCB setup, 4-layer stackup, Edge.Cuts outline, mounting holes, design rules/netclasses, functional placement of all 234 footprints, net-group autorouting via FreeRouting, internal planes & power pours, zone refill, DRC/parity verification, and visual inspection.
- **Out of scope**: Schematic changes, symbol/footprint redesign (unless a strict sync/DRC blocker requires user approval), firmware, enclosure CAD, and fab ordering.
- **Confirmed constraints**:
  - **Stackup**: 4-layer — `F.Cu` (Signal), `In1.Cu` (solid `GND` plane), `In2.Cu` (`PWR` plane/pours), `B.Cu` (Signal).
  - **Board outline**: `96 x 90 mm` CubeSat PC/104-like rectangle, `R3 mm` corner radius, 4x M3 corner mounting holes (NPTH 3.2 mm drill, ~4 mm inset from edges with >= 0.5 mm copper keepout).
  - **Fabricator / Assembly**: JLCPCB 4-layer standard rules (`min_track_width >= 0.127 mm` floor, `0.15 mm` signal default, `min_clearance >= 0.127 mm` floor, `0.15 mm` default, `min_via_diameter = 0.45 mm` / `0.25 mm` drill or `0.6 / 0.3 mm` standard, `min_copper_edge_clearance = 0.5 mm`), `F.Cu`-only SMD assembly preferred (use `B.Cu` only if a specific decoupling cap or routing channel cannot clear otherwise).
- **Assumptions**:
  - Because no KiCad reference project was supplied for OrbitCore-TMR's exact mechanical envelope, coordinates below are derived from the live board's footprint courtyards (`234` footprints, `1117` pads, `389` nets / `171` unrouted multi-pad nets) and will be verified with `query_design(what="overlaps")`, renders, and `run_drc`.
  - No 3D-model changes are required unless a footprint render fails or the user requests STEP export later.

## Target Floorplan (96 x 90 mm, Origin at [100, 100] mm or [0, 0] mm)

```mermaid
flowchart TB
  subgraph TOP["Top Edge (Y = 0..24 mm): Power Entry & 4x Buck Stage"]
    J1["J1 VIN 6-12V + D1 SMBJ15CA"] --> EF["U1/U3 TPS26600 eFuses + U2/U4 INA226"]
    EF --> BUCK["U5/U7/U11/U13 TPS62933 + L1-L4 SRN6045TA"]
    BUCK --> ORING["U6/U8/U10/U12/U14/U16 LM66100 + U9/U15 TLV75518P"]
  end
  subgraph MID["Middle Band (Y = 24..64 mm): Isolated TMR MCU Domains"]
    DA["Domain A (X=4..32): U18 STM32H743, Y1, U20 FRAM, U19/U17, U21/U22 CAN, J2 SWD"]
    DB["Domain B (X=34..62): U24 STM32H743, Y2, U26 FRAM, U25/U23, U27/U28 CAN, J3 SWD"]
    DC["Domain C (X=64..92): U30 STM32H743, Y3, U32 FRAM, U31/U29, U33/U34 CAN, J4 SWD"]
  end
  subgraph BOT["Bottom Edge (Y = 64..90 mm): Shared Buses, Voter Logic & External I/O"]
    BUS["U35/U37/U39 74LVC125A + U36/U38/U40 TCA9517A"]
    VOTER["U41-U43 74LVC00 + U44 74LVC08 + U45 74LVC32"]
    IO["J5/J6 CAN A/B | J7 PAYLOAD (1x10) | J8 CRITICAL CMD (1x02)"]
  end
  TOP --> MID --> BOT
```

Note on area budget:
- `96 x 90 mm = 8,640 mm²` total area. With 3x `14x14 mm` LQFP-100 packages (`~300 mm²` courtyard each), 4x `SRN6045TA` inductors (`~45 mm²` each), 8 pin headers, 107 caps, and 66 resistors, single-sided `F.Cu` placement is dense but feasible with tight decoupling placement and careful vertical/horizontal alignment. If any decoupling cap cannot fit within 3 mm of its LQFP-100 pin without courtyard overlap, we will report it and ask before placing passives on `B.Cu`.

## Design Rules & Net Classes

| Net Class | Nets | Track Width | Clearance | Via Dia / Drill |
|---|---|---|---|---|
| `Default` | General signals, voter logic, GPIOs | `0.15 mm` | `0.15 mm` | `0.50 / 0.25 mm` |
| `Power_High` | `VIN`, `EF_A`, `EF_B`, `VP_A`, `VP_B`, `BK_5A`, `BK_5B`, `BK_3V3A`, `BK_3V3B`, `+5V`, `+3V3` | `0.50 mm` (min `0.35 mm`) | `0.20 mm` | `0.60 / 0.30 mm` |
| `Power_Domain` | `VMCU_A`, `VMCU_B`, `VMCU_C`, `+1V8`, `LDO_A`, `LDO_B`, `RTN_A`, `RTN_B` | `0.30 mm` (min `0.25 mm`) | `0.15 mm` | `0.50 / 0.25 mm` |
| `Switch_Node` | `SW_5A`, `SW_5B`, `SW_3V3A`, `SW_3V3B` | `0.60 mm` (short, F.Cu only) | `0.20 mm` | No vias preferred |
| `CAN_Bus` | `CANA_H/L`, `CANB_H/L` | `0.20 mm` | `0.15 mm` | `0.50 / 0.25 mm` |
| `Clock_OSC` | `*_OSC_IN`, `*_OSC_OUT` | `0.15 mm` | `0.20 mm` | No vias preferred |

Global constraints (`.kicad_pro`):
- `min_clearance`: `0.127 mm` (JLCPCB 4L floor)
- `min_track_width`: `0.127 mm`
- `min_via_diameter`: `0.45 mm`
- `min_via_annular_width`: `0.10 mm`
- `min_hole_clearance`: `0.25 mm`
- `min_copper_edge_clearance`: `0.50 mm`
- `silk_to_copper` / `solder_mask_bridge`: keep KiCad defaults (`error`)

## Phased Execution Units (Each via Fresh Staged Bundle)

1. **`staging-and-stackup`**:
   - Copy `OrbitCore-TMR.kicad_pro`, `OrbitCore-TMR.kicad_pcb`, and sibling schematics into `.copperpilot/tmp/staging/<op>/baseline/` and `candidate/`.
   - Run `apply_default_design_settings`, then `set_kicad_project_design_rules` to configure 4-layer stackup (`F.Cu`, `In1.Cu` GND, `In2.Cu` PWR, `B.Cu`) and the netclasses above.
   - Exit: `get_design_settings` confirms `needs_seed: false` and 4 copper layers present.

2. **`board-outline-and-holes`**:
   - Draw `Edge.Cuts` rounded rectangle `96 x 90 mm`, `R3 mm` corner radius using `draw_board_boundary_rect`.
   - Place 4x M3 NPTH mounting holes at `(4, 4)`, `(92, 4)`, `(4, 86)`, `(92, 86)` mm relative to board origin (from installed KiCad `MountingHole:MountingHole_3.2mm_M3` library after `kicad_lib_search`).
   - Exit: `list_board_boundaries` shows exact `96 x 90 mm` outline; `run_drc` shows valid outline.

3. **`floorplan-and-connectors`**:
   - Position `J1` (VIN 6-12V) at top-left edge.
   - Position `J5`/`J6` (CAN A/B), `J7` (PAYLOAD 1x10), and `J8` (CRITICAL CMD 1x02) along bottom edge with clear silkscreen labels and access clearance.
   - Position `J2`/`J3`/`J4` (SWD A/B/C) near each TMR MCU's SWDIO/SWCLK side.
   - Exit: zero connector courtyard overlaps, all connectors inside Edge.Cuts with pin-1 access.

4. **`power-stage-placement`**:
   - Place `D1` (SMBJ15CA) immediately beside `J1`.
   - Place `U1`/`U3` (TPS26600 eFuses) + `C1`/`C2`/`C5`/`C6` + `R1-R4`/`R6-R9` + `U2`/`U4` (INA226) along top-left/center.
   - Place the four `TPS62933` buck converters (`U5`/`U7`/`U11`/`U13`) adjacent to their inductors (`L1-L4`), input/output caps (`C9/C10/C13/C14`, `C15/C16/C19/C20`, `C23/C24/C27/C28`, `C29/C30/C33/C34`), bootstrap caps (`C11/C17/C25/C31`), soft-start caps (`C12/C18/C26/C32`), and feedback dividers (`R11-R18`). Keep each `SW_*` node loop minimal and away from oscillators.
   - Place `LM66100` ideal diode OR-ing (`U6/U8/U10/U12/U14/U16`) and `TLV75518P` 1.8V LDOs (`U9/U15`) with output caps (`C22/C36/C37/C38/C39`).
   - Exit: `query_design(what="overlaps")` clean for power cluster.

5. **`tmr-domains-placement`**:
   - Place Domain A (`U18`), Domain B (`U24`), and Domain C (`U30`) in three symmetric vertical columns across `Y = 26..64 mm` with consistent rotation so decoupling, crystal, FRAM, watchdog, power switch, and CAN transceiver layouts repeat cleanly.
   - For each domain:
     - `Y1/Y2/Y3` (8 MHz) + load caps (`C54/C55`, `C72/C73`, `C90/C91`) directly adjacent to pins 12/13 (`OSC_IN`/`OSC_OUT`).
     - `VCAP1`/`VCAP2` caps (`C44/C45`, `C62/C63`, `C80/C81`) directly at pins 48/73.
     - All VDD/VDDA decoupling caps within 3 mm of their respective STM32H743 pins.
     - `MR25H40` FRAM (`U20/U26/U32`) near SPI pins 28-31.
     - `TPS3828-33` (`U19/U25/U31`) near `NRST`/`WDI` (pins 1, 14).
     - `TPS2553` (`U17/U23/U29`) between `+3V3` entry and `VMCU_x`.
     - `TCAN330` pair (`U21/U22`, `U27/U28`, `U33/U34`) toward the bottom edge facing `J5`/`J6`.
   - Exit: zero overlaps, clean visual symmetry across A/B/C in `visualize_pcb_region`.

6. **`bus-and-voter-placement`**:
   - Place `74LVC125A` SPI buffers (`U35/U37/U39`) and `TCA9517A` I2C translators (`U36/U38/U40`) in the bottom band between the MCUs and `J7` (PAYLOAD).
   - Place `74LVC00`/`08`/`32` 2-of-3 voter logic (`U41-U45`) and pull/series resistors (`R21-R26`, `R32-R37`, `R43-R48`, `R66`) adjacent to `J8` (CRITICAL CMD).
   - Place `R64`/`R65` CAN termination resistors near `J5`/`J6`.
   - Exit: `query_design(what="overlaps")` reports zero courtyard overlaps across all 234 footprints and zero parts outside `Edge.Cuts`.

7. **`autoroute-critical-and-power`**:
   - Install/verify local FreeRouting skill (`install_kicad_autorouter(platform="win")`, run `diagnose`).
   - Route in surgical net-group order (other copper stays fixed per run; max 3 attempts per group, 12 runs total):
     1. Buck switching & feedback loops: `SW_5A,SW_5B,SW_3V3A,SW_3V3B,BST_5A,BST_5B,BST_3V3A,BST_3V3B,FB_5A,FB_5B,FB_3V3A,FB_3V3B,SS_*`
     2. Clocks & crystals: `A_OSC_IN,A_OSC_OUT,B_OSC_IN,B_OSC_OUT,C_OSC_IN,C_OSC_OUT`
     3. CAN buses: `CANA_H,CANA_L,CANB_H,CANB_L,A_C1*,A_C2*,B_C1*,B_C2*,C_C1*,C_C2*`
     4. Local domain SPI/I2C/SWD/reset/VCAP: `A_M*,B_M*,C_M*,A_SW*,B_SW*,C_SW*,A_NRST,B_NRST,C_NRST,A_VCAP*,B_VCAP*,C_VCAP*,A_SCL,A_SDA,B_SCL,B_SDA,C_SCL,C_SDA`
     5. Shared payload buses & voter logic: `BUS_*,A_P*,B_P*,C_P*,CMD_*,VA_*,VB_*,VC_*,EN_*,KILL_*,OE_*,DRV_*,AB,BC,CA,AB_BC,*_TX*,*_RX*,*_VOTE_*`
     6. Power rails (non-poured interconnects): `VIN,EF_A,EF_B,VP_A,VP_B,BK_*,LDO_*,+5V,+1V8,RTN_*,DVDT_*,ILIM_*,OV_*,UV_*`
     7. Remaining nets (`+3V3`, `VMCU_A`, `VMCU_B`, `VMCU_C` fanout into `In2.Cu` pours, `GND` fanout vias to `In1.Cu`).
   - Do not hand-place tracks to substitute for failed FreeRouting runs. If congestion exhausts the retry budget, stop and report the exact blocking nets/area with options (move passives to `B.Cu`, enlarge board, or upgrade to 6 layers).

8. **`planes-and-stitching`**:
   - Draw solid `GND` zone on `In1.Cu` covering the board outline with `0.5 mm` edge pullback.
   - Draw partitioned power zones on `In2.Cu`: `+3V3` main backbone, `VMCU_A`/`VMCU_B`/`VMCU_C` domain islands under each STM32H743, `VP_A`/`VP_B` and `+5V`/`+1V8` local feeds.
   - Optional local `GND` pours on `F.Cu`/`B.Cu` around the four buck converter stages and crystal areas (avoiding isolated islands).
   - Run `fill_pcb_zones` on the staged candidate.

9. **`drc-dfm-and-promotion`**:
   - Run `run_drc(platform="win")` on the staged candidate and inspect `violations`, `unconnected_items`, and `schematic_parity`.
   - Fix any clearance, silkscreen-over-copper, starved thermal, or unconnected items (up to 3 repair iterations).
   - Render top/bottom and key regions (`F.Cu` power stage, `TMR` domains, `B.Cu`) for visual review.
   - Check identity/attribution hygiene (zero forbidden branding/logos).
   - Promote verified staged files atomically, re-read primary `OrbitCore-TMR.kicad_pcb`, and run a final `run_drc` + summary report.

## Risks & Contingencies

- **LQFP-100 decoupling density (`F.Cu`-only preferred)**: 3x STM32H743 MCUs with 107 total capacitors on `96 x 90 mm` may be tight on `F.Cu`. If needed, place only the backside decoupling caps on `B.Cu` after confirming with the user.
- **Buck switching noise**: Keep `SW_5A/B` and `SW_3V3A/B` loops compact and separated from `Y1-Y3` 8 MHz crystals and `CANA`/`CANB`.
- **Two-pad thermal/return nets (`RTN_A`, `RTN_B`)**: `TPS26600` eFuse return pads (`17`/`8`) must connect cleanly to their Kelvin/return network without shorting directly to board `GND` unless the schematic intends it (`RTN_A`/`RTN_B` are separate nets from `GND` in the netlist).