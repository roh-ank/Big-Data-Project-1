"""
Send a Gmail SMTP message listing states whose peak EF2+ tornado month(s) include May.

Create a .env file in this folder (never commit it) with either:

  GMAIL_APP_PASSWORD=<your Gmail app password>
  GMAIL_USER=<your Gmail address>   (optional; defaults to sender)

or:

  EMAIL=<your Gmail address>
  PASSWORD=<your Gmail app password>

Spaces in app passwords are ignored when logging in.

Use an App Password: Google Account > Security > 2-Step Verification > App passwords.
"""

from __future__ import annotations

import os
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

SENDER = "baxbrosbaxbros@gmail.com"
RECIPIENT = "cmdemena@ucdavis.edu"
SUBJECT = "BAX423 Tornado Watch"

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587

PEAK_CSV = "peak_month_per_state.csv"
PEAK_MONTH_COL = "peak_month(s)"


def _pretty_state(name: str) -> str:
    """NOAA uses ALL CAPS state names; use title case for the email body."""
    return str(name).strip().title()


def _states_with_may_peak(csv_path: Path) -> list[str]:
    df = pd.read_csv(csv_path)
    if PEAK_MONTH_COL not in df.columns or "STATE" not in df.columns:
        raise ValueError(f"{csv_path} must have STATE and {PEAK_MONTH_COL!r} columns")

    out: list[str] = []
    for _, row in df.iterrows():
        raw = row[PEAK_MONTH_COL]
        if pd.isna(raw):
            continue
        months = [m.strip() for m in str(raw).split(",")]
        if "May" in months:
            out.append(_pretty_state(row["STATE"]))
    return sorted(out)


def _format_state_list(names: list[str]) -> str:
    if not names:
        return "no states listed with May as a peak month in the dataset"
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f", and {names[-1]}"


def main() -> int:
    root = Path(__file__).resolve().parent
    load_dotenv(root / ".env")

    password = os.environ.get("GMAIL_APP_PASSWORD") or os.environ.get("PASSWORD")
    if not password:
        print(
            "Missing Gmail app password in .env: set GMAIL_APP_PASSWORD or PASSWORD.",
            file=sys.stderr,
        )
        return 1
    password = password.replace(" ", "").strip()

    user = (
        os.environ.get("GMAIL_USER")
        or os.environ.get("EMAIL")
        or SENDER
    ).strip()

    peak_path = root / PEAK_CSV
    if not peak_path.is_file():
        print(f"Missing {peak_path}", file=sys.stderr)
        return 1

    states = _states_with_may_peak(peak_path)
    state_phrase = _format_state_list(states)

    body = f"Avoid {state_phrase} in the month of May.\n\nFrom The Boys"

    # First working version: default EmailMessage + set_content + send_message.
    # Custom policies, hand-built MIME, and sendmail() changed how Gmail rendered the body.
    msg = EmailMessage()
    msg["Subject"] = SUBJECT
    msg["From"] = SENDER
    msg["To"] = RECIPIENT
    msg.set_content(body)

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(msg)

    print(f"Sent to {RECIPIENT} (May-peak states: {len(states)}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
