"""Adapter for a KNIME Python Script node with a database path flow variable.

This file can be pasted into a Python Script node; see README.md here.
"""
from billing.audit import audit
from billing.db import connect, initialize
import pandas as pd


def outputs(database):
    with connect(database) as con:
        initialize(con)
        rows, summary = audit(con)
    return pd.DataFrame([row for row in rows if row["finding"] != "OK"]), pd.DataFrame(summary["vendors_summary"])


def knime_node():
    import knime.scripting.io as knio
    evidence, vendors = outputs(knio.flow_variables["database_path"])
    knio.output_tables[0] = knio.Table.from_pandas(evidence)
    knio.output_tables[1] = knio.Table.from_pandas(vendors)


if __name__ == "__main__":
    knime_node()
