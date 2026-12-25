# OrbitCore-TMR PCB Layout & Routing Status (v4)

## Summary

The OrbitCore-TMR 4-layer PCB (`96 x 90 mm`, `R3 mm` corners, 4x M3 NPTH mounting holes, `F.Cu` / `In1.Cu` GND / `In2.Cu` PWR / `B.Cu`) has been cleaned up and verified on the primary board (`OrbitCore-TMR.kicad_pcb`, `OrbitCore-TMR.kicad_dru`):

- **Silkscreen cleanup**: Moved the remaining 34 overlapping `F.SilkS` reference designators to `F.Fab` -> **`silk_overlap` dropped from 32 to 0** (`0` `silk_over_copper`, `0` `silk_edge_clearance`).
- **Custom pad-entry neckdown rules (`.kicad_dru`)**: Added user-approved `SOT583_PadEntry_Neckdown` (`U5`, `U7`, `U11`, `U13`) and `INA226_PadEntry_Neckdown` (`U2`, `U4`) rules allowing `0.15 mm` min track width and `0.13 mm` min clearance at the footprint courtyards. Both rules parse cleanly in KiCad 10.0.1 with **0 `track_width` errors**.
- **Routing blocker identified**: KiCad 10's `ExportSpecctraDSN` does **not** export `.kicad_dru` custom spatial rules — FreeRouting only receives netclass rules (`Switch_Node`: `0.30 mm` / `0.20 mm` clr; `Power_High`: `0.50 mm` / `0.20 mm` clr). Because `SOT-583-8` has a `0.20 mm` pad-to-pad gap and `INA226AIDGSR` has a `0.22 mm` gap, FreeRouting cannot use the `.kicad_dru` neckdown rules to finish the final 13 stubs.

## DRC Breakdown (Promoted Primary `OrbitCore-TMR.kicad_pcb`)

| Violation Type | v2 | v3 | v4 | Status |
|---|---:|---:|---:|---|
| `shorting_items` | 0 | 0 | **0** | Clean |
| `clearance` | 0 | 0 | **0** | Clean |
| `track_width` | 0 | 0 | **0** | Clean |
| `courtyards_overlap` | 0 | 0 | **0** | Clean |
| `copper_edge_clearance` | 0 | 0 | **0** | Clean |
| `via_dangling` | 0 | 0 | **0** | Clean |
| `isolated_copper` | 0 | 0 | **0** | Clean |
| `invalid_outline` | 0 | 0 | **0** | Clean |
| `drill_out_of_range` | 0 | 0 | **0** | Clean (`min_through_hole_diameter = 0.20 mm`) |
| `silk_over_copper` | 0 | 0 | **0** | Clean |
| `silk_edge_clearance` | 0 | 0 | **0** | Clean |
| `silk_overlap` | 15 | 32 | **0** | Clean |
| `copper_sliver` | 2 | 2 | **2** | Minor `F.Cu` pour slivers |
| `unconnected_items` | 21 | 13 | **13** | **97.4% routed (`486 / 499`)** |
| Schematic parity (`extra_footprint`) | 4 | 4 | **4** | Expected mounting holes (`H1`–`H4`) |

## Remaining 13 Unconnected Items (8 Nets)

| Net | Count | Endpoints |
|---|---:|---|
| `+3V3` | 4 | `U2.6` -> via `(34.977, 30.05)`; via `(49.368, 17.32)` -> `U4.2`; track `(59.088, 35.983)` -> `C105.1`; `U4.6` -> `U4.2` |
| `SW_3V3B` | 2 | `U13.5` -> `C31.2`; `C31.2` -> `L4.1` |
| `VMCU_A` | 2 | via `(5.536, 45.951)` -> `C51.1`; `U18.11` -> track `(7.73, 41.575)` |
| `VMCU_B` | 1 | `U24.11` -> track `(40.325, 40)` |
| `SW_3V3A` | 1 | track `(37.898, 18.5)` -> `U7.5` |
| `SW_5A` | 1 | `U5.5` -> track `(37.898, 8.977)` |
| `SW_5B` | 1 | `U11.5` -> track `(68.74, 8.965)` |
| `FB_5A` | 1 | `U5.8` -> track `(36.204, 11.303)` |

## JLCPCB 4-Layer DFM Check (2026)

| Parameter | JLCPCB Published Limit | Recommended | Current Board Setting | Status |
|---|---|---|---|---|
| Min trace width | 0.09 mm (3.5 mil) | >= 0.13–0.15 mm | 0.127 mm min (`0.15 mm` default) | OK |
| Min spacing / clearance | 0.09 mm (3.5 mil) | >= 0.13–0.15 mm | 0.127 mm min (`0.15 mm` default, `0.13 mm` neckdown) | OK |
| Min mechanical via drill | 0.15 mm | >= 0.20 mm | 0.20 mm min (`0.25–0.30 mm` routing vias) | OK |
| Min annular ring | 0.10–0.15 mm | >= 0.15 mm | 0.10 mm min (`0.125–0.15 mm` routing vias) | Marginal (verify on order page) |
| Board-edge copper clearance | 0.20 mm (tab) / 0.30 mm (V-score) | >= 0.30 mm | 0.50 mm | OK |
| Solder mask bridge | 0.10 mm (1 oz green) | >= 0.12–0.15 mm | Default | OK |

*Sources: JLCPCB 4-layer capability guides (jlcpcb.com/blog/pcb-layout-process-guide-2026-mastering-pcb-design, jlcpcb.com/blog/pcb-design-rules-best-practices).*

## Next Step to Reach 100% Routing & Fab Readiness

1. **Finish the 13 stubs**: Because `ExportSpecctraDSN` ignores `.kicad_dru`, either (a) finish the 13 short pad-entry stubs interactively in KiCad PCB Editor (the new `.kicad_dru` neckdown rules are already active), or (b) approve temporarily lowering `Switch_Node` clearance to `0.15 mm` and moving `+3V3` to a `0.25–0.30 mm` / `0.15 mm` clearance netclass for a clean FreeRouting pass from `.copperpilot/tmp/OrbitCore-TMR.fanned_clean.kicad_pcb`.
2. **After 0 unconnected**: refill zones (`fill_pcb_zones`), confirm 0 DRC errors, verify `H1`–`H4` mounting holes are intentionally PCB-only, then export Gerbers, drill files, BOM, and CPL for JLCPCB.
