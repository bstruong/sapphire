"""QA: FRIDAY chat. Run: uv run python scripts/qa_friday_chat.py"""

import sys

import pytest


class Report:
    failed = False

    def pytest_runtest_logreport(self, report):
        if report.when == "call" or not report.passed:
            self.failed |= not report.passed
            name = report.nodeid.split("::")[-1]
            print(("[PASS] " if report.passed else "[FAIL] ") + name)


if __name__ == "__main__":
    print("QA: FRIDAY chat, offline synthetic inference: answers and rejections")
    report = Report()
    code = pytest.main(["-q", "tests/test_dashboard_friday.py"], plugins=[report])
    sys.exit(1 if code or report.failed else 0)
