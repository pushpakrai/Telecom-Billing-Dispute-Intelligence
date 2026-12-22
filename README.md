# 📡 TelcoResolve — Telecom Billing Dispute Intelligence

A finance-focused telecom invoice audit and dispute evidence platform built with **Python, SQL, KNIME integration, Claude AI (optional), Excel and Streamlit**.

TelcoResolve reconciles invoice lines against effective-dated vendor contracts and fictional route/rate-zone reference records. It detects potential billing exceptions, calculates non-overlapping recovery candidates, and produces an analyst-reviewable evidence workbook.

> Portfolio implementation. All bundled/generator data is synthetic; no actual NECA/LERG datasets, vendor contracts, or customer billing records are included. Potential recovery is not confirmed savings. The synthetic benchmark is not a measurement of production performance or comparison to manual audits.

## ✨ Capabilities

| Capability | Implementation |
|---|---|
| Invoice reconciliation | SQL effective-date joins by vendor, service and reference-derived rate zone |
| Rate validation | Integer microdollar rates, integer cents, half-up rounding and configurable tolerance |
| Anomaly detection | Overbilling, underbilling, duplicate charge references, missing routes/contracts, overlapping contracts, high-volume records |
| Recovery candidates | Duplicate charges counted once as duplicate evidence; positive rate variance contributes separately, without double-counting the same line |
| Evidence reporting | Excel overview, per-vendor metrics and flagged invoice evidence with contract identifiers |
| Finance dashboard | Streamlit KPI cards, finding distribution, vendor breakdown, filtered evidence and download |
| KNIME integration | Two-output Python Script node adapter for evidence and vendor summaries |
| Claude AI | Explicit opt-in aggregate narrative; no raw invoice details or vendor identifiers sent |
| Quality assurance | Pytest, Streamlit rendering test and CI-generated synthetic evidence artifacts |

## 🏗️ Workflow

```mermaid
flowchart TD
    A["Invoice CSV / synthetic generator"] --> B["SQLite staging"]
    C["Vendor contracts"] --> B
    D["Synthetic route reference"] --> B
    B --> E["SQL effective-date reconciliation"]
    E --> F["Rule classification and recovery calculation"]
    F --> G["Excel evidence and dashboard"]
    F --> H["KNIME output tables"]
    F --> I["Optional Claude aggregate summary"]
```

## 📊 Reproducible synthetic benchmark

Executed locally using the fixed seed 42 and 24 fictional vendors. Re-run the command below to reproduce the dataset; timing will vary.

| Metric | Measured result |
|---|---:|
| Invoice lines | 100,000 |
| Fictional vendors | 24 |
| Flagged lines | 13,493 |
| Clean lines | 86,507 |
| SQL audit runtime (one local run, excludes generation/export) | 1.96 s |
| Synthetic label precision / recall | 100% / 100% |
| Potential recovery candidates (fictional) | $525,962.68 |

The generator injects labelled cases that match the audit's defined rules, so perfect synthetic precision/recall is a regression check, **not** real-world detection accuracy. No 35% accuracy improvement or 60% labour reduction is claimed without a separately measured baseline. For realistic evaluation, use an independent authorized labelled dataset and track precision, recall and analyst-confirmed recovery.

## 🚀 Run locally

Requires Python 3.12+.

```bash
git clone https://github.com/pushpakrai/Telecom-Billing-Dispute-Intelligence.git
cd Telecom-Billing-Dispute-Intelligence
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m billing --records 100000 --vendors 24
streamlit run dashboard.py
```

The CLI writes `data/demo.db`, `artifacts/summary.json`, and `artifacts/dispute-evidence.xlsx`. Generated data and outputs are ignored by Git. The Streamlit dashboard generates an independent cached sample using the same seed; open the local URL printed by Streamlit.

To audit an existing local database without regenerating it:

```bash
python -m billing --db data/demo.db --existing
```

## 📥 Import authorized CSV data

Use exactly these headers, in order. Dates use YYYY-MM-DD; amounts use integer cents and rates use integer USD microdollars. Effective end date is exclusive. All three files are required; imports replace staging tables transactionally.

| Filename | Headers |
|---|---|
| contracts.csv | contract_id,vendor,service,rate_zone,effective_from,effective_to,unit_rate_micros |
| route_reference.csv | route_code,rate_zone,description |
| invoice_lines.csv | line_id,vendor,invoice_no,charge_ref,service,route_code,service_date,units,billed_cents |

```bash
python -m billing --db data/authorized.db --import-dir ./data/authorized-input --output artifacts/authorized
```

Use NECA/LERG data only if you have an appropriate license and have transformed it into the application schema. The bundled synthetic reference is not actual LERG routing, NECA tariff data, or a substitute for authoritative telecommunications references. No live data access or licensed ingestion connector is included.

## 🧠 Optional Claude AI narrative

Set `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` privately in your environment. Then run:

```bash
python -m billing --existing --claude
```

This sends aggregate numeric findings only and writes `artifacts/claude-review.txt`. It does not change SQL findings, approve disputes or claim confirmed savings. Calls can incur fees; review AI-written text before sharing. No live Claude call is required for the benchmark or tests. See the [Claude Messages API](https://platform.claude.com/docs/en/api/messages/create).

## 🔗 KNIME

See [KNIME setup](knime/README.md) for the Python Script node adapter and two output tables. The data transformation is tested in Python. An exported `.knwf` workflow and execution inside KNIME Analytics Platform remain to be validated. See the [KNIME scripting API](https://docs.knime.com/ap/latest/python_installation_guide/reference/scripting-api).

## 📁 Repository structure

```text
billing/       Python generation, ingestion, audit, export and Claude client
sql/           Normalized schema, indexes and reconciliation query
knime/         Python Script node adapter and setup instructions
tests/         Regression tests for SQL, currency, Excel, CLI and dashboard
dashboard.py   Local Streamlit finance workspace
.github/       CI workflow and benchmark evidence artifacts
```

## 🧪 Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

CI runs tests and the 100,000-line synthetic audit, then uploads the generated evidence as an Actions artifact.

## 🔐 Operational limits

- No external billing actions, live payments or automated dispute submission.
- Duplicate candidates are identified by vendor and charge reference; verify legitimate repeat charges and credits with supporting records.
- Volume threshold is a deterministic rule, not an ML anomaly model.
- SQLite and the dashboard are designed for a local single-analyst portfolio environment, not a secure multi-tenant production service.
- Keep actual vendor data and provider credentials out of Git. Validate contracts, time windows, tariff applicability, currency and taxes independently before production use.

## 📄 License

MIT — see [LICENSE](LICENSE).
