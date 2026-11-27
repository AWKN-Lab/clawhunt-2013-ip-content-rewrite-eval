"""eval-pii-scan：扫描评测集文件中的个人信息与敏感格式。

扫描对象：cases.jsonl、suite.yaml、word_limits.yaml。
命中即失败：手机号、邮箱、身份证号格式、银行卡号格式（16 至 19 位连续数字）。
素材与人物全部虚构，扫描通过是交付前提。
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TARGETS = ("cases.jsonl", "suite.yaml", "word_limits.yaml")
PATTERNS = {
    "手机号": re.compile(r"1[3-9]\d{9}"),
    "邮箱": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "身份证号": re.compile(r"\d{17}[\dXx]"),
    "连续长数字": re.compile(r"\d{16,19}"),
}


def scan(root: Path | None = None) -> list[str]:
    root = root or ROOT
    hits: list[str] = []
    for name in TARGETS:
        path = root / name
        if not path.exists():
            hits.append("缺少文件：%s" % name)
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for label, pat in PATTERNS.items():
                if pat.search(line):
                    hits.append("%s 第 %d 行疑似含%s" % (name, lineno, label))
    return hits


def main() -> int:
    hits = scan()
    if hits:
        for hit in hits:
            print("FAIL: " + hit)
        return 1
    print("eval-pii-scan: PASS (cases.jsonl, suite.yaml, word_limits.yaml 均无命中)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
