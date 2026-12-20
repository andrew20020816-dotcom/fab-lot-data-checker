"""
Step 1b - Rule-based data checks for lot history (the agent's "tools").

In Step 2, an LLM will decide which checks to run and write the planner summary.
For now, the checks are plain Python rules, so you can see exactly what each one does.

Run:  python check_data.py
In:   lot_history.csv  (and ground_truth.csv, if present, for scoring)
Out:  issues.csv, cycle_time_by_lot.csv, report.md
"""

import sys

import pandas as pd

VALID_PRODUCTS = {"DRAM-A", "LOGIC-B", "PMIC-C"}
MAX_WAFERS = 25
EXTREME_STEP_HOURS = 48  # a step longer than this needs a human to look

# Severity tells the planner what to do with the record:
#   block  - the record cannot be used for cycle-time forecasting until fixed
#   review - the record may be real (e.g. a lot on hold), a planner must confirm
#   fix    - safe to fix automatically, but the fix is logged
SEVERITY = {
    "duplicate_record": "fix",
    "missing_tool_id": "review",
    "missing_track_out": "block",
    "track_out_before_track_in": "block",
    "invalid_wafer_qty": "block",
    "unknown_product": "review",
    "extreme_step_duration": "review",
}


def load(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["track_in"] = pd.to_datetime(df["track_in"], errors="coerce")
    df["track_out"] = pd.to_datetime(df["track_out"], errors="coerce")
    df["row"] = df.index + 2  # row number as seen in Excel (header is row 1)
    return df


def issue(rows: pd.DataFrame, check: str, detail) -> pd.DataFrame:
    out = rows[["row", "lot_id", "step_no", "step_name"]].copy()
    out["check"] = check
    out["severity"] = SEVERITY[check]
    out["detail"] = rows.apply(detail, axis=1) if len(rows) else []
    return out


def run_checks(df: pd.DataFrame) -> pd.DataFrame:
    found = []

    dup = df[df.duplicated(subset=[c for c in df.columns if c != "row"], keep="first")]
    found.append(issue(dup, "duplicate_record", lambda r: "Exact copy of an earlier row"))

    m = df["tool_id"].isna()
    found.append(issue(df[m], "missing_tool_id", lambda r: "No tool recorded for this step"))

    m = df["track_out"].isna()
    found.append(issue(df[m], "missing_track_out", lambda r: "Step has a track-in but no track-out"))

    m = df["track_out"] < df["track_in"]
    found.append(issue(df[m], "track_out_before_track_in",
                       lambda r: f"Track-out {r.track_out} is before track-in {r.track_in}"))

    m = (df["wafer_qty"] <= 0) | (df["wafer_qty"] > MAX_WAFERS)
    found.append(issue(df[m], "invalid_wafer_qty",
                       lambda r: f"Wafer qty {r.wafer_qty} outside 1-{MAX_WAFERS}"))

    m = ~df["product"].isin(VALID_PRODUCTS)
    found.append(issue(df[m], "unknown_product", lambda r: f"Product '{r['product']}' not in master data"))

    hours = (df["track_out"] - df["track_in"]).dt.total_seconds() / 3600
    m = hours > EXTREME_STEP_HOURS
    found.append(issue(df[m], "extreme_step_duration",
                       lambda r: f"Step took {hours[r.name]:.0f} h (limit {EXTREME_STEP_HOURS} h)"))

    issues = pd.concat(found, ignore_index=True).sort_values(["severity", "lot_id", "step_no"])
    return issues


def cycle_time(df: pd.DataFrame, issues: pd.DataFrame) -> pd.DataFrame:
    """Lot cycle time = last track-out minus first track-in, using only usable lots."""
    blocked_lots = set(issues.loc[issues["severity"] == "block", "lot_id"])
    clean = df.drop_duplicates(subset=[c for c in df.columns if c != "row"])
    g = clean.groupby("lot_id").agg(
        product=("product", "first"),
        priority=("priority", "first"),
        steps=("step_no", "nunique"),
        first_in=("track_in", "min"),
        last_out=("track_out", "max"),
    )
    g["cycle_time_h"] = (g["last_out"] - g["first_in"]).dt.total_seconds() / 3600
    g["usable_for_forecast"] = ~g.index.isin(blocked_lots)
    return g.reset_index()


def score(issues: pd.DataFrame, truth_path: str) -> str:
    """Compare what the checks found with the answer key (ground truth)."""
    try:
        truth = pd.read_csv(truth_path)
    except FileNotFoundError:
        return "_No ground_truth.csv found, scoring skipped._\n"
    found = set(zip(issues["lot_id"], issues["step_no"], issues["check"]))
    expected = set(zip(truth["lot_id"], truth["step_no"], truth["error_type"]))
    tp = len(found & expected)
    precision = tp / len(found) if found else 0
    recall = tp / len(expected) if expected else 0
    lines = [
        f"- Injected errors: {len(expected)}",
        f"- Issues flagged: {len(found)}",
        f"- Correctly flagged: {tp}",
        f"- Precision (flags that were real errors): {precision:.0%}",
        f"- Recall (real errors that were flagged): {recall:.0%}",
    ]
    missed = expected - found
    extra = found - expected
    if missed:
        lines.append(f"- Missed: {sorted(missed)}")
    if extra:
        lines.append(f"- Flagged but not in answer key: {sorted(extra)}")
    return "\n".join(lines) + "\n"


def write_report(df, issues, ct, scoring) -> str:
    usable = ct[ct["usable_for_forecast"] & ct["cycle_time_h"].notna()]
    by_product = usable.groupby("product")["cycle_time_h"].describe()[["count", "mean", "50%", "max"]]
    by_product.columns = ["lots", "mean_h", "median_h", "max_h"]

    q1, q3 = usable["cycle_time_h"].quantile([0.25, 0.75])
    long_lots = usable[usable["cycle_time_h"] > q3 + 1.5 * (q3 - q1)]

    review = issues[issues["severity"] == "review"]
    md = [
        "# Lot data check report",
        "",
        f"Rows checked: {len(df)} | Lots: {df['lot_id'].nunique()} | Issues: {len(issues)}",
        "",
        "## Issues by type",
        issues.groupby(["severity", "check"]).size().rename("count").reset_index().to_markdown(index=False),
        "",
        "## Needs a planner's decision (severity = review)",
        review[["row", "lot_id", "step_no", "check", "detail"]].to_markdown(index=False) if len(review) else "None",
        "",
        "## Cycle time of usable lots (hours)",
        by_product.round(1).to_markdown(),
        "",
        f"Lots excluded from forecasting (blocking issues): {int((~ct['usable_for_forecast']).sum())}",
        "",
        "## Unusually long lots (above Q3 + 1.5 x IQR)",
        long_lots[["lot_id", "product", "priority", "cycle_time_h"]].round(1).to_markdown(index=False)
        if len(long_lots) else "None",
        "",
        "## Check accuracy vs answer key",
        scoring,
    ]
    return "\n".join(md)


def main():
    data_path = sys.argv[1] if len(sys.argv) > 1 else "lot_history.csv"
    df = load(data_path)
    issues = run_checks(df)
    ct = cycle_time(df, issues)
    scoring = score(issues, "ground_truth.csv")

    issues.to_csv("issues.csv", index=False)
    ct.to_csv("cycle_time_by_lot.csv", index=False)
    report = write_report(df, issues, ct, scoring)
    with open("report.md", "w", encoding="utf-8") as f:
        f.write(report)
    print(report)


if __name__ == "__main__":
    main()
