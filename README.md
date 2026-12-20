# Fab Lot Data Checker

An AI agent prototype that checks semiconductor production (lot) data before it is used for cycle-time forecasting. It finds data problems, proposes fixes with evidence, and leaves uncertain decisions to a human planner. It never changes the data by itself.

Built in two versions: **Python** and **Microsoft Copilot** (agent builder).

## Why

Planners forecast how long a lot will take using past production records. If the records contain errors (missing finish times, duplicates, wrong product codes), the forecast is wrong. Checking this by hand takes time. This project explores how an AI agent can help, and which decisions must stay with a human.

## How it works

1. Confirm the file: rows, lots, columns.
2. Run 7 data checks and list every problem with its Excel row number.
3. Look for evidence (for example, what the other steps of the same lot say).
4. Report to the planner: problems, proposed fixes, open questions, effect on forecasting.

Every problem gets one of three levels:

| Level | Meaning | Example | Who decides |
| --- | --- | --- | --- |
| Block | Cannot be used until fixed | Finish time earlier than start time | Planner fixes it at the source |
| Review | May be an error or may be real | A step that took 90 hours | Planner checks what happened |
| Fix | Safe to correct, but must be approved | Duplicate record | Agent proposes, planner approves |

The agent only proposes fixes. The planner approves or rejects each one, and every decision is logged.

## Approach

The project follows a design science approach: build the agent, evaluate it against a benchmark, improve the design, and evaluate again. It went through 3 iterations.

## Results

I tested the Copilot agent 7 times on synthetic data with 31 known errors, and checked every number with Python.

| Finding | Fix to the agent's instructions | Result after the fix |
| --- | --- | --- |
| Inconsistent results: usable lots were 103, 106, 103 in 3 runs | Exact definitions of excluded, pending and usable lots | 4 of 4 runs gave 106 |
| Leading questions ("Do you confirm L26111 is DRAM-A?") | Neutral questions only | All later questions neutral |
| Made-up evidence: 4 wrong row numbers in 1 of 2 runs | Every cited row number must be verified | 2 of 2 runs correct |

The agent found all 31 errors correctly in every run. The problems were in how it handled them. Full write-up: `evaluation_report.pdf`.

## Human-agent framework

Based on the test results, this is how work can be split between the agent and the planner:

| Planning task | What the agent can do | What the planner must do | Why |
| --- | --- | --- | --- |
| Find data errors | All of it | Nothing | Rules are clear; detection was 100% consistent in all 7 runs |
| Correct formatting errors (e.g. LOGIC_B) | Propose the fix with evidence | Approve or reject | Evidence exists, but every change must be logged |
| Judge unusual values (e.g. a 90-hour step) | Flag them and list possible causes | Decide if they are real | Only the fab knows if a lot was on hold or a tool was down |
| Resolve placeholder values (e.g. UNKNOWN) | Flag them and ask a neutral question | Look up the true value in the MES | A leading question invites automatic approval |
| Decide which lots are usable | Calculate, using written definitions | Set and confirm the definitions | Without clear definitions, the agent's choice changed between runs |
| Cite evidence (e.g. original row of a duplicate) | Cite only verified evidence | Spot-check important evidence | The agent once cited 4 wrong row numbers with confidence |

## Files

| File | What it is |
| --- | --- |
| `generate_data.py` | Creates synthetic lot data (120 lots, 8 steps, 964 rows) with 31 injected errors |
| `ground_truth.csv` | Answer key: every injected error |
| `lot_history.csv` | The test data |
| `check_data.py` | Rule-based checks, severity levels, cycle time, scoring against the answer key |
| `agent.py` | Python agent design: an LLM calls the checks as tools, proposes fixes, planner approves. Tested in offline demo mode only; the Copilot version is the one evaluated |
| `copilot_agent_instructions.txt` | Final instructions of the Copilot agent, with version history |
| `report.md`, `agent_report.md`, `issues.csv`, `proposed_fixes.csv`, `cycle_time_by_lot.csv` | Example outputs |

## Run it

```bash
pip install pandas numpy tabulate
python generate_data.py      # make the test data
python check_data.py         # rule checks + report.md
python agent.py --offline    # agent demo without an API key
```

## Limitations

- Synthetic data only; not yet tested on real fab data.
- All errors were types I designed; untested on problems the rules do not describe.
- 7 runs show the pattern, but more are needed to measure consistency properly.
- Checks data and describes past cycle times; it does not forecast.

## Author

Cheng-Ting (Andrew) Chien, MSc Supply Chain and Logistics Management, WMG, University of Warwick
