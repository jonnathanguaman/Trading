"""Split a 1m CSV into one file per UTC year: split_years.py <csv> <out_dir> <prefix>.

Each year then runs as an independent backtest (cold start), so years can run in parallel.
"""
import sys
from pathlib import Path


def main(src: str, out_dir: str, prefix: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    with open(src, encoding="utf-8") as f:
        header = f.readline()
        for line in f:
            year = line[:4]
            if year not in files:
                files[year] = open(out / f"{prefix}{year}.csv", "w", encoding="utf-8")
                files[year].write(header)
            files[year].write(line)
    for year, handle in files.items():
        handle.close()
        print(out / f"{prefix}{year}.csv")


if __name__ == "__main__":
    main(*sys.argv[1:4])
