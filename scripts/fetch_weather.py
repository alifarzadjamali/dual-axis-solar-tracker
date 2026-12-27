"""Download one year of hourly weather for the site from NASA POWER and save it as CSV.

    uv run python scripts/fetch_weather.py

The CSV is committed, so the simulations run offline. Run this only to change the
site or the year.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from solar_tracker.solar_position import TEHRAN_LATITUDE, TEHRAN_LONGITUDE

API = "https://power.larc.nasa.gov/api/temporal/hourly/point"
COLUMNS = {
    "ALLSKY_SFC_SW_DWN": "ghi",
    "ALLSKY_SFC_SW_DNI": "dni",
    "ALLSKY_SFC_SW_DIFF": "dhi",
    "CLRSKY_SFC_SW_DWN": "ghi_clear",
    "T2M": "temp_c",
    "WS10M": "wind_ms",
}
ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--latitude", type=float, default=TEHRAN_LATITUDE)
    parser.add_argument("--longitude", type=float, default=TEHRAN_LONGITUDE)
    parser.add_argument("--year", type=int, default=2023)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "tehran_2023_hourly.csv")
    args = parser.parse_args()

    query = urlencode({
        "parameters": ",".join(COLUMNS), "community": "RE", "format": "JSON", "time-standard": "UTC",
        "latitude": args.latitude, "longitude": args.longitude,
        "start": f"{args.year}0101", "end": f"{args.year}1231",
    })
    with urlopen(f"{API}?{query}", timeout=120) as response:
        payload = json.load(response)
    fill = payload["header"]["fill_value"]
    series = payload["properties"]["parameter"]
    hours = sorted(series["ALLSKY_SFC_SW_DWN"])
    missing = sum(series[name][h] == fill for name in COLUMNS for h in hours)
    if missing:
        raise SystemExit(f"{missing} missing values; choose another year")

    args.out.parent.mkdir(exist_ok=True)
    with args.out.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["hour_utc", *COLUMNS.values()])
        for h in hours:
            stamp = f"{h[:4]}-{h[4:6]}-{h[6:8]}T{h[8:]}:00"
            writer.writerow([stamp, *(series[name][h] for name in COLUMNS)])
    print(f"{len(hours)} hours written to {args.out}")


if __name__ == "__main__":
    main()
