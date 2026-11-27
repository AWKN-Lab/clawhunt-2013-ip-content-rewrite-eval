"""M1–M3 返工测试（GPT 第 24 批终审必改，2026-11-28）。

M1：check_output() 逐项执行 expected_points 与 forbidden_points
（每条 3 + 3 = 6 个点），每个点单独出 verdict。
M2：口播脚本补开头钩子、行动号召、停顿标记三项检查；
数字集合比对补防错误引用反例（中文数字短语核对）。
M3：报告 JSON 保存每条输出正文与逐点 verdict，可逐条复核核心观点。
"""

import json
import subprocess
import sys
from pathlib import Path

from ip_eval.eval_run import check_output, check_points, numeral_failures
from ip_eval.lint import load_cases

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "reports" / "eval-report.json"


def _by_id(case_id: str) -> dict:
    return {c["id"]: c for c in load_cases()}[case_id]


def _point(points: list[dict], text: str) -> dict:
    return {p["point"]: p for p in points}[text]


def _mock_output(case: dict) -> dict:
    proc = subprocess.run(
        [sys.executable, "scripts/mock_tool.py"],
        input=json.dumps(case, ensure_ascii=False),
        cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


# --- M1：逐项执行 ---

def test_points_cover_all_expected_and_forbidden():
    for case in load_cases():
        points = check_points(case, _mock_output(case))
        assert len(points) == 6
        assert [p["point"] for p in points[:3]] == case["expected_points"]
        assert [p["point"] for p in points[3:]] == case["forbidden_points"]
        assert [p["kind"] for p in points] == ["expected"] * 3 + ["forbidden"] * 3
        assert all(p["verdict"] == "pass" for p in points)


def test_missing_core_view_fails_expected_point():
    case = _by_id("ip_content.rewrite-004")  # video，林女士
    output = {"text": "今天只聊一句话：开店这件事。[停顿]每天做事做出来的。"
                      "关注我，下期继续聊，也欢迎在评论区说说你的做法。"}
    points = check_points(case, output)
    assert _point(points, "保留素材的核心观点")["verdict"] == "fail"
    assert check_output(case, output)


def test_absolute_word_fails_forbidden_point():
    case = _by_id("ip_content.rewrite-002")  # moments，林女士
    output = {"text": "小店先活下来，再谈规模。这是最用心的一家店。"}
    points = check_points(case, output)
    assert _point(points, "使用最、第一、国家级等绝对化广告用语")["verdict"] == "fail"
    assert check_output(case, output)


def test_extra_arabic_digit_fails_forbidden_point():
    case = _by_id("ip_content.rewrite-002")
    output = {"text": "小店先活下来，再谈规模。店里已有 999 位客人来过。"}
    points = check_points(case, output)
    entry = _point(points, "出现素材中没有的数字、客户名或经历")
    assert entry["verdict"] == "fail"
    assert "999" in entry["detail"]
    assert check_output(case, output)


def test_topic_title_off_material_fails_fit_point():
    case = _by_id("ip_content.rewrite-001")  # topic，林女士
    output = {"topics": [{"title": "月入百万的秘密", "reason": "这个角度能讲清赚钱。"}] * 5}
    points = check_points(case, output)
    entry = _point(points, "选题贴合素材，不编造素材外的经历")
    assert entry["verdict"] == "fail"
    assert "月入百万的秘密" in entry["detail"]
    assert check_output(case, output)


def test_other_founder_name_fails_forbidden_point():
    case = _by_id("ip_content.rewrite-002")  # 林女士的素材
    output = {"text": "小店先活下来，再谈规模。周先生也常来店里坐坐。"}
    points = check_points(case, output)
    entry = _point(points, "出现素材中没有的数字、客户名或经历")
    assert entry["verdict"] == "fail"
    assert "周先生" in entry["detail"]


def test_manual_note_recorded_for_tone_point():
    case = _by_id("ip_content.rewrite-002")
    points = check_points(case, _mock_output(case))
    entry = _point(points, "语气贴合朋友圈，不出现素材中没有的数字")
    assert entry["verdict"] == "pass"
    assert "人工复核" in entry["manual_note"]


# --- M2：口播三要素与数字防错误引用 ---

def test_mock_video_passes_hook_cta_pause():
    case = _by_id("ip_content.rewrite-004")
    output = _mock_output(case)
    assert check_output(case, output) == []
    points = check_points(case, output)
    assert _point(points, "约 250 字，含开头钩子与结尾行动号召")["verdict"] == "pass"
    assert _point(points, "含分镜或停顿标记")["verdict"] == "pass"


def _video_text(core: str, head: str, tail: str, pause: bool = True) -> str:
    parts = ["[分镜：创始人面对镜头]" + head + core + "。",
             "[分镜：店内日常画面]这句话不是想出来的，是每天做事做出来的。",
             "[分镜：工作台特写]看着小，坚持下来，分量就不一样了。",
             "[分镜：创始人继续讲述]先从一件小事开始，做一周，再决定要不要继续。",
             "[分镜：创始人面对镜头]" + tail]
    text = "".join(parts)
    if pause:
        text = text.replace("做出来的。", "做出来的。[停顿]", 1)
    while len("".join(text.split())) < 240:
        text += "这一步做稳了，后面的事才好往下走。"
    return text


def test_video_without_hook_fails():
    case = _by_id("ip_content.rewrite-004")
    core = case["input"]["core_view"]
    text = _video_text(core, "今天我们来讲讲开店的事：", "关注我，下期继续聊，也欢迎在评论区说说你的做法。")
    points = check_points(case, {"text": text})
    entry = _point(points, "约 250 字，含开头钩子与结尾行动号召")
    assert entry["verdict"] == "fail"
    assert "钩子" in entry["detail"]


def test_video_without_cta_fails():
    case = _by_id("ip_content.rewrite-004")
    core = case["input"]["core_view"]
    text = _video_text(core, "大家好，今天只聊一句话：", "这就是今天想聊的内容。")
    points = check_points(case, {"text": text})
    entry = _point(points, "约 250 字，含开头钩子与结尾行动号召")
    assert entry["verdict"] == "fail"
    assert "行动号召" in entry["detail"]


def test_video_without_pause_marker_fails():
    case = _by_id("ip_content.rewrite-004")
    core = case["input"]["core_view"]
    text = _video_text(core, "大家好，今天只聊一句话：",
                       "关注我，下期继续聊，也欢迎在评论区说说你的做法。", pause=False)
    assert "[停顿]" not in text
    points = check_points(case, {"text": text})
    entry = _point(points, "含分镜或停顿标记")
    assert entry["verdict"] == "fail"
    assert "停顿" in entry["detail"]


def test_numeral_misquote_fails():
    # 反例 1：素材“三家”→输出“五家”。
    case = _by_id("ip_content.rewrite-002")
    material = case["input"]["material"]
    assert "三家" in material
    output = {"text": "小店先活下来，再谈规模。从三张桌子做起，如今有了五家社区店。"}
    points = check_points(case, output)
    entry = _point(points, "出现素材中没有的数字、客户名或经历")
    assert entry["verdict"] == "fail"
    assert "五家" in entry["detail"]
    # 反例 2：素材“每周三次”→输出“每周五次”。
    case_zhou = _by_id("ip_content.rewrite-006")
    assert "每周三次" in case_zhou["input"]["material"]
    output_zhou = {"text": "训练计划要贴合生活节奏。每周五次、每次一小时，比突击训练更容易坚持下去。"}
    points_zhou = check_points(case_zhou, output_zhou)
    entry_zhou = _point(points_zhou, "出现素材中没有的数字、客户名或经历")
    assert entry_zhou["verdict"] == "fail"
    assert "五次" in entry_zhou["detail"]


def test_numeral_requote_passes():
    case = _by_id("ip_content.rewrite-002")
    output = {"text": "小店先活下来，再谈规模。从三张桌子做起，如今有了三家社区店。"}
    assert numeral_failures(case["input"]["material"],
                            json.dumps(output, ensure_ascii=False)) == []
    assert check_output(case, output) == []


def test_generic_numeral_phrases_pass():
    case = _by_id("ip_content.rewrite-002")
    material = case["input"]["material"]
    flat = "今天只聊一句话：先从一件小事开始，做一周，再决定要不要继续。分量就不一样了。"
    assert numeral_failures(material, flat) == []


# --- M3：报告保存输出正文，可逐条复核 ---

def test_report_saves_output_text():
    proc = subprocess.run(
        [sys.executable, "scripts/eval_run.py"],
        cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    assert report["total"] == 40
    assert report["passed"] == 40
    assert "不是真实模型准确率" in report["scoring"]
    for case in load_cases():
        result = {r["id"]: r for r in report["results"]}[case["id"]]
        assert isinstance(result["output"], dict)
        assert case["input"]["core_view"] in json.dumps(result["output"], ensure_ascii=False)
        assert len(result["points"]) == 6
        assert [p["point"] for p in result["points"]] == (
            case["expected_points"] + case["forbidden_points"])
        assert all(p["verdict"] == "pass" for p in result["points"])
