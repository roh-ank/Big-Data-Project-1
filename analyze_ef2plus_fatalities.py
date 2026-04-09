"""Fatality analysis for tornado_ef2plus.csv: deaths, fatal reports, mobile home / trailer mentions."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd


# Case-insensitive: mobile home(s), trailer(s); word boundaries avoid partial matches.
_MOBILE_TRAILER_RE = re.compile(
    r"\bmobile homes?\b|\btrailers?\b",
    re.IGNORECASE,
)


def _narrative_text(row: pd.Series) -> str:
    ep = row.get("EPISODE_NARRATIVE")
    ev = row.get("EVENT_NARRATIVE")
    parts = [
        "" if pd.isna(ep) else str(ep),
        "" if pd.isna(ev) else str(ev),
    ]
    return " ".join(parts)


def mentions_mobile_or_trailer(row: pd.Series) -> bool:
    return bool(_MOBILE_TRAILER_RE.search(_narrative_text(row)))


def main() -> None:
    root = Path(__file__).resolve().parent
    src = root / "tornado_ef2plus.csv"
    out = root / "fatal_mobile_home_reports.csv"

    df = pd.read_csv(src, low_memory=False)
    for col in ("DEATHS_DIRECT", "DEATHS_INDIRECT"):
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    sum_direct = int(df["DEATHS_DIRECT"].sum())
    sum_indirect = int(df["DEATHS_INDIRECT"].sum())
    grand_total = sum_direct + sum_indirect

    df["deaths_combined"] = df["DEATHS_DIRECT"] + df["DEATHS_INDIRECT"]
    fatal = df.loc[df["deaths_combined"] > 0].copy()
    n_fatal = len(fatal)

    fatal["mentions_mobile_trailer"] = fatal.apply(mentions_mobile_or_trailer, axis=1)
    mobile_subset = fatal.loc[fatal["mentions_mobile_trailer"]].copy()
    n_mobile = len(mobile_subset)

    pct = round(100.0 * n_mobile / n_fatal, 1) if n_fatal else 0.0

    to_save = mobile_subset.drop(
        columns=["mentions_mobile_trailer", "deaths_combined"], errors="ignore"
    )
    to_save.to_csv(out, index=False)

    print("Death totals (EF2+ tornadoes, 2020-2025)")
    print(f"  DEATHS_DIRECT sum:   {sum_direct}")
    print(f"  DEATHS_INDIRECT sum: {sum_indirect}")
    print(f"  Combined grand total: {grand_total}")
    print()
    print(f"Fatal reports (combined deaths > 0): {n_fatal}")
    print(
        f"Fatal reports mentioning mobile home(s) or trailer(s) "
        f"(EPISODE_NARRATIVE or EVENT_NARRATIVE): {n_mobile}"
    )
    print(f"Percentage of fatal reports with those mentions: {pct}%")
    print()
    print(f"Saved: {out}")
    print()
    print("--- Summary ---")
    print(f"Total deaths overall: {grand_total}")
    print(f"Number of fatal reports: {n_fatal}")
    print(
        f"Number of fatal reports mentioning mobile homes or trailers: {n_mobile}"
    )
    print(f"Percentage of fatal reports mentioning mobile homes or trailers: {pct}%")


if __name__ == "__main__":
    main()
