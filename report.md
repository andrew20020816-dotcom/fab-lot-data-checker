# Lot data check report

Rows checked: 964 | Lots: 120 | Issues: 31

## Issues by type
| severity   | check                     |   count |
|:-----------|:--------------------------|--------:|
| block      | invalid_wafer_qty         |       4 |
| block      | missing_track_out         |       4 |
| block      | track_out_before_track_in |       5 |
| fix        | duplicate_record          |       4 |
| review     | extreme_step_duration     |       5 |
| review     | missing_tool_id           |       6 |
| review     | unknown_product           |       3 |

## Needs a planner's decision (severity = review)
|   row | lot_id   |   step_no | check                 | detail                               |
|------:|:---------|----------:|:----------------------|:-------------------------------------|
|   472 | L26001   |         8 | missing_tool_id       | No tool recorded for this step       |
|   615 | L26003   |         3 | missing_tool_id       | No tool recorded for this step       |
|   538 | L26005   |         7 | extreme_step_duration | Step took 91 h (limit 48 h)          |
|   733 | L26014   |         1 | missing_tool_id       | No tool recorded for this step       |
|   824 | L26016   |         7 | missing_tool_id       | No tool recorded for this step       |
|   169 | L26052   |         5 | unknown_product       | Product 'LOGIC_B' not in master data |
|   176 | L26062   |         6 | unknown_product       | Product 'Dram-A ' not in master data |
|   807 | L26080   |         3 | extreme_step_duration | Step took 112 h (limit 48 h)         |
|   744 | L26084   |         5 | missing_tool_id       | No tool recorded for this step       |
|   142 | L26094   |         7 | extreme_step_duration | Step took 87 h (limit 48 h)          |
|   336 | L26102   |         5 | extreme_step_duration | Step took 118 h (limit 48 h)         |
|   437 | L26110   |         8 | missing_tool_id       | No tool recorded for this step       |
|   396 | L26111   |         3 | unknown_product       | Product 'UNKNOWN' not in master data |
|    47 | L26118   |         6 | extreme_step_duration | Step took 64 h (limit 48 h)          |

## Cycle time of usable lots (hours)
| product   |   lots |   mean_h |   median_h |   max_h |
|:----------|-------:|---------:|-----------:|--------:|
| DRAM-A    |     37 |     48.4 |       44.5 |   128.8 |
| LOGIC-B   |     37 |     55.7 |       53   |   145.8 |
| PMIC-C    |     35 |     45.1 |       40.4 |   125.4 |

Lots excluded from forecasting (blocking issues): 11

## Unusually long lots (above Q3 + 1.5 x IQR)
| lot_id   | product   | priority   |   cycle_time_h |
|:---------|:----------|:-----------|---------------:|
| L26005   | DRAM-A    | Normal     |          128.8 |
| L26080   | PMIC-C    | Normal     |          121   |
| L26094   | PMIC-C    | Normal     |          125.4 |
| L26102   | LOGIC-B   | Normal     |          145.8 |
| L26118   | DRAM-A    | Normal     |           89.6 |

## Check accuracy vs answer key
- Injected errors: 31
- Issues flagged: 31
- Correctly flagged: 31
- Precision (flags that were real errors): 100%
- Recall (real errors that were flagged): 100%
