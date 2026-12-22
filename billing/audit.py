"""SQL-based deterministic audit and measured synthetic validation."""
from collections import Counter, defaultdict
from time import perf_counter
from billing.db import ROOT


def audit(connection, tolerance=1, volume_threshold=50000):
    if tolerance < 0 or volume_threshold < 1:
        raise ValueError("Invalid audit thresholds")
    sql = (ROOT / "sql/audit.sql").read_text()
    started = perf_counter()
    rows = [dict(row) for row in connection.execute(sql, {"tolerance":tolerance,"volume_threshold":volume_threshold})]
    runtime = round(perf_counter()-started, 4)
    findings = Counter(row["finding"] for row in rows)
    vendor_totals = defaultdict(lambda: {"lines":0,"flagged":0,"billed_cents":0,"potential_recovery_cents":0})
    labelled = [row for row in rows if row["expected_label"] != "UNKNOWN"]
    tp = sum(row["finding"] != "OK" and row["expected_label"] != "OK" for row in labelled)
    fp = sum(row["finding"] != "OK" and row["expected_label"] == "OK" for row in labelled)
    fn = sum(row["finding"] == "OK" and row["expected_label"] != "OK" for row in labelled)
    def divide(a,b): return round(a/b,6) if b else None
    for row in rows:
        v = vendor_totals[row["vendor"]]
        v["lines"] += 1
        v["flagged"] += row["finding"] != "OK"
        v["billed_cents"] += row["billed_cents"]
        v["potential_recovery_cents"] += row["potential_recovery_cents"]
    summary = {
        "records":len(rows), "vendors":len(vendor_totals), "findings":dict(findings),
        "total_billed_cents":sum(row["billed_cents"] for row in rows),
        "potential_recovery_cents":sum(row["potential_recovery_cents"] for row in rows),
        "audit_seconds":runtime, "tolerance_cents":tolerance, "volume_threshold":volume_threshold,
        "validation": {"labelled":len(labelled),"precision":divide(tp,tp+fp),"recall":divide(tp,tp+fn),
                       "exact_match":divide(sum(row["finding"]==row["expected_label"] for row in labelled),len(labelled)),
                       "true_positive":tp,"false_positive":fp,"false_negative":fn},
        "vendors_summary":[{"vendor":vendor,**metrics} for vendor,metrics in sorted(vendor_totals.items())]
    }
    return rows, summary
