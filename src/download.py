"""Download the public housing datasets into data/raw.

1. Zillow Research (https://www.zillow.com/research/data/): Home Value Index by metro and state,
   Observed Rent Index by metro. Free to use with attribution to Zillow.
2. Ames, Iowa house sales: De Cock, D. (2011), Journal of Statistics Education 19(3).

Run:  python src/download.py
"""
from __future__ import annotations

from pathlib import Path

import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
Z = "https://files.zillowstatic.com/research/public_csvs"
SOURCES = {
    "Metro_zhvi.csv": f"{Z}/zhvi/Metro_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv",
    "State_zhvi.csv": f"{Z}/zhvi/State_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv",
    "Metro_zori.csv": f"{Z}/zori/Metro_zori_uc_sfrcondomfr_sm_month.csv",
    "AmesHousing.txt": "https://jse.amstat.org/v19n3/decock/AmesHousing.txt",
}


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        r = requests.get(url, timeout=120, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        (RAW / name).write_bytes(r.content)
        print(f"{name:18s} {len(r.content) / 1e6:5.1f} MB")


if __name__ == "__main__":
    main()
