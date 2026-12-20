"""
Step 2 - A data-check AI agent for semiconductor lot data, with human approval.

How it works
  1. The LLM gets a goal ("prepare this lot data for cycle-time forecasting")
     and a set of TOOLS: the rule checks from check_data.py, plus a tool to look
     up all records of one lot.
  2. The LLM decides which tools to call, reads the results, and investigates
     the uncertain ("review") issues by looking for evidence in the data.
  3. Where it is confident, it PROPOSES a fix with evidence. It never changes data.
  4. A human (the planner) approves or rejects each proposal. Every decision is
     written to an audit log.
  5. The LLM writes a short summary for the planner.

Run
  Offline demo, no API key needed (a fixed script plays the LLM's role):
      py agent.py --offline
  With a real LLM (Anthropic Claude API):
      pip install anthropic
      set ANTHROPIC_API_KEY=your-key        (Windows cmd)
      py agent.py

Out
  agent_report.md      summary for the planner
  proposed_fixes.csv   every fix the agent proposed, with the planner's decision
"""

import argparse
import json
import os
from datetime import datetime

import pandas as pd

import check_data as cd

MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-5-5")
DATA_PATH = "lot_history.csv"

CHECK_DESCRIPTIONS = {
    "duplicate_record": "Rows that are exact copies of an earlier row.",
    "missing_tool_id": "Steps with no tool recorded.",
    "missing_track_out": "Steps with a track-in but no track-out.",
    "track_out_before_track_in": "Steps where track-out is earlier than track-in.",
    "invalid_wafer_qty": f"Wafer quantity outside 1-{cd.MAX_WAFERS}.",
    "unknown_product": "Product code not in the product master data.",
    "extreme_step_duration": f"Steps longer than {cd.EXTREME_STEP_HOURS} hours.",
}

SYSTEM_PROMPT = f"""You are a data-check assistant for production planners in a semiconductor fab.
Goal: prepare the lot history data for cycle-time forecasting.

Rules you must follow:
- Use the tools to run checks. Decide which checks are relevant; you may run all of them.
- Severity: 'block' = cannot be used for forecasting; 'review' = may be real, a planner decides;
  'fix' = safe to fix automatically but must be logged.
- For 'review' issues, investigate with get_lot_records before deciding anything.
- Only call propose_fix when the data gives clear evidence: the wrong value is a clear variant
  of a valid code (separator, case or extra space) AND the other steps of the same lot show
  that code. Always state the evidence.
- Never propose a fix for placeholder values such as UNKNOWN; ask the planner a neutral question.
- Never claim you changed the data. You only propose; the planner decides.
- Do NOT propose fixes for long step durations: only the planner knows whether a lot was on
  hold or a tool was down. Flag them for confirmation instead.
- Valid products: {sorted(cd.VALID_PRODUCTS)}.

When you are done, reply with a short summary for the planner, in English, with these
sections: 1) Data status, 2) Proposed fixes (with evidence), 3) Items that need the
planner's decision and why, 4) Effect on cycle-time forecasting."""

TOOLS = [
    {
        "name": "list_checks",
        "description": "List the available data checks and their severity.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "run_check",
        "description": "Run one data check on the lot history and return the issues found.",
        "input_schema": {
            "type": "object",
            "properties": {"check_name": {"type": "string", "enum": list(CHECK_DESCRIPTIONS)}},
            "required": ["check_name"],
        },
    },
    {
        "name": "get_lot_records",
        "description": "Return all step records of one lot, to look for evidence.",
        "input_schema": {
            "type": "object",
            "properties": {"lot_id": {"type": "string"}},
            "required": ["lot_id"],
        },
    },
    {
        "name": "propose_fix",
        "description": "Propose a correction to one cell. It is NOT applied; a planner must approve it.",
        "input_schema": {
            "type": "object",
            "properties": {
                "row": {"type": "integer", "description": "Row number as in Excel"},
                "field": {"type": "string"},
                "new_value": {"type": "string"},
                "evidence": {"type": "string"},
            },
            "required": ["row", "field", "new_value", "evidence"],
        },
    },
]


class Toolbox:
    """The agent's tools. They wrap the rule checks from Step 1."""

    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.all_issues = cd.run_checks(df)
        self.proposals = []
        self.log = []  # every tool call, for the audit trail

    def call(self, name: str, args: dict) -> str:
        self.log.append({"time": datetime.now().isoformat(timespec="seconds"), "tool": name, "args": args})
        if name == "list_checks":
            return json.dumps(
                [{"check": k, "severity": cd.SEVERITY[k], "description": v} for k, v in CHECK_DESCRIPTIONS.items()]
            )
        if name == "run_check":
            found = self.all_issues[self.all_issues["check"] == args["check_name"]]
            return found.to_json(orient="records", date_format="iso")
        if name == "get_lot_records":
            lot = self.df[self.df["lot_id"] == args["lot_id"]].sort_values("step_no")
            cols = ["row", "lot_id", "product", "priority", "step_no", "step_name", "tool_id",
                    "wafer_qty", "track_in", "track_out"]
            return lot[cols].to_json(orient="records", date_format="iso")
        if name == "propose_fix":
            current = self.df.loc[self.df["row"] == args["row"], args["field"]]
            self.proposals.append({
                "row": args["row"],
                "field": args["field"],
                "current_value": current.iloc[0] if len(current) else None,
                "proposed_value": args["new_value"],
                "evidence": args["evidence"],
            })
            return "Proposal recorded. It will be shown to the planner for approval."
        return f"Unknown tool: {name}"


def run_llm_agent(tools: Toolbox, max_turns: int = 25) -> str:
    """The agent loop: the LLM calls tools until it is ready to answer."""
    import anthropic

    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": f"Check the lot history in {DATA_PATH} and prepare it for forecasting."}]
    for _ in range(max_turns):
        response = client.messages.create(
            model=MODEL, max_tokens=2000, system=SYSTEM_PROMPT, tools=TOOLS, messages=messages
        )
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")
        results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  agent -> {block.name}({block.input})")
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": tools.call(block.name, block.input)})
        messages.append({"role": "user", "content": results})
    return "Stopped: the agent used too many steps."


def run_offline_agent(tools: Toolbox) -> str:
    """A fixed script that plays the LLM's role, so the flow can be seen without an API key."""
    lines = ["(Offline demo: a fixed script, not an LLM.)", ""]
    checks = json.loads(tools.call("list_checks", {}))
    counts = {}
    for c in checks:
        found = json.loads(tools.call("run_check", {"check_name": c["check"]}))
        counts[c["check"]] = len(found)
        if c["check"] == "unknown_product":
            for issue in found:
                lot = pd.DataFrame(json.loads(tools.call("get_lot_records", {"lot_id": issue["lot_id"]})))
                valid = lot[lot["product"].isin(cd.VALID_PRODUCTS)]["product"]
                # propose only for a clear variant of a valid code (separator, case, spaces);
                # placeholders such as UNKNOWN are left to the planner
                current = lot.loc[lot["row"] == issue["row"], "product"]
                norm = str(current.iloc[0]).strip().upper().replace("_", "-") if len(current) else ""
                if len(valid) and valid.nunique() == 1 and norm == valid.iloc[0]:
                    tools.call("propose_fix", {
                        "row": issue["row"], "field": "product", "new_value": valid.iloc[0],
                        "evidence": f"The other {len(valid)} steps of {issue['lot_id']} are all {valid.iloc[0]}.",
                    })
    lines.append("1) Data status: " + ", ".join(f"{k}={v}" for k, v in counts.items() if v))
    lines.append(f"2) Proposed fixes: {len(tools.proposals)} (see proposed_fixes.csv)")
    lines.append("3) Needs planner decision: long steps (lot on hold or tool down?), missing tool ids, "
                 "and placeholder product codes such as UNKNOWN (please confirm the product in the MES).")
    lines.append("4) Lots with blocking issues are excluded from cycle-time forecasting.")
    return "\n".join(lines)


def human_review(proposals: list) -> pd.DataFrame:
    """The human-in-the-loop step: the planner approves or rejects each proposal."""
    print(f"\nThe agent proposed {len(proposals)} fix(es). Please review each one.\n")
    for p in proposals:
        print(f"Row {p['row']}: {p['field']} '{p['current_value']}' -> '{p['proposed_value']}'")
        print(f"  Evidence: {p['evidence']}")
        answer = input("  Approve? (y/n): ").strip().lower()
        p["decision"] = "approved" if answer == "y" else "rejected"
        p["decided_at"] = datetime.now().isoformat(timespec="seconds")
    return pd.DataFrame(proposals)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="run without an LLM")
    args = parser.parse_args()

    tools = Toolbox(cd.load(DATA_PATH))
    print("Running agent...\n")
    summary = run_offline_agent(tools) if args.offline else run_llm_agent(tools)

    decisions = human_review(tools.proposals) if tools.proposals else pd.DataFrame()
    decisions.to_csv("proposed_fixes.csv", index=False)

    with open("agent_report.md", "w", encoding="utf-8") as f:
        f.write("# Agent report for the planner\n\n" + summary + "\n\n")
        f.write(f"## Planner decisions\n\n{decisions.to_markdown(index=False) if len(decisions) else 'None'}\n\n")
        f.write(f"## Tool calls (audit trail)\n\n{pd.DataFrame(tools.log).to_markdown(index=False)}\n")
    print("\n" + summary)
    print("\nSaved: agent_report.md, proposed_fixes.csv")


if __name__ == "__main__":
    main()
