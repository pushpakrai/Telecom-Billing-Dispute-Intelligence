# 📡 TelcoResolve — Telecom Billing Dispute Intelligence

A finance-focused telecom invoice audit and dispute evidence platform built with **Python, SQL, KNIME integration, Google Gemini (optional), Excel and Streamlit**.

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
| ✨ Google Gemini | Optional live aggregate review from numeric counts only; deterministic local review always available |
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
    F --> I["Optional Gemini aggregate summary"]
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

The CLI writes `data/demo.db`, `artifacts/summary.json`, and `artifacts/dispute-evidence.xlsx`. Generated data and outputs are ignored by Git. The Streamlit dashboard starts with a fast 10,000-line sample; choose 100,000 lines in the sidebar for the full benchmark. Excel export is prepared on demand to reduce initial load and memory consumption. Open the local URL printed by Streamlit.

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

## ✨ Live Gemini and offline review

The dashboard includes a dedicated AI review tab. The local review uses the exact SQL totals without any model. For a live narrative, configure `GEMINI_API_KEY` in your private shell or hosting environment. The default model is `gemini-3.5-flash-lite`; override it with `GEMINI_MODEL`.

```bash
python -m billing --existing --gemini
```

The CLI saves a local `offline-review.txt` and (only when explicitly requested) a `gemini-review.txt`. The dashboard's Gemini button sends only allowlisted numeric aggregate counts and amounts: no invoice lines, contracts, vendor names or raw customer data. AI text is supplementary, not authoritative or a substitute for the SQL evidence. The legacy `--claude` option remains available for users with their own Anthropic credentials.

Google offers eligible free-tier text generation; verify actual project eligibility, model availability and usage in [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing). Free-tier requests may be used to improve Google products. Do not send confidential data or enable paid billing if you intend to remain on the free tier. On the public dashboard, live requests are opt-in, cached and capped at ten per day per running process (not a provider billing cap).

## 🌐 Cloud deployment

Use the supplied Dockerfile or Render Blueprint. The Blueprint requests a free web instance, tracks `main`, and uses Streamlit's health endpoint.

```bash
docker build -t telcoresolve .
docker run --rm -p 10000:10000 telcoresolve
```

Open http://localhost:10000. On Render, configure `GEMINI_API_KEY` privately in Environment Variables; never commit the actual value. The public service only handles generated fictional invoices, not arbitrary uploads or sensitive customer records. A free instance can spin down and reset; model quotas and provider charges are independent of the hosting plan.

## 🔗 KNIME

See [KNIME setup](knime/README.md) for the Python Script node adapter and two output tables. The data transformation is tested in Python. An exported `.knwf` workflow and execution inside KNIME Analytics Platform remain to be validated. See the [KNIME scripting API](https://docs.knime.com/ap/latest/python_installation_guide/reference/scripting-api).

## 📁 Repository structure

```text
billing/       Python generation, ingestion, audit, export and Gemini and legacy Claude clients
sql/           Normalized schema, indexes and reconciliation query
knime/         Python Script node adapter and setup instructions
tests/         Regression tests for SQL, currency, Excel, CLI and dashboard
dashboard.py   Local responsive dark-theme Streamlit finance workspace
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
