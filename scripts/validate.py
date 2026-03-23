from pathlib import Path
import json
import pandas as pd
from datetime import datetime
import argparse
import sys
import logging

logging.basicConfig(level = logging.INFO, format = "%(asctime)s %(levelname)s %(message)s")

DEFAULT_MANIFEST = Path("data/raw/manifest.json")

def load_manifest(manifest_path: Path = DEFAULT_MANIFEST):
    if not manifest_path.exists():
        raise FileNotFoundError(f"Path error; {manifest_path}")
    with open(manifest_path, "r", encoding = "utf-8") as f:
        return json.load(f)

def validate_basic(manifest: dict, expected_columns: list = None):
    file_path = Path(manifest["file"])
    if not file_path.exists():
        raise FileNotFoundError(f"archive not found: {file_path}")

    df = pd.read_csv(file_path, low_memory = False)
    results = {"file" : str(file_path), "rows": len(df), "columns": list(df.columns)}

    if results["rows"] == 0:
        raise ValueError("Empty archive")

    if expected_columns:
        missing = [c for c in expected_columns if c not in results["columns"]]
        if missing:
            raise ValueError(f"Missing columns: {missing}")

    return df, results


def validate_dates_list(df: pd.DataFrame, date_cols: list):
    out = {}
    for c in date_cols:
        if c not in df.columns:
            out[c] = {"error" : "columns_missing"}
            continue

        converted = pd.to_datetime(df[c], errors = "coerce")
        n_null = int(converted.isna().sum())
        min_date = None if converted.isna().all() else str(converted.min())
        max_date = None if converted.isna().all() else str(converted.max())
        out[c] = {"date_nulls": n_null, "min_date": min_date, "max_date": max_date}
        df[c] = converted

    return out


def validate_duplicates(df: pd.DataFrame, subset: list = None):
    subset = subset or list(df.columns)
    dup_count = int(df.duplicated(subset = subset).sum())
    return {"duplicates": dup_count}


def write_report(report: dict, out_path: Path):
    out_path.parent.mkdir(parents = True, exist_ok = True)
    out_path.write_text(json.dumps(report, indent = 2, default = str), encoding = "utf-8")


def parse_args(argv):
    p = argparse.ArgumentParser(description = "Validate ingested dataset")
    p.add_argument("--manifest", type = str, default = str(DEFAULT_MANIFEST), help = "Path to manifest.json")
    p.add_argument("--date_cols", nargs = "*", default = ["Date"], help = "Columns that should be parsed as dates")
    p.add_argument("--required", nargs = "*", default = ["Store", "DayOfWeek", "Sales", "Customers", "Open", "Promo", "StateHoliday"], help = "Required columns")
    p.add_argument("--out", type = str, default = "results/validation_report.json", help = "Output report path")
    return p.parse_args(argv)
    
def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    manifest_path = Path(args.manifest)
    out_path = Path(args.out)
    report = {"checked_at": datetime.utcnow().isoformat(), "status": "FAIL", "errors": [], "results": {}}
    
    logging.info("Loading manifest from %s", manifest_path)
    try:
        manifest = load_manifest(manifest_path)
    except Exception as e:
        report["errors"].append({"stage": "load_manifest", "error": str(e)})
        write_report(report, out_path)
        logging.error("Failed load manifest: %s", e)
        sys.exit(2)
    
    try:
        df, basic = validate_basic(manifest, expected_columns = args.required)
        report["results"]["basic"] = basic
    except Exception as e:
        report["errors"].append({"stage": "validate_basic", "error": str(e)})
        write_report(report, out_path)
        logging.error("Failed validate basics: %s", e)
        sys.exit(3)
        
        
    try:
        date_info = validate_dates_list(df, args.date_cols)
        report["results"]["date_info"] = date_info
    except Exception as e:
        report["errors"].append({"stage": "validate_dates", "error": str(e)})
        logging.error("Failed validate dates: %s", e)
        
        
    try:
        duplicates = validate_duplicates(df, subset = args.required)
        report["results"]["duplicates"] = duplicates
    except Exception as e:
        report["errors"].append({"stage": "validate_duplicates", "error": str(e)})
        logging.error("Failed validate duplicates: %s", e)
        
    
    if not report["errors"]:
        report["status"] = "OK"
        logging.info("Validation completed")
    write_report(report, out_path)
    logging.info("Report written in %s", out_path)
    return report
    
if __name__ == "__main__":
    main()
