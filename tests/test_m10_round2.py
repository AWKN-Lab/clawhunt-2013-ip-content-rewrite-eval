"""M10 第二轮返工测试（GPT 第 24 批第二轮终审必改，2026-11-28）。

M10 由两条组成，缺一不可：
（一）阿拉伯数字与业务对象错误搭配的反例：集合比对只查数字有没有
多余，防不住“原有数字换了业务对象”（素材同时含 3 与 5，输出把
“3 家”写成“5 家”时数字 5 本就在素材里，集合比对放过）。新增
arabic_phrase_failures() 逐个核对“数字+业务对象”短语，短语须在
素材原文中出现，否则判失败。
（二）人工待核项不得计为人工审核通过：manual_notes 只能记为
待人工复核（manual_review_status=pending，manual_review_passed=false）；
passed 只指规则检查通过，verdict pass 不代表人工审核通过。
"""

import copy
import json
import subprocess
import sys
from pathlib import Path

from ip_eval.eval_run import arabic_phrase_failures, check_output, check_points, numbers_in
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


# 素材同时含 3 与 5：集合比对的差集为空，旧逻辑放过换对象。
CASE_3_AND_5 = (
    "林女士三年前在社区里开了一家小茶饮店，从三张桌子做起，"
    "如今有了 3 家社区店，另有 5 位合伙人。她每天早上自己到店备料，"
    "坚持把出品稳定放在开店数量之前。")
CASE_FREQ_3_AND_5 = (
    "周先生经营一家社区健身工作室已有五年，他认为训练计划要贴合"
    "上班族的生活节奏，每周 3 次、每次 5 分钟，比突击训练更容易坚持下去。")


# --- （一）阿拉伯数字换业务对象必须判失败 ---

def test_arabic_digit_swapped_object_fails():
    # 反例 1：素材“3 家”→输出“5 家”。
    case = copy.deepcopy(_by_id("ip_content.rewrite-002"))
    case["input"]["material"] = CASE_3_AND_5
    output = {"text": "小店先活下来，再谈规模。从三张桌子做起，如今有了 5 家社区店。"}
    flat = json.dumps(output, ensure_ascii=False)
    # 先证实漏洞存在：数字 5 本就在素材里，集合比对差集为空，旧逻辑放过。
    assert numbers_in(flat) - numbers_in(case["input"]["material"]) == set()
    points = check_points(case, output)
    entry = _point(points, "出现素材中没有的数字、客户名或经历")
    assert entry["verdict"] == "fail"
    assert "5家" in entry["detail"]
    assert check_output(case, output)


def test_arabic_frequency_swapped_fails():
    # 反例 2：素材“每周 3 次”→输出“每周 5 次”（无空格与有空格两种写法都须拦住）。
    case = copy.deepcopy(_by_id("ip_content.rewrite-006"))
    case["input"]["material"] = CASE_FREQ_3_AND_5
    for text in (
        "训练计划要贴合生活节奏。每周5次、每次5分钟，比突击训练更容易坚持下去。",
        "训练计划要贴合生活节奏。每周 5 次、每次 5 分钟，比突击训练更容易坚持下去。",
    ):
        output = {"text": text}
        flat = json.dumps(output, ensure_ascii=False)
        assert numbers_in(flat) - numbers_in(case["input"]["material"]) == set()
        points = check_points(case, output)
        entry = _point(points, "出现素材中没有的数字、客户名或经历")
        assert entry["verdict"] == "fail", text
        assert "5次" in entry["detail"], entry["detail"]
        assert check_output(case, output)


def test_arabic_phrase_requote_passes():
    # 正例：素材原样引用“3 家”“5 位”判通过。
    case = copy.deepcopy(_by_id("ip_content.rewrite-002"))
    case["input"]["material"] = CASE_3_AND_5
    output = {"text": "小店先活下来，再谈规模。如今有了 3 家社区店，另有 5 位合伙人。"}
    assert arabic_phrase_failures(case["input"]["material"],
                                  json.dumps(output, ensure_ascii=False)) == []
    assert check_output(case, output) == []


def test_arabic_generic_phrase_passes_and_frequency_fails():
    material = _by_id("ip_content.rewrite-002")["input"]["material"]
    # 泛指短语（阿拉伯数字版）不承载素材事实，判通过。
    assert arabic_phrase_failures(material, "先从 1 件小事开始，做 1 周再决定。") == []
    # 频率语境除外：“每周 1 次”是频率改写，须判失败。
    failures = arabic_phrase_failures(CASE_FREQ_3_AND_5, "训练计划：每周 1 次。")
    assert failures and "1次" in "；".join(failures)


def test_arabic_phrase_failures_direct():
    failures = arabic_phrase_failures(CASE_3_AND_5, "如今有了 5 家社区店。")
    assert failures == ["阿拉伯数字短语疑似改写或无依据：5家（素材中无此表述）"]
    assert arabic_phrase_failures(CASE_3_AND_5, "如今有了 3 家社区店。") == []


def test_arabic_bare_digit_without_object_not_phrase_checked():
    # 边界：数字后无汉字业务对象（“3。”）不进短语核对，仍由集合比对管；
    # 此处 3 本就在素材里，短语核对返回空，不误判。
    assert arabic_phrase_failures(CASE_3_AND_5, "数字是 3。") == []


# --- （二）人工待核项不得计为人工审核通过 ---

def test_point_manual_review_status_pending():
    case = _by_id("ip_content.rewrite-002")
    points = check_points(case, _mock_output(case))
    entry = _point(points, "语气贴合朋友圈，不出现素材中没有的数字")
    # 关键组合：规则 verdict 是 pass，但人工待核状态仍是 pending——
    # pass 只指规则检查通过，不代表人工审核通过。
    assert entry["verdict"] == "pass"
    assert entry["manual_review_status"] == "pending"
    assert "人工复核" in entry["manual_note"]
    for point in points:
        if point.get("manual_note"):
            assert point["manual_review_status"] == "pending"
        else:
            assert point["manual_review_status"] == "not_required"


def test_report_manual_notes_are_pending_not_passed():
    proc = subprocess.run(
        [sys.executable, "scripts/eval_run.py"],
        cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    raw = REPORT.read_text(encoding="utf-8")
    report = json.loads(raw)
    assert report["manual_notes_total"] == 200
    assert report["manual_review_status"] == "pending"
    assert report["manual_review_passed"] is False
    assert "不得把待核项计为人工审核通过" in report["scoring"]
    # 报告全文不得出现把待核写成通过的口径：唯一一处“人工审核通过”
    # 只在“不得把待核项计为人工审核通过”这句否定里；不得出现复核通过。
    assert raw.count("人工审核通过") == 1
    assert "不得把待核项计为人工审核通过" in raw
    assert "人工复核通过" not in raw
    assert '"manual_review_passed": true' not in raw
    for result in report["results"]:
        assert result["manual_review_status"] == "pending"
        assert result["manual_review_passed"] is False
        # 规则检查通过的结果，其人工复核状态仍是待核：passed 不蕴含人工通过。
        assert result["passed"] is True
        for point in result["points"]:
            if point.get("manual_note"):
                assert point["manual_review_status"] == "pending"
