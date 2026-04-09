"""Analyze tornado_ef2plus.csv: state rankings, monthly frequency, peak month per state."""

from __future__ import annotations

import calendar
from pathlib import Path

import pandas as pd


def main() -> None:
    root = Path(__file__).resolve().parent
    src = root / "tornado_ef2plus.csv"

    df = pd.read_csv(src, low_memory=False)
    dt = pd.to_datetime(df["BEGIN_DATE_TIME"], format="%d-%b-%y %H:%M:%S", errors="coerce")
    bad = int(dt.isna().sum())
    if bad:
        print(f"Warning: {bad} row(s) had unparsable BEGIN_DATE_TIME and were excluded from month-based analyses.")

    df = df.assign(_month=dt.dt.month)
    df_month = df.loc[dt.notna()].copy()

    # --- Top 10 states by EF2+ tornado count ---
    state_counts = (
        df.groupby("STATE", dropna=False)
        .size()
        .rename("ef2plus_tornado_count")
        .sort_values(ascending=False)
        .reset_index()
    )
    state_ranked = state_counts.copy()
    state_ranked.insert(0, "rank", range(1, len(state_ranked) + 1))
    out_states = root / "states_ranking.csv"
    state_ranked.to_csv(out_states, index=False)

    print("Top 10 states by EF2+ tornado count (highest to lowest)")
    print(state_ranked.head(10).to_string(index=False))
    print(f"\nSaved: {out_states}\n")

    # --- Monthly frequency (January–December), month from BEGIN_DATE_TIME ---
    month_names = [calendar.month_name[m] for m in range(1, 13)]
    monthly = (
        df_month.groupby("_month", dropna=False)
        .size()
        .rename("ef2plus_tornado_count")
        .reindex(range(1, 13), fill_value=0)
        .reset_index()
        .rename(columns={"_month": "month"})
    )
    monthly["month_name"] = month_names
    out_monthly = root / "monthly_frequency.csv"
    monthly[["month_name", "ef2plus_tornado_count"]].to_csv(out_monthly, index=False)

    print("EF2+ tornadoes by month (all years), sorted January through December")
    disp_m = monthly[["month_name", "ef2plus_tornado_count"]].copy()
    print(disp_m.to_string(index=False))
    print(f"\nSaved: {out_monthly}\n")

    # --- Peak month(s) per state (ties listed together) ---
    sm = (
        df_month.groupby(["STATE", "_month"], dropna=False)
        .size()
        .rename("count")
        .reset_index()
    )
    peak_rows: list[dict] = []
    for state, g in sm.groupby("STATE", sort=False):
        mx = g["count"].max()
        tied = g.loc[g["count"] == mx, "_month"].sort_values()
        names = [calendar.month_name[int(m)] for m in tied]
        peak_rows.append(
            {
                "STATE": state,
                "peak_month_count": int(mx),
                "peak_month(s)": ", ".join(names),
            }
        )
    peak_df = pd.DataFrame(peak_rows).sort_values("STATE", kind="stable").reset_index(drop=True)
    out_peak = root / "peak_month_per_state.csv"
    peak_df.to_csv(out_peak, index=False)

    print("Peak month(s) per state (by BEGIN_DATE_TIME month); ties share one row")
    # Limit console width for very long tables
    pd.set_option("display.max_rows", 200)
    print(peak_df.to_string(index=False))
    print(f"\nSaved: {out_peak}")


if __name__ == "__main__":
    main()
