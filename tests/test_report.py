"""Report-generation tests: a mixed pass/fail run must produce a
bench-style report with a defect entry for the failing case."""
from harness.harness import CaseSuite
from harness.report import render_report, write_report


def _mixed_suite(harness):
    suite = CaseSuite()
    harness.run_case(suite, "Ping responds",
                     lambda: harness.send_command("PING"))
    harness.run_case(suite, "Arm with wrong PIN must fail",
                     lambda: harness.arm("AWAY", pin="9999"))
    return suite


def test_run_case_records_pass_and_fail(harness):
    suite = _mixed_suite(harness)
    assert suite.passed_count == 1
    assert suite.failed_count == 1
    assert "DEFECT" in suite.results[1].note


def test_render_report_contains_table_and_defects(harness):
    text = render_report(_mixed_suite(harness))
    assert "| 1 | Ping responds | PASS |" in text
    assert "| 2 | Arm with wrong PIN must fail | FAIL |" in text
    assert "DEFECT-001" in text


def test_write_report_creates_file(harness, tmp_path):
    path = write_report(_mixed_suite(harness), tmp_path / "report.md")
    assert path.exists()
    assert "Embedded Device Test Report" in path.read_text()
