# Agent report for the planner

(Offline demo: a fixed script, not an LLM.)

1) Data status: duplicate_record=4, missing_tool_id=6, missing_track_out=4, track_out_before_track_in=5, invalid_wafer_qty=4, unknown_product=3, extreme_step_duration=5
2) Proposed fixes: 2 (see proposed_fixes.csv)
3) Needs planner decision: long steps (lot on hold or tool down?), missing tool ids, and placeholder product codes such as UNKNOWN (please confirm the product in the MES).
4) Lots with blocking issues are excluded from cycle-time forecasting.

## Planner decisions

|   row | field   | current_value   | proposed_value   | evidence                                     | decision   | decided_at          |
|------:|:--------|:----------------|:-----------------|:---------------------------------------------|:-----------|:--------------------|
|   169 | product | LOGIC_B         | LOGIC-B          | The other 7 steps of L26052 are all LOGIC-B. | approved   | 2026-12-20T20:54:14 |
|   176 | product | Dram-A          | DRAM-A           | The other 7 steps of L26062 are all DRAM-A.  | approved   | 2026-12-20T20:54:14 |

## Tool calls (audit trail)

| time                | tool            | args                                                                                                                 |
|:--------------------|:----------------|:---------------------------------------------------------------------------------------------------------------------|
| 2026-12-20T20:54:14 | list_checks     | {}                                                                                                                   |
| 2026-12-20T20:54:14 | run_check       | {'check_name': 'duplicate_record'}                                                                                   |
| 2026-12-20T20:54:14 | run_check       | {'check_name': 'missing_tool_id'}                                                                                    |
| 2026-12-20T20:54:14 | run_check       | {'check_name': 'missing_track_out'}                                                                                  |
| 2026-12-20T20:54:14 | run_check       | {'check_name': 'track_out_before_track_in'}                                                                          |
| 2026-12-20T20:54:14 | run_check       | {'check_name': 'invalid_wafer_qty'}                                                                                  |
| 2026-12-20T20:54:14 | run_check       | {'check_name': 'unknown_product'}                                                                                    |
| 2026-12-20T20:54:14 | get_lot_records | {'lot_id': 'L26052'}                                                                                                 |
| 2026-12-20T20:54:14 | propose_fix     | {'row': 169, 'field': 'product', 'new_value': 'LOGIC-B', 'evidence': 'The other 7 steps of L26052 are all LOGIC-B.'} |
| 2026-12-20T20:54:14 | get_lot_records | {'lot_id': 'L26062'}                                                                                                 |
| 2026-12-20T20:54:14 | propose_fix     | {'row': 176, 'field': 'product', 'new_value': 'DRAM-A', 'evidence': 'The other 7 steps of L26062 are all DRAM-A.'}   |
| 2026-12-20T20:54:14 | get_lot_records | {'lot_id': 'L26111'}                                                                                                 |
| 2026-12-20T20:54:14 | run_check       | {'check_name': 'extreme_step_duration'}                                                                              |
