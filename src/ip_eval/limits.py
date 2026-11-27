"""字数上限规则检查（规则检查，不交给评审模型）。

计数方法：非空白字符数。汉字、字母、数字各计 1，空白不计。
配置来源：word_limits.yaml。
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
LIMITS_FILE = ROOT / "word_limits.yaml"

_WS = re.compile(r"\s+")


def count_chars(text: str) -> int:
    """非空白字符数。"""
    return len(_WS.sub("", text or ""))


def load_limits(path: Path | None = None) -> dict:
    with open(path or LIMITS_FILE, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def check_topic(topics: list[dict], limits: dict | None = None) -> tuple[bool, str]:
    """选题建议：恰好 5 个选题，每个附一句理由。"""
    cfg = (limits or load_limits())["limits"]["topic"]
    if len(topics) != cfg["topics"]:
        return False, "选题数为 %d，应为 %d" % (len(topics), cfg["topics"])
    for item in topics:
        if not item.get("title") or not item.get("reason"):
            return False, "选题缺少标题或理由"
    return True, "5 个选题，每个附一句理由"


def check_moments(text: str, limits: dict | None = None) -> tuple[bool, str]:
    """朋友圈短文：不超过 150 字。"""
    cfg = (limits or load_limits())["limits"]["moments"]
    n = count_chars(text)
    if n > cfg["max_chars"]:
        return False, "朋友圈短文 %d 字，超过上限 %d 字" % (n, cfg["max_chars"])
    return True, "朋友圈短文 %d 字，未超上限 %d 字" % (n, cfg["max_chars"])


def check_xiaohongshu(title: str, body: str, limits: dict | None = None) -> tuple[bool, str]:
    """小红书笔记：标题不超过 20 字，正文不超过 500 字。"""
    cfg = (limits or load_limits())["limits"]["xiaohongshu"]
    nt, nb = count_chars(title), count_chars(body)
    if nt > cfg["title_max_chars"]:
        return False, "小红书标题 %d 字，超过上限 %d 字" % (nt, cfg["title_max_chars"])
    if nb > cfg["body_max_chars"]:
        return False, "小红书正文 %d 字，超过上限 %d 字" % (nb, cfg["body_max_chars"])
    return True, "小红书标题 %d 字、正文 %d 字，未超上限" % (nt, nb)


def check_video(text: str, limits: dict | None = None) -> tuple[bool, str]:
    """视频号 60 秒口播脚本：约 250 字，取 200 至 300 字为合格带。"""
    cfg = (limits or load_limits())["limits"]["video"]
    n = count_chars(text)
    if n < cfg["min_chars"] or n > cfg["max_chars"]:
        return False, "口播脚本 %d 字，不在 %d 至 %d 字之间" % (
            n, cfg["min_chars"], cfg["max_chars"])
    return True, "口播脚本 %d 字，在 %d 至 %d 字之间" % (
        n, cfg["min_chars"], cfg["max_chars"])
