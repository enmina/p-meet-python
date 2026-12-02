"""Run actual tests and export their measured results (no fabricated results)."""
import json
from pathlib import Path
import platform
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class Result(unittest.TextTestResult):
    def startTest(self, test):
        self.started = time.perf_counter()
        super().startTest(test)

    def record(self, test, status, detail=""):
        self.rows.append({"test": test.id(), "status": status,
                          "seconds": round(time.perf_counter() - self.started, 4), "detail": detail})

    def addSuccess(self, test):
        self.record(test, "PASS")
        super().addSuccess(test)

    def addFailure(self, test, err):
        self.record(test, "FAIL", self._exc_info_to_string(err, test))
        super().addFailure(test, err)

    def addError(self, test, err):
        self.record(test, "ERROR", self._exc_info_to_string(err, test))
        super().addError(test, err)

    def addSkip(self, test, reason):
        self.record(test, "SKIP", reason)
        super().addSkip(test, reason)


def main():
    Result.rows = []
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    start = time.perf_counter()
    result = unittest.TextTestRunner(verbosity=2, resultclass=Result).run(suite)
    report = {"python": platform.python_version(), "platform": platform.platform(),
              "total": result.testsRun, "seconds": round(time.perf_counter() - start, 3),
              "passed": result.wasSuccessful(), "results": result.rows,
              "scope": "Localhost socket, protocol, decoder and Tk tests. No physical camera/mic or three-device validation."}
    (ROOT / "docs" / "test-results.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# Automated validation", "", f"Python {report['python']} | {report['platform']}", "",
             f"Tests: {report['total']} | Duration: {report['seconds']} seconds | Success: {report['passed']}",
             "", report["scope"], "", "| Test | Result | Seconds |", "|---|---|---:|"]
    lines += [f"| `{r['test']}` | {r['status']} | {r['seconds']} |" for r in result.rows]
    (ROOT / "docs" / "test-results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    raise SystemExit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
