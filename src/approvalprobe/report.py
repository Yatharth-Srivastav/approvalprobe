import json
import re
from xml.etree.ElementTree import Element, SubElement, tostring

from .runner import Report


def render(report: Report, format: str) -> str:
    if format == "json":
        return json.dumps(report.to_dict(), indent=2, ensure_ascii=True) + "\n"
    if format == "junit":
        root = Element(
            "testsuite",
            name="approvalprobe",
            tests=str(len(report.cases)),
            failures=str(sum(c.status == "FAIL" for c in report.cases)),
            errors=str(sum(c.status == "ERROR" for c in report.cases)),
            skipped=str(sum(c.status == "UNSUPPORTED" for c in report.cases)),
        )
        properties = SubElement(root, "properties")
        for name in ("fixture_digest", "commit", "adapter", "schema_version"):
            SubElement(properties, "property", name=name, value=str(getattr(report, name)))
        for case in report.cases:
            node = SubElement(root, "testcase", name=_safe(case.name), classname="approvalprobe")
            tag = {"FAIL": "failure", "ERROR": "error", "UNSUPPORTED": "skipped"}.get(case.status)
            if tag:
                SubElement(node, tag, message=_safe(case.message)).text = case.status
        return tostring(root, encoding="unicode") + "\n"
    lines = ["ApprovalProbe | test what your approval gate actually protects", ""]
    lines.extend(f"{c.status:11} {_safe(c.name)}: {c.message}" for c in report.cases)
    counts = {
        status: sum(c.status == status for c in report.cases)
        for status in ("PASS", "FAIL", "ERROR", "UNSUPPORTED")
    }
    lines.extend(
        [
            "",
            " | ".join(f"{count} {status}" for status, count in counts.items()),
            f"Exit {report.exit_code} | adapter {report.adapter} | schema 1",
        ]
    )
    return "\n".join(lines) + "\n"


def _safe(value: str) -> str:
    return re.sub(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff\ufffe\uffff]", "?", value)
