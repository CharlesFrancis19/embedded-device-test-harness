"""Render a CaseSuite as a Markdown test report.

The report format mirrors a bench test record: one row per case,
pass/fail, and a defect list with notes for every failure — the
document a QA engineer attaches to a build/release record.
"""
from datetime import datetime
from pathlib import Path


def render_report(suite, title="Embedded Device Test Report") -> str:
    lines = [
        f"# {title}",
        "",
        f"Generated: {datetime.now().isoformat(timespec='seconds')}",
        f"Result: {suite.passed_count} passed, {suite.failed_count} failed "
        f"out of {len(suite.results)} cases",
        "",
        "| # | Test case | Result | Notes |",
        "|---|-----------|--------|-------|",
    ]
    for i, result in enumerate(suite.results, start=1):
        status = "PASS" if result.passed else "FAIL"
        lines.append(f"| {i} | {result.name} | {status} | {result.note} |")
    failures = [r for r in suite.results if not r.passed]
    lines += ["", "## Defects", ""]
    if not failures:
        lines.append("No defects found.")
    for i, result in enumerate(failures, start=1):
        lines.append(f"- **DEFECT-{i:03d}** ({result.name}): {result.note}")
    lines.append("")
    return "\n".join(lines)


def write_report(suite, path, title="Embedded Device Test Report") -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_report(suite, title=title))
    return path
