"""echo mock：被测工具的确定性桩，不调用真实模型。

从 stdin 读一条 case JSON，按类别回显改写结果到 stdout。
输出只用素材中的观点与表述，不引入素材外的数字、客户名或经历，
不使用绝对化广告用语。口播脚本含开头钩子、结尾行动号召、
分镜与停顿标记，字数控制在 240 至 260 字之间。
"""

from __future__ import annotations

import json
import sys


def _count(text: str) -> int:
    return len("".join(text.split()))


def _topic(case: dict) -> dict:
    core = case["input"]["core_view"]
    angles = ["从头讲起", "从日常讲起", "从选择讲起", "从客人讲起", "从坚持讲起"]
    topics = []
    for angle in angles:
        topics.append({
            "title": "%s：%s" % (core, angle),
            "reason": "这个角度能讲清%s，贴合素材。" % core,
        })
    return {"topics": topics}


def _moments(case: dict) -> dict:
    core = case["input"]["core_view"]
    text = ("今天想聊聊%s。这句话，是这几年做下来体会深的一句。"
            "店里每天的事看着小，认真做下来，自有它的分量。"
            "如果你也在做类似的事，欢迎来店里坐坐，慢慢聊。" % core)
    return {"text": text}


def _xiaohongshu(case: dict) -> dict:
    core = case["input"]["core_view"]
    material = case["input"]["material"]
    title = core[:20]
    body = ("聊聊%s这件事。%s\n\n"
            "做这件事的体会是：日常的坚持，比一时的热闹实在。\n"
            "把每一步做稳，客人自然能感受到。\n\n"
            "如果你也在做类似的事，可以从一件小事开始，"
            "先做一周，再看要不要继续。\n"
            "欢迎留言聊聊你的做法。" % (core, material))
    return {"title": title, "body": body}


def _video(case: dict) -> dict:
    core = case["input"]["core_view"]
    material = case["input"]["material"]
    parts = [
        "[分镜：创始人面对镜头]大家好，今天只聊一句话：%s。[停顿]" % core,
        "[分镜：店内日常画面]%s" % material,
        "[分镜：创始人继续讲述]这句话不是想出来的，是每天做事做出来的。"
        "看着小，坚持下来，分量就不一样了。[停顿]",
        "[分镜：工作台特写]如果你也在做类似的事，不用一次做到位，"
        "先从一件小事开始，做一周，再决定要不要继续。",
        "[分镜：创始人面对镜头]关注我，下期聊聊这件事里容易被忽略的一步，"
        "也欢迎在评论区说说你的做法。",
    ]
    text = "".join(parts)
    # 补足到 240 至 260 字之间：用自然的承接句逐句追加。
    fillers = [
        "这一步做稳了，后面的事才好往下走。",
        "每天多花一点心思，客人是能感受到的。",
        "把节奏放慢，反而看得更清楚。",
    ]
    i = 0
    while _count(text) < 240 and i < len(fillers):
        text += fillers[i]
        i += 1
    assert 200 <= _count(text) <= 300, "mock 口播脚本字数 %d 不在合格带" % _count(text)
    return {"text": text}


def main() -> int:
    case = json.load(sys.stdin)
    cat = case["category"]
    if cat == "topic":
        out = _topic(case)
    elif cat == "moments":
        out = _moments(case)
    elif cat == "xiaohongshu":
        out = _xiaohongshu(case)
    elif cat == "video":
        out = _video(case)
    else:
        raise SystemExit("未知类别：%s" % cat)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
