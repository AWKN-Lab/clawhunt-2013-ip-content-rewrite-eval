"""变异自证：证明字数规则与口播检查测试真能抓住实现错误。

A 相：原样跑 pytest，须全过。
B 相：把 word_limits.yaml 里朋友圈上限 150 改成 10（150 字样例不再通过），
    只跑 AC3 测试，须变红。
B2 相：把 mock_tool.py 里口播脚本的停顿标记 [停顿] 全部去掉，
    只跑口播三要素测试，须变红（证明停顿检查不是摆设）。
B3 相：把 eval_run.py 里阿拉伯数字短语核对的调用结果置空
    （arabic_phrase = []），只跑 M10 两条换对象反例测试，须变红
    （证明“3 家”→“5 家”、“每周 3 次”→“每周 5 次”这两条反例
    是短语核对拦住的，不是集合比对顺带拦住的）。
C 相：恢复原文件（哈希须与 A 相一致），全量 pytest 须全过。

用法：python scripts/mutation_check.py
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "word_limits.yaml"
MOCK_TARGET = ROOT / "scripts" / "mock_tool.py"
EVAL_RUN_TARGET = ROOT / "src" / "ip_eval" / "eval_run.py"
VENV_PY = ROOT / ".venv" / "bin" / "python"


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=600)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    python = str(VENV_PY) if VENV_PY.exists() else sys.executable
    before = sha(TARGET)
    print("A 相：原样 pytest")
    a = run([python, "-m", "pytest", "-q"])
    print(a.stdout[-2000:])
    if a.returncode != 0:
        print("A 相失败，停止")
        return 1
    print("A 相通过")

    print("B 相：朋友圈上限 150 -> 10，只跑 AC3")
    text = TARGET.read_text(encoding="utf-8")
    assert "max_chars: 150" in text
    TARGET.write_text(text.replace("max_chars: 150", "max_chars: 10"), encoding="utf-8")
    b = run([python, "-m", "pytest", "-q", "tests/test_ac3_limits.py"])
    print(b.stdout[-2000:])
    TARGET.write_text(text, encoding="utf-8")
    assert sha(TARGET) == before, "C 相恢复后哈希不一致"
    if b.returncode == 0:
        print("B 相未变红：测试抓不住该变异，失败")
        return 1
    print("B 相变红（符合预期）")

    print("B2 相：mock 口播脚本去掉 [停顿]，只跑口播三要素测试")
    mock_text = MOCK_TARGET.read_text(encoding="utf-8")
    assert "[停顿]" in mock_text
    mock_before = sha(MOCK_TARGET)
    MOCK_TARGET.write_text(mock_text.replace("[停顿]", ""), encoding="utf-8")
    b2 = run([python, "-m", "pytest", "-q",
              "tests/test_m1_m2_m3.py::test_mock_video_passes_hook_cta_pause"])
    print(b2.stdout[-2000:])
    MOCK_TARGET.write_text(mock_text, encoding="utf-8")
    assert sha(MOCK_TARGET) == mock_before, "B2 相恢复后 mock 哈希不一致"
    if b2.returncode == 0:
        print("B2 相未变红：测试抓不住停顿标记缺失，失败")
        return 1
    print("B2 相变红（符合预期）")

    print("B3 相：停用阿拉伯数字短语核对，只跑 M10 两条换对象反例测试")
    eval_text = EVAL_RUN_TARGET.read_text(encoding="utf-8")
    assert "    arabic_phrase = arabic_phrase_failures(material, flat)" in eval_text
    eval_before = sha(EVAL_RUN_TARGET)
    EVAL_RUN_TARGET.write_text(
        eval_text.replace(
            "    arabic_phrase = arabic_phrase_failures(material, flat)",
            "    arabic_phrase = []  # B3 变异：停用阿拉伯数字短语核对"),
        encoding="utf-8")
    b3 = run([python, "-m", "pytest", "-q",
              "tests/test_m10_round2.py::test_arabic_digit_swapped_object_fails",
              "tests/test_m10_round2.py::test_arabic_frequency_swapped_fails"])
    print(b3.stdout[-2000:])
    EVAL_RUN_TARGET.write_text(eval_text, encoding="utf-8")
    assert sha(EVAL_RUN_TARGET) == eval_before, "B3 相恢复后 eval_run.py 哈希不一致"
    if b3.returncode == 0:
        print("B3 相未变红：测试抓不住阿拉伯数字短语核对缺失，失败")
        return 1
    print("B3 相变红（符合预期）")

    print("C 相：恢复后全量 pytest")
    c = run([python, "-m", "pytest", "-q"])
    print(c.stdout[-2000:])
    if c.returncode != 0:
        print("C 相失败")
        return 1
    print("MUTATION CHECK: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
