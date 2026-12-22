"""Auditable evidence in an Excel workbook; user-provided strings remain text."""
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

FIELDS = ("line_id","vendor","invoice_no","charge_ref","service","route_code","service_date","units",
          "billed_cents","contract_id","contractual_rate_micros","expected_cents","variance_cents",
          "finding","potential_recovery_cents")
MONEY = {"billed_cents","expected_cents","variance_cents","potential_recovery_cents"}


def safe(value):
    if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")):
        return "'" + value
    return value


def style(sheet):
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for cell in sheet[1]:
        cell.font = Font(color="FFFFFF",bold=True)
        cell.fill = PatternFill("solid",fgColor="173D4A")
    for i,col in enumerate(sheet.columns,1):
        # Only inspect first 100 rows for width, not a full scan.
        from itertools import islice
        values = [len(str(c.value or "")) for c in islice(col,100)]
        sheet.column_dimensions[get_column_letter(i)].width = min(38,max(13,max(values,default=0)+3))


def export_workbook(rows, summary, output):
    workbook = Workbook()
    overview = workbook.active
    overview.title = "Overview"
    overview.append(["Metric","Value"])
    overview.append(["Invoice lines",summary["records"]])
    overview.append(["Vendors",summary["vendors"]])
    overview.append(["Potential recovery USD",summary["potential_recovery_cents"]/100])
    overview.append(["Billed USD",summary["total_billed_cents"]/100])
    overview.append(["Audit duration seconds",summary["audit_seconds"]])
    overview.append(["Note","Potential recovery is not confirmed savings."])
    for finding,count in summary["findings"].items():
        overview.append([safe(finding),count])
    overview["B4"].number_format = '"$"#,##0.00'
    overview["B5"].number_format = '"$"#,##0.00'
    vendors = workbook.create_sheet("Vendors")
    vendors.append(["Vendor","Lines","Flagged","Billed USD","Potential recovery USD"])
    for row in summary["vendors_summary"]:
        vendors.append([safe(row["vendor"]),row["lines"],row["flagged"],row["billed_cents"]/100,row["potential_recovery_cents"]/100])
    for row in vendors.iter_rows(min_row=2,min_col=4,max_col=5):
        for cell in row: cell.number_format = '"$"#,##0.00'
    evidence = workbook.create_sheet("Dispute Evidence")
    evidence.append([f.replace("_cents","_USD") if f in MONEY else f for f in FIELDS])
    for line in rows:
        if line["finding"] == "OK": continue
        evidence.append([line[f]/100 if f in MONEY and line[f] is not None else safe(line[f]) for f in FIELDS])
    for col,f in enumerate(FIELDS,1):
        if f in MONEY:
            for cell in evidence.iter_cols(min_col=col,max_col=col,min_row=2):
                for c in cell: c.number_format = '"$"#,##0.00;[Red]-"$"#,##0.00'
    for sheet in workbook: style(sheet)
    output = Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    workbook.save(output)
    return output
