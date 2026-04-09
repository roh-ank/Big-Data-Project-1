# BAX-423 NOAA Tornado EF2+ Dataset

This repo contains a small utility script to download NOAA Storm Events **details** CSV files for 2020–2025, filter to **Tornado** events with **EF2+** intensity (EF2–EF5), and output a combined CSV.

## Setup

Install dependencies:

```bash
py -m pip install -r requirements.txt
```

## Run

```bash
py download_noaa_tornado_ef2plus.py
```

Outputs:

- `tornado_ef2plus.csv` (combined, filtered rows)
- `downloads/` (cached raw NOAA files)

## Options

```bash
py download_noaa_tornado_ef2plus.py --start-year 2020 --end-year 2025 --output tornado_ef2plus.csv
```

