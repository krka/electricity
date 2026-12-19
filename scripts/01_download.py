"""Download raw data into data/raw/ (skips files already present).

Sources:
  - OPSD time_series 2020-10-06, 60min singleindex: hourly load/wind/solar 2015-2020
    (ENTSO-E Transparency derived). https://data.open-power-system-data.org/time_series/
  - Renewables.ninja country downloads: hourly national capacity factors 1980-2024
    (MERRA-2 reanalysis; wind = current fleet, total on+offshore; PV national).
    License CC BY-NC 4.0. Cite Pfenninger & Staffell (2016), Staffell & Pfenninger (2016).
"""
import pathlib
import time
import urllib.request

RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"
COUNTRIES = ["SE", "NO", "DK", "FI", "DE", "FR", "GB", "NL", "BE", "AT",
             "PL", "CZ", "CH", "ES", "PT", "IT", "IE"]

FILES = {
    "opsd_60min.csv": "https://data.open-power-system-data.org/time_series/2020-10-06/"
                      "time_series_60min_singleindex.csv",
}
for c in COUNTRIES:
    base = f"https://www.renewables.ninja/country_downloads/{c}/"
    FILES[f"ninja/pv_{c}.csv"] = base + f"ninja-pv-country-{c}-national-merra2.csv"
    FILES[f"ninja/wind_{c}.csv"] = base + f"ninja-wind-country-{c}-current_total-merra2.csv"


def main():
    for name, url in FILES.items():
        dest = RAW / name
        if dest.exists() and dest.stat().st_size > 1000:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        print("GET", url)
        req = urllib.request.Request(url, headers={"User-Agent": "research-script"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                dest.write_bytes(r.read())
        except Exception as e:  # some countries may lack an offshore/total file
            print("  FAILED:", e)
        time.sleep(1)


if __name__ == "__main__":
    main()
