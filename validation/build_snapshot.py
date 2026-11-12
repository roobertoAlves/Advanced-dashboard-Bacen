"""Build the offline snapshot (CSV per SGS series + manifest.json)."""
import argparse
import json
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

from validation.sgs_client import SGSError, fetch_series

DEFAULT_SEED = Path("powerquery/seed/dim_indicador.csv")


def load_seed(path: Path) -> pd.DataFrame:
    """Read the indicator seed CSV."""
    return pd.read_csv(path, encoding="utf-8")


def write_series_csv(df: pd.DataFrame, path: Path) -> None:
    """Write Data,Valor as ISO dates, decimal point, LF, no index."""
    out = pd.DataFrame(
        {"Data": pd.to_datetime(df["Data"]).dt.strftime("%Y-%m-%d"), "Valor": df["Valor"]}
    )
    out.to_csv(
        path, index=False, encoding="utf-8", lineterminator="\n", float_format=None
    )


def build_snapshot(
    seed: pd.DataFrame, out_dir: Path, start: date, end: date, fetcher=fetch_series
) -> dict:
    """Fetch every seed series, write CSVs and manifest; return the manifest."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    series = {}
    for row in seed.itertuples(index=False):
        code = int(row.CodigoSGS)
        series_start = date.fromisoformat(str(row.SeriesStart)[:10])
        daily = row.Periodicity == "Daily"
        try:
            df, dropped, future = fetcher(code, max(start, series_start), end, daily)
        except SGSError as exc:
            raise RuntimeError(
                f"SGS series {code} failed (status {exc.status}): {exc.url}"
            ) from exc
        write_series_csv(df, out_dir / f"sgs_{code}.csv")
        empty = df.empty
        series[str(code)] = {
            "rows": int(len(df)),
            "dropped_rows": int(dropped),
            "future_rows": int(future),
            "first_date": None if empty else df["Data"].min().strftime("%Y-%m-%d"),
            "last_date": None if empty else df["Data"].max().strftime("%Y-%m-%d"),
        }
    manifest = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "series": series,
    }
    with open(out_dir / "manifest.json", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    return manifest


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Build the BCB SGS snapshot.")
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat, default=None)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--seed", type=Path, default=DEFAULT_SEED)
    args = parser.parse_args(argv)
    seed = load_seed(args.seed)
    manifest = build_snapshot(seed, args.out, args.start, args.end or date.today())
    names = dict(zip(seed["CodigoSGS"].astype(str), seed["Name"]))
    total = 0
    for code, info in manifest["series"].items():
        total += info["rows"]
        print(f"{code} {names[code]} {info['rows']} {info['last_date']}")
    print(f"{len(manifest['series'])} series, {total} rows -> {args.out}")


if __name__ == "__main__":
    main()
