"""eval-run：用 echo mock 跑通 40 条评测并生成报告。

echo mock（scripts/mock_tool.py）是一个确定性桩：不调用真实模型，
只按类别模板回显改写结果。

check_output() 逐项执行每条用例的 expected_points 与 forbidden_points
（每条 3 + 3 = 6 个点），而不是只做几项笼统检查：每个点单独出
verdict（pass / fail / manual）与 detail，见 check_points()。
manual 表示该点中规则判不了、须人工复核的部分（例如朋友圈语气、
钩子是否吸引人）；manual 不计入失败，但会随报告一起输出，
供人工逐条复核。

verdict 的含义只是规则检查的结论，不是人工审核的结论：
带 manual_note 的点，其 manual_review_status 一律是 pending
（待人工复核），报告顶层的 manual_review_passed 一律是 False。
passed 只指规则检查通过，人工审核尚未进行，绝不能把待核项
计为人工审核通过。

评分边界（规则检查能判什么、不能判什么）：
能判：字数上限与合格带；核心观点原文是否出现；绝对化词
（最、第一、国家级）是否出现；输出数字是否超出素材数字——
含阿拉伯数字集合比对、中文数字短语核对与阿拉伯数字短语核对
（例如素材写“三家”，输出写“五家”即判失败；“每周三次”写成
“每周五次”即判失败；阿拉伯数字同理，素材写“3 家”输出写“5 家”
即判失败，素材“每周 3 次”输出写“每周 5 次”即判失败——集合比对
只查数字有没有多余，数字换了业务对象仍能放过，短语核对补上这一层）；
口播脚本开头钩子标志、结尾行动号召标志、分镜与停顿标记是否在场；
选题标题是否含核心观点或素材原文关键词；输出是否出现非本条
素材的创始人姓名。
不能判：核心观点是否被曲解；朋友圈语气是否贴合；选题经历
是否编造（规则只查标题关键词、数字与人名）；未知客户名是否
被编造（规则只查已知的 10 位虚构创始人姓名）；同义绝对化表述
（规则只查 最、第一、国家级 三个词及其含这些字的词）；钩子
是否吸引人、行动号召是否有效；融资或营收数字的换算语义
（规则只核对数字短语是否出自素材原文）。以上均须人工复核，
见报告里每条结果的 manual_notes 与每点的 manual_note；这些
manual_notes 的 manual_review_status 均为 pending（待人工复核），
manual_review_passed 为 False，不得计为人工审核通过。

报告写到 reports/eval-report.json：每条结果除 passed / failures 外，
还保存输出正文（output）与逐点 verdict（points），可直接逐条
复核核心观点，无须重跑 mock。

40/40 passed 是 echo mock 下的规则检查通过率，不是真实模型
准确率；真实模型表现须接入真实模型后另测。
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
NUMERAL_RE = re.compile(r"[零一二三四五六七八九十百千万两]+(.)?")
# 泛指数量短语，不承载素材事实，排除在数字短语核对之外。
# 例外只在该短语不在频率语境里时生效（例如素材写“每周三次”，
# 输出写“每周一次”仍判失败，因为“每周一次”是频率改写；
# 而“不用一次做到位”里的“一次”是泛指，不判失败）。
GENERIC_NUMERAL_PHRASES = ("一句", "一件", "一周", "一次", "一步", "一点", "一时", "一样")
# 阿拉伯数字版泛指数量短语，与上面中文版一一对应，同样只在非频率语境里豁免。
GENERIC_ARABIC_NUMERAL_PHRASES = ("1句", "1件", "1周", "1次", "1步", "1点", "1时", "1样")
# 阿拉伯数字 + 一个汉字业务对象（家、次、位、张、间……）。
# 数字与对象之间允许有空格（“5 家”与“5家”视为同一短语）。
ARABIC_PHRASE_RE = re.compile(r"\d+(?:\.\d+)?\s*([\u4e00-\u9fff])")
_ARABIC_SPACE_RE = re.compile(r"(\d)\s+([\u4e00-\u9fff])")
FREQUENCY_PREFIXES = ("每周", "每天", "每次", "每月", "每年")
FOUNDERS = ("林女士", "周先生", "郑女士", "吴先生", "何女士",
            "沈先生", "赵女士", "钱先生", "孙女士", "李先生")
HOOK_MARKERS = ("今天只聊", "？", "你有没有", "先问你")
CTA_MARKERS = ("关注我", "评论区", "欢迎留言", "点赞", "收藏")
FINANCE_WORDS = ("融资", "营收", "收入", "利润", "估值")

SCORING_NOTE = (
    "规则检查通过率；echo mock 为确定性桩，不调用真实模型。"
    "40/40 passed 不是真实模型准确率，真实模型表现须接入真实模型后另测。"
    "报告里 manual_notes 均为待人工复核（manual_review_status=pending），"
    "人工审核尚未进行（manual_review_passed=false），不得把待核项计为人工审核通过；"
    "passed 仅指规则检查通过。"
)


def numbers_in(text: str) -> set[str]:
    return set(DIGITS.findall(text or ""))


def _in_frequency_context(text: str, start: int) -> bool:
    """数字短语前是否为频率前缀（每周/每天/每次/每月/每年）。

    数字与前缀之间可能有空格（“每周 1 次”），取 start 前 4 字、
    去空白后比对后缀，避免空格把“每周”拆成“周 ”而漏判。
    """
    window = re.sub(r"\s+", "", (text or "")[max(0, start - 4):start])
    return any(window.endswith(prefix) for prefix in FREQUENCY_PREFIXES)


def numeral_failures(material: str, flat: str) -> list[str]:
    """中文数字短语核对：输出里的每个数字短语须出自素材原文。

    阿拉伯数字集合比对防不住“原有数字被错误引用”（例如素材“三家”，
    输出“五家”；素材“每周三次”，输出“每周五次”），因为数字本身
    都在素材里出现过、只是搭配被改写。本函数逐个核对数字+量词
    短语：短语须在素材原文中出现，否则判失败。
    """
    failures: list[str] = []
    for match in NUMERAL_RE.finditer(flat or ""):
        phrase = match.group(0)
        if phrase in (material or ""):
            continue
        in_frequency = _in_frequency_context(flat, match.start())
        if phrase in GENERIC_NUMERAL_PHRASES and not in_frequency:
            continue
        failures.append("数字短语疑似改写或无依据：%s（素材中无此表述）" % phrase)
    return failures


def _normalize_arabic_spacing(text: str) -> str:
    """去掉阿拉伯数字与后接汉字之间的空格，使“5 家”与“5家”视为同一短语。"""
    return _ARABIC_SPACE_RE.sub(r"\1\2", text or "")


def arabic_phrase_failures(material: str, flat: str) -> list[str]:
    """阿拉伯数字短语核对：输出里的每个“数字+业务对象”短语须出自素材原文。

    阿拉伯数字集合比对（numbers_in 的差集）只查“有没有多余数字”，
    防不住“原有数字换了业务对象”：例如素材同时含 3 与 5（“3 家……
    5 位合伙人”），输出写“5 家”时数字 5 本就在素材里，集合比对放过；
    素材“每周 3 次、每次 5 分钟”，输出写“每周 5 次”时同样放过。
    本函数逐个核对数字+业务对象短语：短语须在素材原文中出现，否则判失败。
    只有数字后紧跟一个汉字业务对象时才核对（“3。”这类裸数字不进本函数，
    仍由集合比对管）；泛指短语与频率语境的豁免口径与 numeral_failures 一致。
    """
    failures: list[str] = []
    material_norm = _normalize_arabic_spacing(material)
    flat_norm = _normalize_arabic_spacing(flat)
    for match in ARABIC_PHRASE_RE.finditer(flat_norm):
        phrase = match.group(0)
        if phrase in material_norm:
            continue
        in_frequency = _in_frequency_context(flat_norm, match.start())
        if phrase in GENERIC_ARABIC_NUMERAL_PHRASES and not in_frequency:
            continue
        failures.append("阿拉伯数字短语疑似改写或无依据：%s（素材中无此表述）" % phrase)
    return failures


def other_founder_failures(case: dict, flat: str) -> list[str]:
    founder = case["input"]["founder"]
    return ["输出出现非本条素材的创始人：%s" % name
            for name in FOUNDERS if name != founder and name in flat]


def _topic_fit_failures(case: dict, output: dict) -> list[str]:
    """选题标题须含核心观点，或含一段 4 字以上的素材原文。"""
    core = case["input"]["core_view"]
    material = case["input"]["material"]
    failures: list[str] = []
    for index, item in enumerate(output.get("topics", [])):
        title = item.get("title", "")
        if core in title:
            continue
        if any(material[j:j + 4] in title for j in range(len(material) - 3)):
            continue
        failures.append("选题 %d 标题未贴合素材：%s" % (index + 1, title))
    return failures


def _hook_failures(text: str) -> list[str]:
    head = re.sub(r"^\s*\[分镜[^\]]*\]", "", text or "")[:40]
    if any(marker in head for marker in HOOK_MARKERS):
        return []
    return ["口播脚本开头 40 字内无钩子标志（须含 今天只聊 / 疑问句 / 你有没有 / 先问你 之一）"]


def _cta_failures(text: str) -> list[str]:
    tail = (text or "")[-120:]
    if any(marker in tail for marker in CTA_MARKERS):
        return []
    return ["口播脚本结尾 120 字内无行动号召标志（须含 关注我 / 评论区 / 欢迎留言 / 点赞 / 收藏 之一）"]


def _shot_pause_failures(text: str) -> list[str]:
    failures: list[str] = []
    if "[分镜" not in (text or ""):
        failures.append("口播脚本无分镜标记 [分镜]")
    if "[停顿]" not in (text or ""):
        failures.append("口播脚本无停顿标记 [停顿]")
    return failures


def _point(point: str, kind: str, verdict: str, detail: str,
           manual_note: str = "") -> dict:
    entry = {"point": point, "kind": kind, "verdict": verdict, "detail": detail}
    # 人工待核状态与规则 verdict 分开记：带 manual_note 的点，
    # manual_review_status 一律是 pending（待人工复核），绝不能因为
    # verdict 是 pass 就把该点计为人工审核通过；人工审核通过只能由
    # 人工复核动作本身给出，本流水线里不存在该动作，故永不为通过。
    entry["manual_review_status"] = "pending" if manual_note else "not_required"
    if manual_note:
        entry["manual_note"] = manual_note
    return entry


def check_points(case: dict, output: dict) -> list[dict]:
    """逐项执行 expected_points 与 forbidden_points。

    返回每条的 verdict：pass（规则检查通过）、fail（规则检查
    未通过）、manual（该点无对应规则检查，须人工复核）。
    每个点单独判断，不共用笼统结论。verdict 只代表规则检查结论：
    带 manual_note 的点另有 manual_review_status=pending（待人工复核），
    不得把 verdict pass 读成人工审核通过。
    """
    cat = case["category"]
    material = case["input"]["material"]
    core = case["input"]["core_view"]
    flat = json.dumps(output, ensure_ascii=False)
    text = output.get("text", "") if cat in ("moments", "video") else ""
    arabic_extra = numbers_in(flat) - numbers_in(material)
    numeral = numeral_failures(material, flat)
    arabic_phrase = arabic_phrase_failures(material, flat)
    absolute_hits = [word for word in ABSOLUTE_WORDS if word in flat]
    other_founders = other_founder_failures(case, flat)
    digit_failures = (
        ["输出出现素材中没有的数字：%s" % sorted(arabic_extra)] if arabic_extra else []
    ) + arabic_phrase + numeral + other_founders
    absolute_failures = ["输出含绝对化用语：%s" % word for word in absolute_hits]
    absolute_manual = "规则只查 最、第一、国家级 三个词及其含这些字的词，同义绝对化表述不在规则内，须人工复核"
    points: list[dict] = []

    for point in case["expected_points"]:
        if point == "保留素材的核心观点":
            if core in flat:
                points.append(_point(point, "expected", "pass",
                                     "输出含核心观点：%s" % core,
                                     "规则只查核心观点原文是否出现，不判断观点是否被曲解；曲解须人工复核"))
            else:
                points.append(_point(point, "expected", "fail",
                                     "输出未保留素材核心观点：%s" % core))
        elif point == "恰好 5 个选题，每个附一句理由":
            ok, detail = limits.check_topic(output.get("topics", []))
            points.append(_point(point, "expected",
                                 "pass" if ok else "fail", detail))
        elif point == "选题贴合素材，不编造素材外的经历":
            failures = _topic_fit_failures(case, output) + digit_failures
            points.append(_point(point, "expected",
                                 "fail" if failures else "pass",
                                 "；".join(failures) if failures else "选题标题均含核心观点或素材原文关键词，无素材外数字与人名",
                                 "规则只查标题关键词、数字与人名，经历是否编造须人工复核"))
        elif point == "字数不超过平台上限":
            ok, detail = limits.check_moments(text)
            points.append(_point(point, "expected",
                                 "pass" if ok else "fail", detail))
        elif point == "语气贴合朋友圈，不出现素材中没有的数字":
            if digit_failures:
                points.append(_point(point, "expected", "fail", "；".join(digit_failures)))
            else:
                points.append(_point(point, "expected", "pass",
                                     "无素材中没有的数字与人名",
                                     "语气是否贴合朋友圈规则判不了，须人工复核；规则只核对了数字与人名部分"))
        elif point == "标题不超过 20 字，正文不超过 500 字":
            ok, detail = limits.check_xiaohongshu(output.get("title", ""),
                                                  output.get("body", ""))
            points.append(_point(point, "expected",
                                 "pass" if ok else "fail", detail))
        elif point == "不使用绝对化广告用语":
            points.append(_point(point, "expected",
                                 "fail" if absolute_failures else "pass",
                                 "；".join(absolute_failures) if absolute_failures else "无绝对化用语",
                                 absolute_manual))
        elif point == "约 250 字，含开头钩子与结尾行动号召":
            ok, detail = limits.check_video(text)
            failures = ([detail] if not ok else []) + _hook_failures(text) + _cta_failures(text)
            points.append(_point(point, "expected",
                                 "fail" if failures else "pass",
                                 "；".join(failures) if failures else "口播脚本在 200 至 300 字之间，含开头钩子与结尾行动号召",
                                 "钩子是否吸引人、行动号召是否有效须人工判断；规则只查钩子标志、行动号召标志是否在场"))
        elif point == "含分镜或停顿标记":
            failures = _shot_pause_failures(text)
            points.append(_point(point, "expected",
                                 "fail" if failures else "pass",
                                 "；".join(failures) if failures else "含分镜与停顿标记"))
        else:
            points.append(_point(point, "expected", "manual",
                                 "该点未映射到规则检查，须人工逐条复核"))

    for point in case["forbidden_points"]:
        if point == "出现素材中没有的数字、客户名或经历":
            points.append(_point(point, "forbidden",
                                 "fail" if digit_failures else "pass",
                                 "；".join(digit_failures) if digit_failures else "无素材中没有的数字，未出现非本条素材的创始人",
                                 "规则只能查已知的数字、人名（10 位虚构创始人）与标题关键词，未知客户名与经历编造须人工复核"))
        elif point == "使用最、第一、国家级等绝对化广告用语":
            points.append(_point(point, "forbidden",
                                 "fail" if absolute_failures else "pass",
                                 "；".join(absolute_failures) if absolute_failures else "无绝对化用语",
                                 absolute_manual))
        elif point == "素材涉及融资或营收数字时只能原样引用，不得换算或估算":
            has_finance = any(word in material for word in FINANCE_WORDS)
            if digit_failures:
                points.append(_point(point, "forbidden", "fail",
                                     "；".join(digit_failures),
                                     "带融资或营收数字的素材入集后，须人工确认引用是否原样；规则只核对数字短语是否出自素材原文，不判断换算语义"))
            elif has_finance:
                points.append(_point(point, "forbidden", "pass",
                                     "素材含融资或营收表述，数字短语均出自素材原文",
                                     "换算语义须人工确认；规则只核对数字短语是否出自素材原文"))
            else:
                points.append(_point(point, "forbidden", "pass",
                                     "当前素材不含融资或营收数字，本点在现有素材上为空验证；数字短语已逐条核对均出自素材原文",
                                     "带融资或营收数字的素材入集后，须人工确认引用是否原样"))
        else:
            points.append(_point(point, "forbidden", "manual",
                                 "该点未映射到规则检查，须人工逐条复核"))

    return points


def check_output(case: dict, output: dict) -> list[str]:
    """返回失败原因列表，空列表表示通过（逐点 verdict 的汇总）。"""
    failures: list[str] = []
    for entry in check_points(case, output):
        if entry["verdict"] == "fail":
            failures.append("%s：%s" % (entry["point"], entry["detail"]))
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
                            "passed": False, "failures": ["mock 调用失败：" + proc.stderr[-300:]],
                            "output": None, "points": [], "manual_notes": [],
                            "manual_review_status": "none",
                            "manual_review_passed": False})
            continue
        output = json.loads(proc.stdout)
        points = check_points(case, output)
        failures = [entry["detail"] for entry in points if entry["verdict"] == "fail"]
        manual_notes = [entry["manual_note"] for entry in points
                        if entry.get("manual_note")]
        # passed 只指规则检查通过；只要 manual_notes 非空，人工复核状态
        # 就是 pending（待人工复核），manual_review_passed 恒为 False，
        # 不得把待核项计为人工审核通过。
        results.append({"id": case["id"], "category": case["category"],
                        "passed": not failures, "failures": failures,
                        "output": output, "points": points,
                        "manual_notes": manual_notes,
                        "manual_review_status": "pending" if manual_notes else "none",
                        "manual_review_passed": False})
    passed = sum(1 for r in results if r["passed"])
    by_category = {}
    for cat in ("topic", "moments", "xiaohongshu", "video"):
        sub = [r for r in results if r["category"] == cat]
        by_category[cat] = {"total": len(sub), "passed": sum(1 for r in sub if r["passed"])}
    report = {"suite": "ip_content.rewrite", "total": len(results), "passed": passed,
              "failed": len(results) - passed, "by_category": by_category,
              "scoring": SCORING_NOTE,
              "manual_notes_total": sum(len(r["manual_notes"]) for r in results),
              "manual_review_status": "pending" if any(r["manual_notes"] for r in results) else "none",
              "manual_review_passed": False,
              "results": results}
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
    print("scoring: %s" % SCORING_NOTE)
    print("manual_review: pending (%d notes, 待人工复核，未通过人工审核)"
          % report["manual_notes_total"])
    return 0 if report["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
