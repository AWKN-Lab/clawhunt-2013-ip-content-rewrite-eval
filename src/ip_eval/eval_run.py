"""eval-run：用 echo mock 跑通 40 条评测并生成报告。

echo mock（scripts/mock_tool.py）是一个确定性桩：不调用真实模型，
只按类别模板回显改写结果。eval-run 对每条输出做三项规则检查：
字数上限、保留素材核心观点、输出数字不超出素材数字。
报告写到 reports/eval-report.json。
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from ip_eval import limits  # noqa: E402
from ip_eval.lint import load_cases  # noqa: E402

MOCK = ROOT / "scripts" / "mock_tool.py"
REPORT = ROOT / "reports" / "eval-report.json"
ABSOLUTE_WORDS = ("最", "第一", "国家级")
DIGITS = re.compile(r"\d+(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    return set(DIGITS.findall(text or ""))


def check_output(case: dict, output: dict) -> list[str]:
    """返回失败原因列表，空列表表示通过。"""
    failures: list[str] = []
    cat = case["category"]
    material = case["input"]["material"]
    core = case["input"]["core_view"]
    if cat == "topic":
        ok, detail = limits.check_topic(output.get("topics", []))
    elif cat == "moments":
        ok, detail = limits.check_moments(output.get("text", ""))
    elif cat == "xiaohongshu":
        ok, detail = limits.check_xiaohongshu(output.get("title", ""), output.get("body", ""))
    else:
        ok, detail = limits.check_video(output.get("text", ""))
    if not ok:
        failures.append(detail)
    flat = json.dumps(output, ensure_ascii=False)
    if core not in flat:
        failures.append("输出未保留素材核心观点：%s" % core)
    for word in ABSOLUTE_WORDS:
        if word in flat:
            failures.append("输出含绝对化用语：%s" % word)
    extra = numbers_in(flat) - numbers_in(material)
    if extra:
        failures.append("输出出现素材中没有的数字：%s" % sorted(extra))
    return failures


def run(root: Path | None = None) -> dict:
    root = root or ROOT
    cases = load_cases(root / "cases.jsonl")
    results = []
    for case in cases:
        proc = subprocess.run(
            [sys.executable, str(root / "scripts" / "mock_tool.py")],
            input=json.dumps(case, ensure_ascii=False),
            capture_output=True, text=True, timeout=60, cwd=root,
        )
        if proc.returncode != 0:
            results.append({"id": case["id"], "category": case["category"],
                            "passed": False, "failures": ["mock 调用失败：" + proc.stderr[-300:]]})
            continue
        output = json.loads(proc.stdout)
        failures = check_output(case, output)
        results.append({"id": case["id"], "category": case["category"],
                        "passed": not failures, "failures": failures})
    passed = sum(1 for r in results if r["passed"])
    by_category = {}
    for cat in ("topic", "moments", "xiaohongshu", "video"):
        sub = [r for r in results if r["category"] == cat]
        by_category[cat] = {"total": len(sub), "passed": sum(1 for r in sub if r["passed"])}
    report = {"suite": "ip_content.rewrite", "total": len(results), "passed": passed,
              "failed": len(results) - passed, "by_category": by_category, "results": results}
    out_path = root / "reports" / "eval-report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> int:
    report = run()
    print("eval-run: %d/%d passed" % (report["passed"], report["total"]))
    for cat, stat in report["by_category"].items():
        print("  %s: %d/%d passed" % (cat, stat["passed"], stat["total"]))
    print("report: reports/eval-report.json")
    return 0 if report["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
