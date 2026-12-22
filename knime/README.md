# KNIME integration

This is a Python Script node adapter, not an exported KNIME workflow archive. The adapter's table transformation is tested in Python; KNIME Analytics Platform itself was not run.

1. Install KNIME Analytics Platform with Python Integration and configure a Python environment containing this repository and its dependencies.
2. Run `python -m billing` from the project directory to generate the demo SQLite database and evidence workbook.
3. In KNIME, create a String Configuration node with variable name `database_path` and the absolute path to the SQLite database. Connect its flow-variable output to a **Python Script** node with two output tables (add a second table port).
4. Configure the Python environment / working directory so `billing` is importable. Paste `knime/python_node.py` into the Python Script node, then execute.
5. Connect output 0 (exception evidence) to a Row Filter or Table View, and output 1 (vendor metrics) to a Bar Chart or Excel Writer. Keep amounts in integer cents until presenting them.
6. Schedule the workflow only in an authorized environment. Do not publish any vendor records, contract rates or licensed reference data.

For real data use the CSV input schema and import command in the main README. Reference labels in the synthetic fixture are fictional and do not reproduce any NECA/LERG records.
