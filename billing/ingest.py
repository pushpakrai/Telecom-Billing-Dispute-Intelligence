"""Strict CSV ingestion, with all-or-nothing replacement and explicit schema."""
import csv
from datetime import date
from pathlib import Path

SCHEMAS = {
    "contracts": ("contract_id","vendor","service","rate_zone","effective_from","effective_to","unit_rate_micros"),
    "route_reference": ("route_code","rate_zone","description"),
    "invoice_lines": ("line_id","vendor","invoice_no","charge_ref","service","route_code","service_date","units","billed_cents"),
}
INTEGERS = {"unit_rate_micros", "units", "billed_cents"}
DATES = {"effective_from", "effective_to", "service_date"}
LIMIT = 2_000_000


def read_rows(path, fields):
    with Path(path).open("r",encoding="utf-8-sig",newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != list(fields):
            raise ValueError(f"{Path(path).name}: expected columns {', '.join(fields)}")
        for i,row in enumerate(reader,2):
            if i > LIMIT+1:
                raise ValueError("CSV row limit exceeded")
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"Malformed CSV row {i}")
            output = []
            for field in fields:
                value = row[field].strip()
                if not value or len(value) > 200:
                    raise ValueError(f"Invalid {field} in row {i}")
                if field in INTEGERS:
                    if not value.isascii() or not value.isdecimal():
                        raise ValueError(f"Invalid integer {field} in row {i}")
                    value = int(value)
                    if value > 10**11:
                        raise ValueError(f"Out of range {field} in row {i}")
                elif field in DATES:
                    if date.fromisoformat(value).isoformat() != value:
                        raise ValueError(f"Invalid ISO date in row {i}")
                output.append(value)
            yield tuple(output)


def import_csv(connection, directory):
    directory = Path(directory)
    with connection:
        for table in ("invoice_lines","contracts","route_reference"):
            connection.execute(f"DELETE FROM {table}")
        for table,fields in SCHEMAS.items():
            query = f"INSERT INTO {table} ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})"
            connection.executemany(query,read_rows(directory/f"{table}.csv",fields))
