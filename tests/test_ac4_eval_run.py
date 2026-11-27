"""AC4：用 echo mock 跑通 eval-run 并生成报告。"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "reports" / "eval-report.json"


def test_eval_run_report_all_passed():
    proc = subprocess.run(
        [sys.executable, "scripts/eval_run.py"],
        cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    assert report["total"] == 40
    assert report["passed"] == 40
    assert report["failed"] == 0
    assert report["by_category"] == {
        "topic": {"total": 10, "passed": 10},
        "moments": {"total": 10, "passed": 10},
        "xiaohongshu": {"total": 10, "passed": 10},
        "video": {"total": 10, "passed": 10},
    }


def test_echo_mock_returns_valid_output():
    import json as _json
    from ip_eval.lint import load_cases
    case = load_cases()[0]
    proc = subprocess.run(
        [sys.executable, "scripts/mock_tool.py"],
        input=_json.dumps(case, ensure_ascii=False),
        cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    out = _json.loads(proc.stdout)
    assert len(out["topics"]) == 5
    assert all(t.get("title") and t.get("reason") for t in out["topics"])
