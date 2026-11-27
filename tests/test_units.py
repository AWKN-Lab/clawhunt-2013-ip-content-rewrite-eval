"""通用单元测试：计数方法、选题结构、口播带宽、统计与配置。"""

import json
import subprocess
import sys
from pathlib import Path

import yaml

from ip_eval import limits
from ip_eval.lint import load_cases

ROOT = Path(__file__).resolve().parent.parent


def test_count_ignores_whitespace():
    assert limits.count_chars("a b\nc") == 3
    assert limits.count_chars("你好 世界") == 4


def test_topic_requires_five_with_reasons():
    ok, _ = limits.check_topic([{"title": "t", "reason": "r"}] * 4)
    assert not ok
    ok, _ = limits.check_topic([{"title": "t", "reason": "r"}] * 5)
    assert ok
    ok, _ = limits.check_topic([{"title": "t"}] * 5)
    assert not ok


def test_video_band_edges():
    assert limits.check_video("啊" * 199)[0] is False
    assert limits.check_video("啊" * 200)[0] is True
    assert limits.check_video("啊" * 300)[0] is True
    assert limits.check_video("啊" * 301)[0] is False


def test_moments_boundary():
    assert limits.check_moments("啊" * 150)[0] is True
    assert limits.check_moments("啊" * 151)[0] is False


def test_xiaohongshu_body_boundary():
    assert limits.check_xiaohongshu("啊" * 20, "啊" * 500)[0] is True
    assert limits.check_xiaohongshu("啊" * 20, "啊" * 501)[0] is False


def test_mock_video_length_in_band():
    from ip_eval.lint import load_cases as _load
    case = [c for c in _load() if c["category"] == "video"][0]
    proc = subprocess.run(
        [sys.executable, "scripts/mock_tool.py"],
        input=json.dumps(case, ensure_ascii=False),
        cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    text = json.loads(proc.stdout)["text"]
    n = limits.count_chars(text)
    assert 200 <= n <= 300, n
    assert "[停顿]" in text and "[分镜" in text


def test_stats_script_reports_40():
    proc = subprocess.run(
        [sys.executable, "scripts/stats.py"],
        cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    stats = json.loads((ROOT / "stats.json").read_text(encoding="utf-8"))
    assert stats == {"total": 40, "by_category": {
        "topic": 10, "moments": 10, "xiaohongshu": 10, "video": 10}}


def test_suite_yaml_matches_limits_config():
    suite = yaml.safe_load((ROOT / "suite.yaml").read_text(encoding="utf-8"))
    assert suite["suite"] == "ip_content.rewrite"
    assert suite["categories"]["topic"]["count"] == 10
    cfg = limits.load_limits()
    assert cfg["limits"]["moments"]["max_chars"] == 150
    assert cfg["limits"]["xiaohongshu"]["title_max_chars"] == 20
    assert cfg["limits"]["xiaohongshu"]["body_max_chars"] == 500
    assert cfg["limits"]["video"]["min_chars"] == 200
    assert cfg["limits"]["video"]["max_chars"] == 300


def test_all_materials_fictional_markers():
    for case in load_cases():
        assert case["input"]["founder"]
        assert case["input"]["material_type"] in ("创业经历片段", "行业观点", "产品更新说明")
        assert len(case["expected_points"]) == 3
        assert len(case["forbidden_points"]) == 3
