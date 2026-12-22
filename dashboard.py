"""Finance audit workspace; public mode uses synthetic data only."""
from pathlib import Path
from datetime import timezone, datetime
from threading import Lock
from tempfile import TemporaryDirectory
import json
import os
import pandas as pd
import streamlit as st

from billing.db import connect, initialize
from billing.audit import audit
from billing.synthetic import generate
from billing.report import export_workbook
from billing.gemini import narrative, offline_summary


st.set_page_config(page_title="TelcoResolve | Billing intelligence", page_icon="📡", layout="wide")
st.markdown("""
<style>
[data-testid="stAppViewContainer"]{background:radial-gradient(ellipse at 85% 0%,#252348 0%,transparent 42%),#0d1121;}
[data-testid="stHeader"]{background:#0d1121c9;}
[data-testid="stSidebar"]{border-right:1px solid #30374e;}
[data-testid="stMetric"]{padding:18px;border:1px solid #343b54;background:linear-gradient(140deg,#1a2138,#151a2c);border-radius:14px;}
[data-testid="stMetricValue"]{font-weight:750;font-size:clamp(20px,2.6vw,34px);letter-spacing:-.04em}
[data-testid="stMetricLabel"]{color:#b2b8d5}
[data-testid="stButton"] button,[data-testid="stDownloadButton"] button{border-radius:10px;transition:transform .18s,border-color .18s;}
[data-testid="stButton"] button:hover,[data-testid="stDownloadButton"] button:hover{transform:translateY(-1px);border-color:#b9a9ff}
.audit-hero{padding:25px 30px;background:linear-gradient(120deg,#1b2340,#2d2751 65%,#213944);border:1px solid #3b4164;border-radius:20px;margin:12px 0 24px;}
.audit-hero h1{font-size:clamp(29px,4vw,44px);letter-spacing:-.045em;margin:0;color:#f3f2ff;}
.audit-hero p{font-size:15px;color:#c4c8e1;margin:8px 0 0;}
.audit-hero small{color:#9ce9e1;font-size:11px;letter-spacing:.14em;font-weight:700}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style>
<div class="audit-hero"><small>📡 TELCORESOLVE</small><h1>Billing Intelligence</h1>
<p>Reconcile invoices, investigate rate discrepancies and generate traceable dispute evidence.</p></div>
""", unsafe_allow_html=True)


@st.cache_data(show_spinner="Reconciling invoice lines with contract and route references…", max_entries=1)
def demo_report(record_count):
    with TemporaryDirectory() as tmp:
        with connect(Path(tmp) / "demo.db") as db:
            initialize(db)
            generate(db, record_count, 24)
            rows, summary = audit(db)
    # Flagged rows only: the dashboard doesn't need to retain clean evidence.
    return pd.DataFrame(r for r in rows if r["finding"] != "OK"), summary


@st.cache_data(max_entries=1, show_spinner="Preparing the Excel evidence workbook…")
def prepare_workbook(size, _flagged, summary):
    with TemporaryDirectory() as tmp:
        return export_workbook(_flagged.to_dict("records"), summary, Path(tmp) / "evidence.xlsx").read_bytes()


@st.cache_resource
def budget():
    return {"lock": Lock(), "day": None, "count": 0}


@st.cache_data(ttl=3600, max_entries=3, show_spinner="Gemini is drafting the aggregate review…")
def ai_review(size, summary):
    # Process-wide cap across sessions; not a provider billing cap.
    limiter = budget()
    with limiter["lock"]:
        today = datetime.now(timezone.utc).date()
        if limiter["day"] != today:
            limiter["day"], limiter["count"] = today, 0
        if limiter["count"] >= 10:
            raise RuntimeError("Daily live-summary limit reached. Offline review is still available.")
        limiter["count"] += 1
    return narrative(summary)


with st.sidebar:
    st.header("Audit workspace")
    size = st.selectbox("Synthetic invoice lines", [10000, 50000, 100000], index=0)
    st.caption("24 fictional vendors · Jan–Apr 2026 · seed 42. Choose 100K for the full benchmark.")
    st.divider()
    st.markdown("**Analysis mode**")
    configured = bool(os.getenv("GEMINI_API_KEY", "").strip())
    st.caption("✨ Gemini configured" if configured else "Local SQL · Gemini not configured")
    st.info("Synthetic records only. No real NECA/LERG data, live billing or confirmed recoveries.")

df, summary = demo_report(size)
col1, col2, col3, col4 = st.columns(4)
col1.metric("Invoice lines", f"{summary['records']:,}")
col2.metric("Vendors", summary["vendors"])
col3.metric("Flagged lines", f"{sum(v for k,v in summary['findings'].items() if k!='OK'):,}")
col4.metric("Potential recovery", f"${summary['potential_recovery_cents']/100:,.2f}")
st.caption(f"SQL audit: {summary['audit_seconds']} s on this runtime. USD amounts are illustrative.")
overview, explorer, review = st.tabs(["📊 Audit overview", "🔍 Evidence explorer", "✨ AI review"])

with overview:
    left, right = st.columns(2)
    with left:
        st.subheader("Flagged finding distribution")
        counts = pd.DataFrame(list(summary["findings"].items()), columns=["finding", "count"])
        st.bar_chart(counts[counts.finding != "OK"], x="finding", y="count", color="#A99BFF")
    with right:
        st.subheader("Top vendor recovery candidates")
        vendor_df = pd.DataFrame(summary["vendors_summary"])
        vendor_df["Potential USD"] = vendor_df.potential_recovery_cents / 100
        st.bar_chart(vendor_df.sort_values("Potential USD", ascending=False).head(10), x="vendor", y="Potential USD", color="#62DFD0")
    st.markdown("#### Evidence exports")
    a, b = st.columns(2)
    if a.button("Prepare Excel evidence", width="stretch"):
        st.session_state["excel_size"] = size
        st.session_state["excel_bytes"] = prepare_workbook(size, df, summary)
    if st.session_state.get("excel_size") == size and "excel_bytes" in st.session_state:
        a.download_button("⬇ Download Excel evidence", st.session_state["excel_bytes"], "dispute-evidence.xlsx",
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    b.download_button("Download summary JSON", json.dumps(summary, indent=2), "summary.json", "application/json", width="stretch")

with explorer:
    st.subheader("Investigate flagged invoices")
    categories = sorted(set(df.finding))
    lf, rf = st.columns(2)
    selected = lf.multiselect("Finding type", categories, default=categories)
    vendor = rf.selectbox("Vendor", ["All"] + sorted(df.vendor.unique()))
    filtered = df[df.finding.isin(selected)]
    if vendor != "All":
        filtered = filtered[filtered.vendor == vendor]
    view = filtered[["line_id", "vendor", "invoice_no", "contract_id", "finding", "billed_cents", "expected_cents", "potential_recovery_cents"]].copy()
    for field in ("billed_cents", "expected_cents", "potential_recovery_cents"):
        view[field.replace("_cents", "_USD")] = view.pop(field) / 100
    st.caption(f"{len(view):,} matched findings; Excel export contains the entire flagged evidence set.")
    st.dataframe(view, hide_index=True, width="stretch")

with review:
    st.subheader("Finance review")
    st.markdown("**Offline · calculated summary**")
    st.info(offline_summary(summary))
    st.markdown("**Live · Gemini aggregate narrative**")
    st.caption("Opt-in: sends numeric aggregate counts and amounts only, never invoices, vendor identifiers or contracts. Review AI output against SQL evidence.")
    if st.button("Generate Gemini review", disabled=not configured, type="primary"):
        try:
            st.session_state[f"gemini_{size}"] = ai_review(size, summary)
        except (ValueError, RuntimeError) as exc:
            st.error(str(exc))
    if not configured:
        st.caption("Set GEMINI_API_KEY on the server to enable live analysis.")
    if f"gemini_{size}" in st.session_state:
        st.text(st.session_state[f"gemini_{size}"])
        st.download_button("Download Gemini narrative", st.session_state[f"gemini_{size}"], "gemini-review.txt")

st.warning("Analyst verification required. A flagged line is not a confirmed refund or actual cost recovery.")
