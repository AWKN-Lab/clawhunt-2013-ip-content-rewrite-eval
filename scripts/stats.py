"""分布统计：核对 4 类各 10 条，写出 distribution.md 与 stats.json。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from ip_eval.lint import load_cases

ROOT = Path(__file__).resolve().parent.parent
NAMES = {"topic": "选题建议", "moments": "朋友圈短文",
         "xiaohongshu": "小红书笔记", "video": "视频号 60 秒口播脚本"}


def main() -> int:
    cases = load_cases()
    counts = {c: 0 for c in NAMES}
    for case in cases:
        counts[case["category"]] += 1
    total = len(cases)
    lines = ["# 分布统计表", "", "评测集 ip_content.rewrite，共 %d 条。" % total, "",
             "| 类别 | 名称 | 条数 | 占比 |", "|---|---|---|---|"]
    for cat, name in NAMES.items():
        lines.append("| %s | %s | %d | %.1f%% |" % (cat, name, counts[cat], 100 * counts[cat] / total))
    lines += ["", "合计：%d 条，4 类各 10 条。" % total, ""]
    (ROOT / "distribution.md").write_text("\n".join(lines), encoding="utf-8")
    (ROOT / "stats.json").write_text(
        json.dumps({"total": total, "by_category": counts}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print("distribution: total=%d %s" % (total, counts))
    return 0 if total == 40 and all(v == 10 for v in counts.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
