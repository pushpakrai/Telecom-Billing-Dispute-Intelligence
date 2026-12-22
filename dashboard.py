"""Local finance audit dashboard (Streamlit)."""
from pathlib import Path
from io import BytesIO
import json
import pandas as pd
import streamlit as st

from billing.db import connect, initialize
from billing.audit import audit
from billing.synthetic import generate
from billing.report import export_workbook


st.set_page_config(page_title="TelcoResolve | Billing intelligence",page_icon="📡",layout="wide")
st.title("📡 TelcoResolve")
st.caption("Telecom billing audit · deterministic SQL evidence · fictional demo data")


@st.cache_data(show_spinner="Auditing the generated invoices…")
def demo_report(record_count):
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        with connect(Path(tmp)/"demo.db") as db:
            initialize(db)
            generate(db,record_count,24)
            rows,summary = audit(db)
        workbook = export_workbook(rows,summary,Path(tmp)/"evidence.xlsx").read_bytes()
    return pd.DataFrame(rows),summary,workbook


with st.sidebar:
    st.header("Audit configuration")
    size = st.selectbox("Synthetic invoice lines",[10000,50000,100000],index=2)
    st.caption("24 fictional vendors · Jan–Apr 2026 · seed 42")
    st.info("No real NECA/LERG data, live billing or confirmed recoveries.")
df,summary,workbook = demo_report(size)
col1,col2,col3,col4 = st.columns(4)
col1.metric("Invoice lines",f"{summary['records']:,}")
col2.metric("Vendors",summary["vendors"])
col3.metric("Flagged lines",f"{sum(v for k,v in summary['findings'].items() if k!='OK'):,}")
col4.metric("Potential recovery",f"${summary['potential_recovery_cents']/100:,.2f}")
st.caption(f"SQL audit: {summary['audit_seconds']} s on this runtime. USD amounts are illustrative.")
left,right = st.columns(2)
with left:
    st.subheader("Finding distribution")
    counts = pd.DataFrame(list(summary["findings"].items()),columns=["finding","count"])
    st.bar_chart(counts[counts.finding!="OK"],x="finding",y="count")
with right:
    st.subheader("Vendor recovery candidates")
    vendor_df = pd.DataFrame(summary["vendors_summary"])
    vendor_df["Potential USD"] = vendor_df.potential_recovery_cents/100
    st.bar_chart(vendor_df.sort_values("Potential USD",ascending=False).head(10),x="vendor",y="Potential USD")
st.subheader("Evidence explorer")
categories = sorted(set(df.finding)-{"OK"})
selected = st.multiselect("Finding type",categories,default=categories)
vendor = st.selectbox("Vendor",["All"]+sorted(df.vendor.unique()))
filtered = df[df.finding.isin(selected)]
if vendor!="All":
    filtered = filtered[filtered.vendor==vendor]
view = filtered[["line_id","vendor","invoice_no","contract_id","finding","billed_cents","expected_cents","potential_recovery_cents"]].copy()
for field in ("billed_cents","expected_cents","potential_recovery_cents"):
    view[field.replace("_cents","_USD")] = view.pop(field)/100
st.caption(f"{len(view):,} matched findings; export includes the complete audit.")
st.dataframe(view,hide_index=True,use_container_width=True)
st.download_button("⬇ Excel dispute evidence",workbook,"dispute-evidence.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
st.download_button("Download summary JSON",json.dumps(summary,indent=2),"summary.json","application/json")
st.warning("Analyst review required. A flagged line is not a confirmed refund or actual cost recovery.")
