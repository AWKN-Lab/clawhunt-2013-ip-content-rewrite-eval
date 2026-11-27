"""AC3：字数上限规则对 6 个超长、未超长样例判断正确。

样例（计数方法：非空白字符数）：
1. 朋友圈 151 字：超长，应判失败
2. 朋友圈 150 字：未超长，应判通过
3. 小红书标题 21 字：超长，应判失败
4. 小红书标题 20 字：未超长，应判通过
5. 口播脚本 301 字：超长，应判失败
6. 口播脚本 250 字：未超长，应判通过
"""

import pytest

from ip_eval import limits

CASES = [
    ("moments", "啊" * 151, True, False),
    ("moments", "啊" * 150, True, True),
    ("xiaohongshu_title", "啊" * 21, True, False),
    ("xiaohongshu_title", "啊" * 20, True, True),
    ("video", "啊" * 301, True, False),
    ("video", "啊" * 250, True, True),
]


def _check(kind: str, text: str) -> bool:
    if kind == "moments":
        return limits.check_moments(text)[0]
    if kind == "xiaohongshu_title":
        return limits.check_xiaohongshu(text, "啊")[0]
    return limits.check_video(text)[0]


@pytest.mark.parametrize("kind,text,overlong,expected", CASES)
def test_limit_samples(kind, text, overlong, expected):
    assert _check(kind, text) == expected
