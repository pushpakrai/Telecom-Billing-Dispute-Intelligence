import csv
from pathlib import Path
from types import SimpleNamespace

import pytest
from openpyxl import load_workbook

from billing.audit import audit
from billing.claude import narrative
from billing.db import connect, initialize
from billing.ingest import import_csv, SCHEMAS
from billing.report import export_workbook
from billing.synthetic import expected_cents, generate
from knime.python_node import outputs


@pytest.fixture
def database(tmp_path):
    path = tmp_path/"test.db"
    with connect(path) as db:
        initialize(db)
        generate(db,1000,24)
    return path


def test_synthetic_detection_and_no_double_count(database):
    with connect(database) as db:
        rows,summary = audit(db)
    assert summary["records"] == 1000
    assert summary["vendors"] == 24
    assert summary["validation"]["exact_match"] == 1.0
    assert summary["validation"]["precision"] == 1.0
    assert summary["validation"]["recall"] == 1.0
    assert all(r["potential_recovery_cents"] >= 0 for r in rows)
    assert all(r["potential_recovery_cents"] == r["billed_cents"] for r in rows if r["finding"]=="DUPLICATE")
    assert all(r["potential_recovery_cents"] == 0 for r in rows if r["finding"] not in {"DUPLICATE","OVERBILL"})


def test_exact_money_math():
    assert expected_cents(5000,1) == 1
    assert expected_cents(4999,1) == 0
    assert expected_cents(10000,12345) == 12345


def test_effective_dates_and_ambiguous_contract(tmp_path):
    with connect(tmp_path/"boundary.db") as db:
        initialize(db)
        db.execute("INSERT INTO route_reference VALUES('R','Z','test')")
        db.executemany("INSERT INTO contracts VALUES (?,?,?,?,?,?,?)",[
            ("C1","V","VOICE","Z","2026-01-01","2026-03-01",10000),
            ("C2","V","VOICE","Z","2026-03-01","2026-05-01",20000)])
        for i,day,amount in [(1,"2026-02-28",100),(2,"2026-03-01",200),(3,"2026-05-01",200)]:
            db.execute("INSERT INTO invoice_lines VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (str(i),"V","I",str(i),"VOICE","R",day,100,amount,"UNKNOWN"))
        rows,_ = audit(db)
        assert [r["finding"] for r in rows] == ["OK","OK","MISSING_CONTRACT"]
        db.execute("INSERT INTO contracts VALUES('C3','V','VOICE','Z','2026-02-01','2026-04-01',10000)")
        rows,_ = audit(db)
        assert [r["finding"] for r in rows] == ["AMBIGUOUS_CONTRACT","AMBIGUOUS_CONTRACT","MISSING_CONTRACT"]
        assert all(r["potential_recovery_cents"] == 0 for r in rows)


def test_workbook_and_formula_injection(database,tmp_path):
    with connect(database) as db:
        rows,summary = audit(db)
    row = next(r for r in rows if r["finding"]!="OK")
    row["invoice_no"] = "=HYPERLINK(\"https://invalid.example\")"
    path = export_workbook(rows,summary,tmp_path/"evidence.xlsx")
    book = load_workbook(path)
    assert book.sheetnames == ["Overview","Vendors","Dispute Evidence"]
    assert book["Dispute Evidence"].max_row == sum(1 for r in rows if r["finding"]!="OK")+1
    assert book["Dispute Evidence"]["C2"].value.startswith("'=")
    assert book["Dispute Evidence"]["C2"].data_type != "f"


def test_claude_aggregate_only(database):
    with connect(database) as db:
        _,summary = audit(db)
    def post(url, **kwargs):
        assert "api.anthropic.com" in url
        assert "V001" not in str(kwargs["json"]) and "vendors_summary" not in str(kwargs["json"])
        return SimpleNamespace(ok=True,json=lambda:{"content":[{"type":"text","text":"Verify candidate disputes."}]})
    assert narrative(summary,api_key="test-not-a-secret",model="test-model",post=post) == "Verify candidate disputes."


def test_knime_adapter(database):
    evidence,vendors = outputs(database)
    assert len(vendors)==24
    assert len(evidence)>0 and "OK" not in evidence.finding.unique()


def test_import_atomic_and_strict(database,tmp_path):
    data=tmp_path/"csv"
    data.mkdir()
    content={
        "contracts":[["C","V","VOICE","Z","2026-01-01","2026-05-01",10000]],
        "route_reference":[["R","Z","Reference"]],
        "invoice_lines":[["L","V","I","REF","VOICE","R","2026-01-01",100,105]],
    }
    for table,fields in SCHEMAS.items():
        with (data/f"{table}.csv").open("w",newline="") as f:
            writer=csv.writer(f)
            writer.writerow(fields)
            writer.writerows(content[table])
    with connect(database) as db:
        import_csv(db,data)
        rows,summary=audit(db)
        assert summary["records"] == 1 and rows[0]["finding"]=="OVERBILL"
        assert rows[0]["potential_recovery_cents"]==5
        assert summary["validation"]["labelled"]==0
        (data/"invoice_lines.csv").write_text("bad,columns\n")
        with pytest.raises(ValueError):
            import_csv(db,data)
        assert audit(db)[1]["records"]==1


def test_dashboard_renders():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "dashboard.py",default_timeout=90).run()
    assert not app.exception
    assert app.metric[0].label=="Invoice lines"
    assert app.metric[0].value=="100,000"
    assert app.metric[1].value=="24"


def test_gemini_aggregate_only_and_offline_summary(database):
    from billing.gemini import narrative as gemini, offline_summary
    with connect(database) as db:
        _, summary = audit(db)
    def post(url, **kwargs):
        assert url.startswith("https://generativelanguage.googleapis.com/")
        assert "test-placeholder" not in url and kwargs["headers"]["x-goog-api-key"] == "test-placeholder"
        assert "V001" not in str(kwargs["json"]) and "vendors_summary" not in str(kwargs["json"])
        assert kwargs["allow_redirects"] is False
        return SimpleNamespace(ok=True, json=lambda: {"candidates": [
            {"finishReason":"STOP","content":{"parts":[{"text":"Verify potential disputes."}]}}]})
    assert gemini(summary, api_key="test-placeholder", post=post) == "Verify potential disputes."
    assert "1,000" in offline_summary(summary) and "not confirmed savings" in offline_summary(summary)


def test_gemini_errors_are_safe(database):
    from billing.gemini import narrative as gemini
    with connect(database) as db:
        _, summary = audit(db)
    with pytest.raises(RuntimeError, match="HTTP 429"):
        gemini(summary, api_key="test-placeholder", post=lambda *a, **k: SimpleNamespace(ok=False, status_code=429))
    with pytest.raises(RuntimeError, match="blocked"):
        gemini(summary, api_key="test-placeholder", post=lambda *a, **k: SimpleNamespace(ok=True, json=lambda: {"promptFeedback":{"blockReason":"SAFETY"}}))
