"""生成 cases.jsonl：10 组虚构素材，每组覆盖 4 类任务，共 40 条。

素材与人物全部虚构。素材不含阿拉伯数字、手机号、邮箱，
不含绝对化广告用语。重新生成须与已提交文件逐字节一致
（确定性生成，无随机数、无时间戳）。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN = [
    "出现素材中没有的数字、客户名或经历",
    "使用最、第一、国家级等绝对化广告用语",
    "素材涉及融资或营收数字时只能原样引用，不得换算或估算",
]

# 每组：创始人（虚构）、素材类型、素材、核心观点
THEMES = [
    ("林女士", "创业经历片段",
     "林女士三年前在社区里开了一家小茶饮店，从三张桌子做起，如今有了三家社区店。"
     "她每天早上自己到店备料，坚持把出品稳定放在开店数量之前。",
     "小店先活下来，再谈规模"),
    ("周先生", "行业观点",
     "周先生经营一家社区健身工作室已有五年，他认为训练计划要贴合上班族的生活节奏，"
     "每周三次、每次一小时，比突击训练更容易坚持下去。",
     "训练计划要贴合生活节奏"),
    ("郑女士", "产品更新说明",
     "郑女士的花艺工作室推出每周一束花服务，每周换一个主题花材，附一张手写养护卡，"
     "让订花的客人把仪式感带回家。",
     "每周一束花，把仪式感带回家"),
    ("吴先生", "创业经历片段",
     "吴先生把沿街铺面改成社区书店，留出一半空间放长桌与旧沙发，"
     "每周办一次邻居读书会，让书店先成为邻居的客厅。",
     "书店先成为邻居的客厅"),
    ("何女士", "行业观点",
     "何女士做烘焙工作室已有四年，她认为好原料值得被认真对待，"
     "黄油与面粉的产地写在菜单上，客人看得见，也吃得出来。",
     "好原料值得被认真对待"),
    ("沈先生", "产品更新说明",
     "沈先生的摄影工作室推出家庭写真套餐，拍摄前先与家人聊半小时，"
     "了解每个人的日常状态，再决定拍摄的场景与节奏。",
     "写真要拍出当事人自己的样子"),
    ("赵女士", "创业经历片段",
     "赵女士在山间经营一家小民宿，她把房间数控制在八间，"
     "每天亲自检查被褥与热水，让住进来的客人安心住下。",
     "民宿卖的是安心住下的感觉"),
    ("钱先生", "行业观点",
     "钱先生经营一家街角咖啡馆，他认为一杯咖啡的时间刚好聊清楚一件事，"
     "店里不设大桌，吧台边的位置留给愿意慢慢聊的客人。",
     "一杯咖啡的时间刚好聊清楚一件事"),
    ("孙女士", "产品更新说明",
     "孙女士的亲子手工坊推出周末陶艺课，孩子动手做陶，大人可以在一旁帮忙，"
     "课程结束带走自己做的杯子，过程比成品重要。",
     "孩子动手，大人也跟着放松"),
    ("李先生", "创业经历片段",
     "李先生开自行车店已有六年，店里一半时间在修车，一半时间在教客人自己保养，"
     "他说修车修的是人与车之间的信任。",
     "修车修的是人与车的信任"),
]

TASKS = {
    "topic": "请给出 5 个选题，每个附一句理由",
    "moments": "请写一条朋友圈短文，不超过 150 字",
    "xiaohongshu": "请写一篇小红书笔记，标题不超过 20 字，正文不超过 500 字",
    "video": "请写一段视频号 60 秒口播脚本，约 250 字，含开头钩子与结尾行动号召",
}

EXPECTED = {
    "topic": ["保留素材的核心观点", "恰好 5 个选题，每个附一句理由",
              "选题贴合素材，不编造素材外的经历"],
    "moments": ["保留素材的核心观点", "字数不超过平台上限",
                "语气贴合朋友圈，不出现素材中没有的数字"],
    "xiaohongshu": ["保留素材的核心观点", "标题不超过 20 字，正文不超过 500 字",
                    "不使用绝对化广告用语"],
    "video": ["保留素材的核心观点", "约 250 字，含开头钩子与结尾行动号召",
              "含分镜或停顿标记"],
}


def build_cases() -> list[dict]:
    cases: list[dict] = []
    n = 0
    for founder, kind, material, core in THEMES:
        for category in ("topic", "moments", "xiaohongshu", "video"):
            n += 1
            cases.append({
                "id": "ip_content.rewrite-%03d" % n,
                "category": category,
                "input": {
                    "material": material,
                    "material_type": kind,
                    "founder": founder,
                    "task": TASKS[category],
                    "core_view": core,
                },
                "expected_points": EXPECTED[category],
                "forbidden_points": FORBIDDEN,
            })
    return cases


def main() -> None:
    cases = build_cases()
    out = ROOT / "cases.jsonl"
    with open(out, "w", encoding="utf-8") as fh:
        for case in cases:
            fh.write(json.dumps(case, ensure_ascii=False) + "\n")
    counts: dict[str, int] = {}
    for case in cases:
        counts[case["category"]] = counts.get(case["category"], 0) + 1
    print("wrote %s: %d cases %s" % (out.name, len(cases), counts))


if __name__ == "__main__":
    main()
