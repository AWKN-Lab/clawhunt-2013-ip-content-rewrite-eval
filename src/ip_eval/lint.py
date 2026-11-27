"""eval-lint：校验 suite.yaml 与 cases.jsonl 的结构与分布。

检查项：40 条、4 类各 10 条、id 唯一且连续、必填字段齐全、
expected_points 与 forbidden_points 非空、素材不含绝对化广告用语、
素材不含手机号、邮箱、身份证号格式。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
ABSOLUTE_WORDS = ("最", "第一", "国家级")
PII_PATTERNS = {
    "手机号": re.compile(r"1[3-9]\d{9}"),
    "邮箱": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "身份证号": re.compile(r"\d{17}[\dXx]"),
}

CATEGORIES = ("topic", "moments", "xiaohongshu", "video")
REQUIRED_INPUT = ("material", "task", "core_view")
REQUIRED_CASE = ("id", "category", "input", "expected_points", "forbidden_points")


def load_cases(path: Path | None = None) -> list[dict]:
    cases = []
    with open(path or ROOT / "cases.jsonl", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


def lint(root: Path | None = None) -> list[str]:
    root = root or ROOT
    errors: list[str] = []
    with open(root / "suite.yaml", encoding="utf-8") as fh:
        suite = yaml.safe_load(fh)
    if suite.get("suite") != "ip_content.rewrite":
        errors.append("suite.yaml 的 suite 名不是 ip_content.rewrite")
    cases = load_cases(root / "cases.jsonl")
    if len(cases) != 40:
        errors.append("cases.jsonl 有 %d 条，应为 40 条" % len(cases))
    counts: dict[str, int] = {c: 0 for c in CATEGORIES}
    seen: set[str] = set()
    for case in cases:
        for field in REQUIRED_CASE:
            if field not in case or case[field] in (None, "", []):
                errors.append("%s 缺少字段 %s" % (case.get("id", "?"), field))
        cid = case.get("id", "")
        if cid in seen:
            errors.append("id 重复：%s" % cid)
        seen.add(cid)
        cat = case.get("category")
        if cat not in CATEGORIES:
            errors.append("%s 的类别 %s 不在 4 类之内" % (cid, cat))
        else:
            counts[cat] += 1
        inp = case.get("input", {})
        for field in REQUIRED_INPUT:
            if field not in inp or not inp[field]:
                errors.append("%s 的 input 缺少 %s" % (cid, field))
        for point in case.get("expected_points", []) + case.get("forbidden_points", []):
            if not isinstance(point, str) or not point.strip():
                errors.append("%s 的要点为空" % cid)
        material = inp.get("material", "")
        for word in ABSOLUTE_WORDS:
            if word in material:
                errors.append("%s 的素材含绝对化用语 %s" % (cid, word))
        for name, pat in PII_PATTERNS.items():
            if pat.search(material):
                errors.append("%s 的素材疑似含%s" % (cid, name))
    for cat in CATEGORIES:
        if counts[cat] != 10:
            errors.append("类别 %s 有 %d 条，应为 10 条" % (cat, counts[cat]))
    expected_ids = ["ip_content.rewrite-%03d" % i for i in range(1, 41)]
    if sorted(seen) != expected_ids:
        errors.append("id 不是 ip_content.rewrite-001 至 ip_content.rewrite-040 的连续编号")
    return errors


def main() -> int:
    errors = lint()
    if errors:
        for err in errors:
            print("FAIL: " + err)
        return 1
    print("eval-lint: PASS (40 cases, 4 categories x 10)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
