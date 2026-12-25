---
name: OrbitCore-TMR High and Medium Review Fixes
overview: >-
  Implement the approved remaining high- and medium-severity findings from the OrbitCore-TMR design review (SCH-003
  external NRST pull-ups, SCH-007 ESD/TVS protection on external connectors J5-J8, and SCH-008 local VDDA/VREF+
  filtering plus INA226 ALERT pull-up and EXTI routing) while documenting SCH-005 (keep MCU C active as last-resort
  failover). All edits will execute through fresh staged bundles with ERC, strict PCB sync, careful placement/routing
  preserving existing 4-layer copper, zone refill, DRC/parity verification, and primary read-back.
todos:
  - id: verify-parts-and-datasheets
    content: >-
      Search local KiCad libraries and verify exact footprints/MPNs/pinouts for 10 kOhm pull-ups (0402/0603 matching
      board style), ferrite beads + 1 uF/100 nF caps, and ESD/TVS arrays (CAN dual-line, low-cap signal array for
      PAYLOAD, single-line TVS for CRITICAL CMD)
    status: done
  - id: sch-003-nrst-pullups
    content: >-
      Add 3x 10 kOhm external pull-up resistors on A_NRST, B_NRST, and C_NRST to VMCU_A, VMCU_B, and VMCU_C in
      mcu_a.kicad_sch, mcu_b.kicad_sch, and mcu_c.kicad_sch near U19, U25, and U31
    status: done
  - id: sch-007-external-esd
    content: >-
      Add ESD/TVS protection at external connectors only: CAN-bus TVS arrays on J5 (CANA_H/L) and J6 (CANB_H/L) and
      low-capacitance ESD arrays on J7 (BUS_CS/SCK/MOSI/MISO/SCL/SDA + rails) in buses.kicad_sch, plus TVS on J8
      (CMD_OUT) in logic.kicad_sch
    status: done
  - id: sch-008-vdda-and-alert
    content: >-
      Add local ferrite bead + 1 uF + 100 nF VDDA/VREF+ filters on U18/U24/U30 (mcu_a/b/c.kicad_sch), and add 10 kOhm
      pull-ups to +3V3 on INA226 ALERT pins (U2.3, U4.3 in power.kicad_sch) routed via fault-isolation series resistors
      to free STM32H743VI EXTI pins (e.g. PE4/PE5)
    status: done
  - id: doc-sch-005-decision
    content: >-
      Record the user-confirmed SCH-005 decision in design review notes (keep U42 74LVC00 unchanged so MCU C stays
      active as last-resort failover when all 3 MCUs are voted dead)
    status: done
  - id: schematic-erc-and-sync
    content: >-
      Run schematic ERC (expect 0 errors; no new warnings beyond pre-existing obc library warnings), then run strict
      sync_schematic_to_pcb into a fresh staged OrbitCore-TMR.kicad_pcb preserving all existing footprints and copper
    status: done
  - id: pcb-place-and-route-deltas
    content: >-
      Place new SMD parts in open top-side areas beside U19/U25/U31, U18/U24/U30, U2/U4, and J5-J8 without disturbing
      existing footprints; route only the newly added nets cleanly on F.Cu/B.Cu around In2.Cu power islands and
      respecting .kicad_dru neckdown rules
    status: done
  - id: zones-drc-and-promote
    content: >-
      Refill all copper zones, run kicad-cli pcb drc --schematic-parity (verify 0 errors, 0 unconnected items, 0 parity
      issues, no new copper_sliver or silk warnings), promote staged bundle, re-verify primary files, and update review
      notes
    status: done
overall_status: done
---

# OrbitCore-TMR High & Medium Review Fixes Plan

## Scope & Confirmed Decisions

- **In scope**:
  - **SCH-003 (High)**: Add 3× external `10 kΩ` pull-up resistors on `A_NRST`, `B_NRST`, and `C_NRST` to `VMCU_A`, `VMCU_B`, and `VMCU_C` (for open-drain `TPS3828-33` `RESET` on `U19`, `U25`, `U31`).
  - **SCH-005 (Medium)**: Document only — **no schematic/PCB edit**. Per user decision, keep `U42` (`74LVC00`) unchanged so MCU C stays enabled as a last-resort failover if `EN_A=EN_B=EN_C=0`.
  - **SCH-007 (Medium)**: Add ESD/TVS protection on **external connectors only**: `J5` (`CAN A`), `J6` (`CAN B`), `J7` (`PAYLOAD`), and `J8` (`CRITICAL CMD`). Leave internal SWD headers (`J2`–`J4`) unchanged.
  - **SCH-008 (Medium)**:
    - Add local `VDDA`/`VREF+` filtering (ferrite bead + `1 µF` + `100 nF` to `VSSA`/`GND`) on `U18`, `U24`, and `U30` (`STM32H743VI` pins 19/20/21).
    - Pull up `INA226` `ALERT` pins (`U2.3` -> `ALERT_A_N`, `U4.3` -> `ALERT_B_N`) with `10 kΩ` to `+3V3` and route them to free `STM32H743VI` EXTI pins (recommended `PE4`/`PE5` on `U18`/`U24`, with `1 kΩ` series isolation resistor matching the board's cross-domain convention).
  - Staged PCB sync, placement of newly added footprints, routing of newly added nets, zone refill, ERC, and DRC + schematic-parity verification.
- **Out of scope**:
  - Already-resolved items: `PCB-001` (13 stubs routed), `H1`–`H4` `board_only` parity, `SCH-001` (`TPS26600` `MODE`/`SHDN`), `SCH-002` (`TPS62933` `EN`), `SCH-004` (`R27`/`R38`/`R49` = `49.9k`), `SCH-006` (`R64`/`R65` `dnp`).
  - Low-priority items (`SCH-009` `obc` library migration, `SCH-010` full-board MPN backfill, `SCH-011` schematic wire/frame redraw).
  - Ripping up or re-routing unrelated existing nets on `OrbitCore-TMR.kicad_pcb`.
  - Firmware changes, enclosure CAD, or fab ordering.

## Key Assumptions & Constraints

- **Toolchain**: KiCad `10.0.1` at `C:\Users\test1\AppData\Local\Programs\KiCad\10.0\bin\kicad-cli.exe` (Windows `win32`).
- **Passive package convention**: Match existing board SMD passive sizes (verify during Build step 1 — `0402` or `0603` preferred for tight fit on the dense 96 × 90 mm board).
- **Routing caveat**: Because FreeRouting 2.2.4 previously hit `StackOverflowError` on this board's 2,630-segment DSN and KiCad 10's `ExportSpecctraDSN` omits `.kicad_dru` courtyard neckdown rules, new-net routing will be performed as isolated surgical additions in staging without ripping up unrelated copper (or via targeted `kicad_autorouter` only if needed on a clean net group, verified with DRC).
- **`INA226` `ALERT` domain**: Verify `PE4`/`PE5` are free and 5 V-tolerant (FT) on `STM32H743VI` DS12110 before assigning; use `1 kΩ` series resistors between `ALERT_A_N`/`ALERT_B_N` (pulled up to `+3V3`) and MCU pins to prevent back-powering if an MCU domain is shed.

## Architecture & Delta Overview

```mermaid
flowchart LR
  subgraph POWER["power.kicad_sch"]
    U2["U2 INA226 (Rail A)"] -->|"ALERT (pin 3) + 10k to +3V3"| AA["ALERT_A_N"]
    U4["U4 INA226 (Rail B)"] -->|"ALERT (pin 3) + 10k to +3V3"| AB["ALERT_B_N"]
  end
  subgraph MCU["mcu_a / mcu_b / mcu_c.kicad_sch"]
    SUP["U19/U25/U31 TPS3828-33"] -->|"NRST + new 10k pull-up to VMCU_x"| STM["U18/U24/U30 STM32H743VI"]
    VMCU["VMCU_x"] -->|"FB + 1uF + 100nF"| VDDA["VDDA / VREF+ (pins 21, 20)"]
    AA -->|"1k series"| STM
    AB -->|"1k series"| STM
  end
  subgraph BUS["buses.kicad_sch & logic.kicad_sch"]
    J5["J5 CAN A"] --- TVA["CAN TVS (e.g. PESD1CAN / ESDCAN03)"]
    J6["J6 CAN B"] --- TVB["CAN TVS"]
    J7["J7 PAYLOAD"] --- TVP["Low-cap ESD arrays (6 signals + rails)"]
    J8["J8 CRITICAL CMD"] --- TVC["TVS on CMD_OUT"]
    U42["U42 74LVC00 (SCH-005)"] -.->|"No change: C last-resort active"| BUSNOTE["Documented in notes"]
  end
```

## Candidate Part Families (verify stock/local footprints during Build step 1)

- **Pull-ups / series resistors (`SCH-003`, `SCH-008`)**: `10 kΩ` and `1 kΩ` 1% SMD (match existing board `0402`/`0603` footprint).
- **VDDA/VREF+ filter (`SCH-008`)**: Ferrite bead `~600 Ω @ 100 MHz` (`0603`), `1 µF` X7R/X5R, `100 nF` X7R ceramic caps (to `GND`/`VSSA`).
- **CAN A/B TVS (`SCH-007`, `J5`/`J6`)**: Bidirectional dual-line CAN ESD diode (`SOT-23`), e.g. `PESD1CAN` / `ESDCAN24-2BLY` / `SM712` (verify working voltage vs `TCAN330` ±12 V bus fault rating and low capacitance).
- **Payload ESD (`SCH-007`, `J7`)**: Low-capacitance 4–6 channel TVS arrays (`SOT-23-6` / `SC-70-6` / `USON`), e.g. `SRV05-4` / `USBLC6-4` / `TPD4E004` for `BUS_CS`, `BUS_SCK`, `BUS_MOSI`, `BUS_MISO`, `BUS_SCL`, `BUS_SDA`; optional 5 V/3.3 V TVS or verify rail protection from existing `D1` + ideal diodes.
- **Critical command TVS (`SCH-007`, `J8`)**: Single-line bidirectional 3.3 V/5 V ESD diode (`SOD-323` / `SOD-523`), e.g. `PESD5V0S1BA` or `PESD3V3L1BA`, placed directly beside `J8.1` (`CMD_OUT`).

## Placement & Routing Feasibility Notes

- **NRST pull-ups**: `U19` `(28, 31.8)`, `U25` `(58.5, 31.8)`, `U31` `(89, 31.8)` — place each `10 kΩ` immediately adjacent to pin 1 / existing `C53`/`C71`/`C89`.
- **VDDA/VREF+ filters**: `U18` `(17.5, 43.5)`, `U24` `(48, 43.5)`, `U30` `(78.5, 43.5)` — cut only the short `VMCU_x` feed to pins 20/21 on the left edge, place FB + 2 caps beside pins 19–21.
- **INA226 ALERT**: `U2` `(24.5, 16)` sits directly above `U18` `(17.5, 43.5)`; `U4` `(57.5, 16)` sits directly above `U24` `(48, 43.5)` — short vertical `F.Cu`/`B.Cu` corridors; avoid disturbing the `VP_A`/`VP_B` islands on `In2.Cu`. Confirm which MCUs should receive `ALERT_A_N` and `ALERT_B_N` (default: `U18` receives `ALERT_A_N`, `U24` receives `ALERT_B_N`; or both to `U18`/`U24` if space allows and telemetry redundancy is preferred).
- **External ESD (`J5`–`J8`)**: Bottom edge at `Y = 85 mm` (`J5` X=14, `J6` X=25, `J7` X=42, `J8` X=78) — place TVS devices right behind each header between `Y = 79..83 mm`, connecting ground pins straight to `In1.Cu` GND via short stitching vias.

## Verification Gates (Build Execution)

1. Fresh staging bundle under `.copperpilot/tmp/staging/<op-id>/` before any schematic or PCB edit.
2. Schematic ERC (`kicad-cli sch erc`): **0 errors**, no new warnings beyond the 234 pre-existing `lib_symbol_issues` (`obc`).
3. Strict `sync_schematic_to_pcb` (0 missing pads, 0 unresolved footprints).
4. Zone refill (`fill_pcb_zones`) + `kicad-cli pcb drc --schematic-parity`: **0 errors**, **0 unconnected items**, **0 schematic-parity issues**, no new `copper_sliver`, `clearance`, or `silk_overlap` violations.
5. Promote verified bundle atomically, re-run ERC/DRC on primary files, delete staging, and update `.copperpilot/notes/orbitcore-tmr-design-review.md`.