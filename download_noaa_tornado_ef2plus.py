from __future__ import annotations

import argparse
import re
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd


BASE_URL = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"


@dataclass(frozen=True)
class YearFile:
    year: int
    filename: str
    url: str


def _http_get_text(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            # Be a decent citizen; helps avoid some basic bot blocks.
            "User-Agent": "BAX-423 NOAA StormEvents downloader (python urllib)",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        return resp.read().decode(charset, errors="replace")


def _iter_matching_filenames(html: str, year: int) -> Iterable[str]:
    # The NCEI directory listing is a simple HTML index with <a href="...">.
    # We extract candidate filenames and choose the latest by lexicographic sort.
    #
    # Examples:
    # - StormEvents_details-ftp_v1.0_d2020_c20240917.csv.gz
    # - StormEvents_details-ftp_v1.0_d2020_c20240917.csv
    #
    # User requested: StormEvents_details-ftp_v1.0_d{YEAR}_*.csv
    # In practice these are often .csv.gz; we accept either.
    pattern = re.compile(
        rf'href="(?P<name>StormEvents_details-ftp_v1\.0_d{year}_[^"]+?\.csv(?:\.gz)?)"'
    )
    for m in pattern.finditer(html):
        yield m.group("name")


def resolve_year_file(year: int, base_url: str = BASE_URL) -> YearFile:
    html = _http_get_text(base_url)
    candidates = sorted(set(_iter_matching_filenames(html, year)))
    if not candidates:
        raise RuntimeError(
            f"No matching StormEvents details file found for year {year} at {base_url}"
        )
    filename = candidates[-1]  # latest by name (contains a cYYYYMMDD build date)
    return YearFile(year=year, filename=filename, url=f"{base_url}{filename}")


def download_if_needed(yf: YearFile, downloads_dir: Path) -> Path:
    downloads_dir.mkdir(parents=True, exist_ok=True)
    dest = downloads_dir / yf.filename
    if dest.exists() and dest.stat().st_size > 0:
        return dest

    tmp = dest.with_suffix(dest.suffix + ".part")
    if tmp.exists():
        tmp.unlink()

    req = urllib.request.Request(
        yf.url,
        headers={"User-Agent": "BAX-423 NOAA StormEvents downloader (python urllib)"},
    )
    with urllib.request.urlopen(req, timeout=300) as resp, tmp.open("wb") as f:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
    tmp.replace(dest)
    return dest


def load_and_filter(path: Path, year: int) -> pd.DataFrame:
    compression = "gzip" if path.name.lower().endswith(".gz") else None
    df = pd.read_csv(
        path,
        compression=compression,
        low_memory=False,
        dtype={"EVENT_TYPE": "string", "TOR_F_SCALE": "string"},
    )

    needed_cols = {"EVENT_TYPE", "TOR_F_SCALE"}
    missing = needed_cols - set(df.columns)
    if missing:
        raise RuntimeError(f"{path.name} missing expected columns: {sorted(missing)}")

    df2 = df[
        (df["EVENT_TYPE"] == "Tornado")
        & (df["TOR_F_SCALE"].isin(["EF2", "EF3", "EF4", "EF5"]))
    ].copy()
    # NOAA files may already include YEAR; normalize to the requested year.
    df2["YEAR"] = year
    return df2


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Download NOAA StormEvents details files (2020–2025), "
            "filter Tornado EF2+ rows, and save tornado_ef2plus.csv."
        )
    )
    parser.add_argument(
        "--start-year", type=int, default=2020, help="First year to download (default: 2020)"
    )
    parser.add_argument(
        "--end-year", type=int, default=2025, help="Last year to download (default: 2025)"
    )
    parser.add_argument(
        "--downloads-dir",
        type=Path,
        default=Path("downloads"),
        help="Directory to cache downloaded NOAA CSV files (default: downloads/)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("tornado_ef2plus.csv"),
        help="Output CSV path (default: tornado_ef2plus.csv)",
    )
    args = parser.parse_args(argv)

    if args.end_year < args.start_year:
        print("end-year must be >= start-year", file=sys.stderr)
        return 2

    frames: list[pd.DataFrame] = []
    year_counts: dict[int, int] = {}

    for year in range(args.start_year, args.end_year + 1):
        print(f"Resolving NOAA file for {year}...")
        yf = resolve_year_file(year)
        print(f"Downloading {yf.filename}...")
        local_path = download_if_needed(yf, args.downloads_dir)
        print(f"Reading + filtering {local_path.name}...")
        filtered = load_and_filter(local_path, year)
        year_counts[year] = int(len(filtered))
        frames.append(filtered)
        print(f"{year}: kept {year_counts[year]} rows")

    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    combined.to_csv(args.output, index=False)

    print("\nSaved:", str(args.output))
    print("Total rows:", int(len(combined)))
    print("Rows by year:")
    for year in range(args.start_year, args.end_year + 1):
        print(f"  {year}: {year_counts.get(year, 0)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

