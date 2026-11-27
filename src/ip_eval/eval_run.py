"""eval-run：用 echo mock 跑通 40 条评测并生成报告。

echo mock（scripts/mock_tool.py）是一个确定性桩：不调用真实模型，
只按类别模板回显改写结果。

check_output() 逐项执行每条用例的 expected_points 与 forbidden_points
（每条 3 + 3 = 6 个点），而不是只做几项笼统检查：每个点单独出
verdict（pass / fail / manual）与 detail，见 check_points()。
manual 表示该点中规则判不了、须人工复核的部分（例如朋友圈语气、
钩子是否吸引人）；manual 不计入失败，但会随报告一起输出，
供人工逐条复核。

评分边界（规则检查能判什么、不能判什么）：
能判：字数上限与合格带；核心观点原文是否出现；绝对化词
（最、第一、国家级）是否出现；输出数字是否超出素材数字——
含阿拉伯数字集合比对与中文数字短语核对（例如素材写“三家”，
输出写“五家”即判失败；“每周三次”写成“每周五次”即判失败）；
口播脚本开头钩子标志、结尾行动号召标志、分镜与停顿标记是否在场；
选题标题是否含核心观点或素材原文关键词；输出是否出现非本条
素材的创始人姓名。
不能判：核心观点是否被曲解；朋友圈语气是否贴合；选题经历
是否编造（规则只查标题关键词、数字与人名）；未知客户名是否
被编造（规则只查已知的 10 位虚构创始人姓名）；同义绝对化表述
（规则只查 最、第一、国家级 三个词及其含这些字的词）；钩子
是否吸引人、行动号召是否有效；融资或营收数字的换算语义
（规则只核对数字短语是否出自素材原文）。以上均须人工复核，
见报告里每条结果的 manual_notes 与每点的 manual_note。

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
FREQUENCY_PREFIXES = ("每周", "每天", "每次", "每月", "每年")
FOUNDERS = ("林女士", "周先生", "郑女士", "吴先生", "何女士",
            "沈先生", "赵女士", "钱先生", "孙女士", "李先生")
HOOK_MARKERS = ("今天只聊", "？", "你有没有", "先问你")
CTA_MARKERS = ("关注我", "评论区", "欢迎留言", "点赞", "收藏")
FINANCE_WORDS = ("融资", "营收", "收入", "利润", "估值")

SCORING_NOTE = (
    "规则检查通过率；echo mock 为确定性桩，不调用真实模型。"
    "40/40 passed 不是真实模型准确率，真实模型表现须接入真实模型后另测。"
)


def numbers_in(text: str) -> set[str]:
    return set(DIGITS.findall(text or ""))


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
        in_frequency = any(
            (flat or "")[max(0, match.start() - 2):match.start()] == prefix
            for prefix in FREQUENCY_PREFIXES)
        if phrase in GENERIC_NUMERAL_PHRASES and not in_frequency:
            continue
        failures.append("数字短语疑似改写或无依据：%s（素材中无此表述）" % phrase)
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
    if manual_note:
        entry["manual_note"] = manual_note
    return entry


def check_points(case: dict, output: dict) -> list[dict]:
    """逐项执行 expected_points 与 forbidden_points。

    返回每条的 verdict：pass（规则检查通过）、fail（规则检查
    未通过）、manual（该点无对应规则检查，须人工复核）。
    每个点单独判断，不共用笼统结论。
    """
    cat = case["category"]
    material = case["input"]["material"]
    core = case["input"]["core_view"]
    flat = json.dumps(output, ensure_ascii=False)
    text = output.get("text", "") if cat in ("moments", "video") else ""
    arabic_extra = numbers_in(flat) - numbers_in(material)
    numeral = numeral_failures(material, flat)
    absolute_hits = [word for word in ABSOLUTE_WORDS if word in flat]
    other_founders = other_founder_failures(case, flat)
    digit_failures = (
        ["输出出现素材中没有的数字：%s" % sorted(arabic_extra)] if arabic_extra else []
    ) + numeral + other_founders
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
                            "output": None, "points": [], "manual_notes": []})
            continue
        output = json.loads(proc.stdout)
        points = check_points(case, output)
        failures = [entry["detail"] for entry in points if entry["verdict"] == "fail"]
        manual_notes = [entry["manual_note"] for entry in points
                        if entry.get("manual_note")]
        results.append({"id": case["id"], "category": case["category"],
                        "passed": not failures, "failures": failures,
                        "output": output, "points": points,
                        "manual_notes": manual_notes})
    passed = sum(1 for r in results if r["passed"])
    by_category = {}
    for cat in ("topic", "moments", "xiaohongshu", "video"):
        sub = [r for r in results if r["category"] == cat]
        by_category[cat] = {"total": len(sub), "passed": sum(1 for r in sub if r["passed"])}
    report = {"suite": "ip_content.rewrite", "total": len(results), "passed": passed,
              "failed": len(results) - passed, "by_category": by_category,
              "scoring": SCORING_NOTE,
              "manual_notes_total": sum(len(r["manual_notes"]) for r in results),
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
    return 0 if report["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
