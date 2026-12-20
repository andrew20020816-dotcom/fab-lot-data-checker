"""
Step 1a - Generate synthetic semiconductor production (lot) data.

Each row is one lot passing through one process step ("track-in" to "track-out").
Some errors are injected on purpose, and every injected error is written to
ground_truth.csv, so the checker can later be scored against a known answer
(the "manually prepared benchmark" idea in ANMA.2).

Run:  python generate_data.py
Out:  lot_history.csv, ground_truth.csv
"""

import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

SEED = 42
N_LOTS = 120
START = datetime(2026, 10, 1, 6, 0)

# A simplified process route. Real fabs have hundreds of steps;
# here each product repeats a short route.
ROUTE = [
    # (step name, tool group, typical hours in step incl. queue)
    ("Clean", "CLN", 2.0),
    ("Oxidation", "FUR", 6.0),
    ("Lithography", "LIT", 4.0),
    ("Etch", "ETC", 3.0),
    ("Implant", "IMP", 2.5),
    ("Deposition", "DEP", 5.0),
    ("CMP", "CMP", 2.5),
    ("Metrology", "MET", 1.0),
]
TOOLS_PER_GROUP = 3
PRODUCTS = {"DRAM-A": 1.0, "LOGIC-B": 1.3, "PMIC-C": 0.8}  # route-time multiplier
PRIORITIES = ["Normal"] * 8 + ["Hot"] * 2


def build_clean_data(rng: random.Random, nprng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for i in range(N_LOTS):
        lot_id = f"L{26000 + i}"
        product = rng.choice(list(PRODUCTS))
        priority = rng.choice(PRIORITIES)
        wafer_qty = rng.choice([25, 25, 25, 24, 23])
        # lots are released into the fab over about 40 days
        t = START + timedelta(hours=rng.uniform(0, 40 * 24))
        for step_no, (step, group, hours) in enumerate(ROUTE, start=1):
            # queue time before the step, shorter for Hot lots
            queue = nprng.gamma(2.0, 1.5) * (0.5 if priority == "Hot" else 1.0)
            t_in = t + timedelta(hours=queue)
            process = max(0.3, nprng.normal(hours * PRODUCTS[product], hours * 0.15))
            t_out = t_in + timedelta(hours=process)
            rows.append(
                {
                    "lot_id": lot_id,
                    "product": product,
                    "priority": priority,
                    "step_no": step_no,
                    "step_name": step,
                    "tool_id": f"{group}-{rng.randint(1, TOOLS_PER_GROUP):02d}",
                    "wafer_qty": wafer_qty,
                    "track_in": t_in,
                    "track_out": t_out,
                }
            )
            t = t_out
    return pd.DataFrame(rows)


def inject_errors(df: pd.DataFrame, rng: random.Random) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Inject realistic data problems and record each one."""
    df = df.copy()
    df["track_in"] = df["track_in"].astype(object)
    df["track_out"] = df["track_out"].astype(object)
    truth = []
    used = set()

    def pick(n):
        # each row gets at most one injected error, so the answer key stays clear
        chosen = rng.sample([i for i in df.index if i not in used], n)
        used.update(chosen)
        return chosen

    # 1. Missing tool id (operator forgot to scan the tool)
    for idx in pick(6):
        df.at[idx, "tool_id"] = None
        truth.append((df.at[idx, "lot_id"], int(df.at[idx, "step_no"]), "missing_tool_id"))

    # 2. Track-out earlier than track-in (clock or typing error)
    for idx in pick(5):
        t_in = df.at[idx, "track_in"]
        df.at[idx, "track_out"] = t_in - timedelta(hours=rng.uniform(0.5, 3))
        truth.append((df.at[idx, "lot_id"], int(df.at[idx, "step_no"]), "track_out_before_track_in"))

    # 3. Missing track-out (lot still in step, or record never closed)
    for idx in pick(4):
        df.at[idx, "track_out"] = None
        truth.append((df.at[idx, "lot_id"], int(df.at[idx, "step_no"]), "missing_track_out"))

    # 4. Impossible wafer quantity (a lot holds at most 25 wafers)
    for idx in pick(4):
        df.at[idx, "wafer_qty"] = rng.choice([0, 50, 250])
        truth.append((df.at[idx, "lot_id"], int(df.at[idx, "step_no"]), "invalid_wafer_qty"))

    # 5. Extremely long step (e.g. tool down, lot on hold) - real but needs review
    for idx in pick(5):
        t_in = df.at[idx, "track_in"]
        if df.at[idx, "track_out"] is not None:
            df.at[idx, "track_out"] = t_in + timedelta(hours=rng.uniform(60, 120))
            truth.append((df.at[idx, "lot_id"], int(df.at[idx, "step_no"]), "extreme_step_duration"))

    # 6. Unknown product code (master-data mismatch)
    for idx in pick(3):
        real = df.at[idx, "product"]
        # realistic variants of the lot's real product: wrong separator, wrong case
        # plus a trailing space, or a placeholder code
        df.at[idx, "product"] = rng.choice([real.replace("-", "_"), real.title() + " ", "UNKNOWN"])
        truth.append((df.at[idx, "lot_id"], int(df.at[idx, "step_no"]), "unknown_product"))

    # 7. Exact duplicate records (same event uploaded twice)
    dup_rows = df.loc[pick(4)]
    for _, r in dup_rows.iterrows():
        truth.append((r["lot_id"], int(r["step_no"]), "duplicate_record"))
    df = pd.concat([df, dup_rows], ignore_index=True)

    truth_df = pd.DataFrame(truth, columns=["lot_id", "step_no", "error_type"])
    df = df.sample(frac=1, random_state=SEED).reset_index(drop=True)  # shuffle like a raw export
    return df, truth_df


def main():
    rng = random.Random(SEED)
    nprng = np.random.default_rng(SEED)
    clean = build_clean_data(rng, nprng)
    dirty, truth = inject_errors(clean, rng)

    for col in ["track_in", "track_out"]:
        dirty[col] = pd.to_datetime(dirty[col]).dt.strftime("%Y-%m-%d %H:%M")

    dirty.to_csv("lot_history.csv", index=False)
    truth.to_csv("ground_truth.csv", index=False)
    print(f"lot_history.csv : {len(dirty)} rows, {dirty['lot_id'].nunique()} lots")
    print(f"ground_truth.csv: {len(truth)} injected errors")
    print(truth["error_type"].value_counts().to_string())


if __name__ == "__main__":
    main()
