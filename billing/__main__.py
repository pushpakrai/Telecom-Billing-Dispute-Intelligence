import argparse
import json
from pathlib import Path

from billing.audit import audit
from billing.db import connect, initialize
from billing.synthetic import generate
from billing.ingest import import_csv
from billing.report import export_workbook


def main():
    parser = argparse.ArgumentParser(description="Telecom billing audit and evidence export")
    parser.add_argument("--db",default="data/demo.db")
    parser.add_argument("--output",default="artifacts")
    parser.add_argument("--records",type=int,default=100000)
    parser.add_argument("--vendors",type=int,default=24)
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--import-dir",help="Authorized CSV directory; never upload confidential files to GitHub.")
    parser.add_argument("--existing",action="store_true",help="Audit an existing database without replacing source tables.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--gemini",action="store_true",help="Opt in to a Gemini summary of numeric aggregates.")
    group.add_argument("--claude",action="store_true",help="Opt-in to a paid Claude summary of numeric aggregate results.")
    args = parser.parse_args()
    if args.existing and args.import_dir: parser.error("--existing and --import-dir conflict")
    db, output = Path(args.db),Path(args.output)
    db.parent.mkdir(parents=True,exist_ok=True)
    output.mkdir(parents=True,exist_ok=True)
    with connect(db) as conn:
        initialize(conn)
        if args.import_dir:
            import_csv(conn,args.import_dir)
        elif not args.existing:
            generate(conn,args.records,args.vendors,args.seed)
        rows,summary = audit(conn)
    summary["dataset"] = "synthetic" if not args.existing and not args.import_dir else "user-supplied or existing"
    export_workbook(rows,summary,output/"dispute-evidence.xlsx")
    (output/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    from billing.gemini import offline_summary
    (output/"offline-review.txt").write_text(offline_summary(summary), encoding="utf-8")
    if args.gemini:
        from billing.gemini import narrative
        (output/"gemini-review.txt").write_text(narrative(summary), encoding="utf-8")
    if args.claude:
        from billing.claude import narrative
        (output/"claude-review.txt").write_text(narrative(summary),encoding="utf-8")
    print(json.dumps({k:v for k,v in summary.items() if k!="vendors_summary"},indent=2))


if __name__ == "__main__":
    main()
