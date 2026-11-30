from datetime import datetime
from smart_investor import persistence as P
from smart_investor.pdf_report import markdown_to_pdf


def test_pdf_has_date_and_version():
    b = markdown_to_pdf("# T\n\n## S\n| A | B |\n|---|---|\n| 1 | 2 |\n- x\n", generated_at=datetime(2026, 1, 2, 3, 4), compress=False)
    assert b.startswith(b"%PDF") and b"Methodology" in b and b"02 Jan 2026" in b


def test_audit_consent_reports_and_delete():
    c = P.connect(":memory:")
    s = P.new_session_id()
    assert not P.has_consent(c, s)
    P.record_consent(c, s, "I agree")
    assert P.has_consent(c, s)
    rid = P.save_report(c, s, "R", "# md")
    assert P.get_report(c, rid) == "# md" and len(P.list_reports(c, s)) == 1
    assert P.dashboard_stats(c, s)["reports"] == 1
    P.delete_session(c, s)
    assert not P.has_consent(c, s) and P.list_reports(c, s).empty
    assert c.execute("SELECT COUNT(*) FROM audit_log WHERE event='session_deleted'").fetchone()[0] == 1
