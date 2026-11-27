"""AC1：cases.jsonl 恰有 40 条，4 类各 10 条（统计脚本输出）。"""

from ip_eval.lint import load_cases


def test_total_is_40():
    assert len(load_cases()) == 40


def test_each_category_is_10():
    counts = {}
    for case in load_cases():
        counts[case["category"]] = counts.get(case["category"], 0) + 1
    assert counts == {"topic": 10, "moments": 10, "xiaohongshu": 10, "video": 10}
