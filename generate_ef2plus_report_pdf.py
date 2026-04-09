"""Build a PDF report summarizing EF2+ tornado analyses and fatality statistics."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
from fpdf import FPDF

from analyze_ef2plus_fatalities import mentions_mobile_or_trailer


def _load(root: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    tornado = pd.read_csv(root / "tornado_ef2plus.csv", low_memory=False)
    states = pd.read_csv(root / "states_ranking.csv")
    monthly = pd.read_csv(root / "monthly_frequency.csv")
    peak = pd.read_csv(root / "peak_month_per_state.csv")
    return tornado, states, monthly, peak


def _fatality_summary(df: pd.DataFrame) -> dict:
    df = df.copy()
    for col in ("DEATHS_DIRECT", "DEATHS_INDIRECT"):
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    sum_direct = int(df["DEATHS_DIRECT"].sum())
    sum_indirect = int(df["DEATHS_INDIRECT"].sum())
    combined = sum_direct + sum_indirect
    df = df.copy()
    df["deaths_combined"] = df["DEATHS_DIRECT"] + df["DEATHS_INDIRECT"]
    fatal = df.loc[df["deaths_combined"] > 0]
    n_fatal = len(fatal)
    n_mobile = int(fatal.apply(mentions_mobile_or_trailer, axis=1).sum())
    pct = round(100.0 * n_mobile / n_fatal, 1) if n_fatal else 0.0
    return {
        "sum_direct": sum_direct,
        "sum_indirect": sum_indirect,
        "grand_total": combined,
        "n_fatal": n_fatal,
        "n_mobile_trailer": n_mobile,
        "pct_mobile_trailer": pct,
    }


class ReportPDF(FPDF):
    def __init__(self) -> None:
        super().__init__()
        self.set_auto_page_break(auto=True, margin=14)

    def section_title(self, title: str) -> None:
        self.ln(4)
        self.set_font("Helvetica", "B", 12)
        self.multi_cell(self.epw, 8, title)
        self.set_font("Helvetica", "", 10)
        self.ln(1)

    def body_line(self, text: str) -> None:
        self.multi_cell(self.epw, 6, text)


def build_pdf(root: Path, out_path: Path) -> None:
    tornado, states, monthly, peak = _load(root)
    fat = _fatality_summary(tornado)

    pdf = ReportPDF()
    pdf.add_page()

    w = pdf.epw
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(w, 10, "NOAA Storm Events: EF2+ Tornado Analysis", align="C")
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(w, 7, "Tornadoes rated EF2, EF3, EF4, or EF5 (2020-2025)", align="C")
    pdf.ln(2)
    pdf.set_font("Helvetica", "I", 10)
    pdf.multi_cell(w, 6, "Prepared by: Rohan Kumar and Naseem Ali", align="C")
    pdf.multi_cell(
        w,
        6,
        f"Report generated: {date.today().isoformat()}",
        align="C",
    )
    pdf.set_font("Helvetica", "", 10)
    pdf.ln(4)
    pdf.body_line(
        "This report summarizes geographic and seasonal patterns of strong tornadoes using "
        "NOAA Storm Events detail records, along with direct and indirect death counts and "
        "narrative keyword screening for mobile homes and trailers among fatal reports."
    )

    # --- Top 10 states ---
    pdf.section_title("1. Top 10 states by EF2+ tornado count")
    top10 = states.head(10)
    with pdf.table(
        col_widths=(18, 75, 50),
        text_align=("CENTER", "LEFT", "RIGHT"),
        first_row_as_headings=True,
    ) as table:
        hr = table.row()
        hr.cell("Rank")
        hr.cell("State")
        hr.cell("EF2+ count")
        for _, r in top10.iterrows():
            row = table.row()
            row.cell(str(int(r["rank"])))
            row.cell(str(r["STATE"]))
            row.cell(str(int(r["ef2plus_tornado_count"])))

    # --- Monthly frequency ---
    pdf.section_title("2. EF2+ tornado frequency by month (all years)")
    pdf.body_line("Month is derived from the BEGIN_DATE_TIME field in the source data.")
    with pdf.table(
        col_widths=(95, 48),
        text_align=("LEFT", "RIGHT"),
        first_row_as_headings=True,
    ) as table:
        hr = table.row()
        hr.cell("Month")
        hr.cell("EF2+ count")
        for _, r in monthly.iterrows():
            row = table.row()
            row.cell(str(r["month_name"]))
            row.cell(str(int(r["ef2plus_tornado_count"])))

    # --- Peak month per state ---
    pdf.section_title("3. Peak month(s) per state")
    pdf.body_line(
        "For each state, the month(s) with the highest count of EF2+ tornadoes are listed. "
        "Ties show all months together, ordered January through December."
    )
    with pdf.table(
        col_widths=(52, 38, 90),
        text_align=("LEFT", "RIGHT", "LEFT"),
        first_row_as_headings=True,
    ) as table:
        hr = table.row()
        hr.cell("State")
        hr.cell("Peak count")
        hr.cell("Peak month(s)")
        for _, r in peak.iterrows():
            row = table.row()
            row.cell(str(r["STATE"]))
            row.cell(str(int(r["peak_month_count"])))
            row.cell(str(r["peak_month(s)"]))

    # --- Fatalities ---
    pdf.section_title("4. Deaths and fatal reports")
    pdf.body_line(
        "Fatal reports are rows where DEATHS_DIRECT + DEATHS_INDIRECT is greater than zero. "
        "Narrative screening uses case-insensitive matches for: mobile home, mobile homes, "
        "trailer, and trailers (whole words) in EPISODE_NARRATIVE or EVENT_NARRATIVE."
    )
    with pdf.table(
        col_widths=(115, 65),
        text_align=("LEFT", "RIGHT"),
        first_row_as_headings=True,
    ) as table:
        rows = [
            ("Sum of DEATHS_DIRECT", str(fat["sum_direct"])),
            ("Sum of DEATHS_INDIRECT", str(fat["sum_indirect"])),
            ("Combined deaths (grand total)", str(fat["grand_total"])),
            ("Number of fatal reports", str(fat["n_fatal"])),
            (
                "Fatal reports mentioning mobile homes or trailers",
                str(fat["n_mobile_trailer"]),
            ),
            (
                "Percentage of fatal reports (mobile / trailer mentions)",
                f"{fat['pct_mobile_trailer']}%",
            ),
        ]
        hr = table.row()
        hr.cell("Metric")
        hr.cell("Value")
        for label, val in rows:
            row = table.row()
            row.cell(label)
            row.cell(val)

    pdf.ln(6)
    w = pdf.epw
    pdf.set_font("Helvetica", "B", 11)
    pdf.multi_cell(w, 7, "Summary")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(w, 6, f"Total deaths (direct + indirect): {fat['grand_total']}")
    pdf.multi_cell(w, 6, f"Fatal reports: {fat['n_fatal']}")
    pdf.multi_cell(
        w,
        6,
        f"Fatal reports with mobile home or trailer in narratives: {fat['n_mobile_trailer']} "
        f"({fat['pct_mobile_trailer']}% of fatal reports)",
    )
    pdf.ln(2)
    pdf.set_font("Helvetica", "I", 9)
    pdf.multi_cell(
        w,
        5,
        "Supporting CSV exports in this folder: states_ranking.csv, monthly_frequency.csv, "
        "peak_month_per_state.csv, and fatal_mobile_home_reports.csv.",
    )

    pdf.output(str(out_path))


def main() -> None:
    root = Path(__file__).resolve().parent
    out = root / "EF2plus_Tornado_Analysis_Report.pdf"
    build_pdf(root, out)
    print(f"Wrote: {out}")


if __name__ == "__main__":
    main()
