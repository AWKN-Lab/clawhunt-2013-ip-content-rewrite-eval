# 验收证据（ClawHunt #2013，S5-EVAL-014）

评测集 `ip_content.rewrite`，共 40 条，4 类各 10 条。
实测环境：Python 3.12.3，PyYAML 6.0.2，pytest 8.3.4，本地临时环境，未连真实库。

## AC1：cases.jsonl 恰有 40 条，4 类各 10 条（统计脚本输出）

- `python scripts/stats.py` 输出：`distribution: total=40 {'topic': 10, 'moments': 10, 'xiaohongshu': 10, 'video': 10}`
- 分布统计表见 `distribution.md`（4 类各 25.0%）。
- 覆盖：`tests/test_ac1_count.py` 2 项。

## AC2：eval-lint 与 eval-pii-scan 均通过

- `python scripts/eval_lint.py` 输出：`eval-lint: PASS (40 cases, 4 categories x 10)`
- `python scripts/eval_pii_scan.py` 输出：`eval-pii-scan: PASS (cases.jsonl, suite.yaml, word_limits.yaml 均无命中)`
- 覆盖：`tests/test_ac2_lint_pii.py` 2 项。

## AC3：字数上限规则对 6 个超长、未超长样例判断正确（单元测试通过）

6 个样例（计数方法：非空白字符数）：朋友圈 151 字判失败、朋友圈 150 字判通过、
小红书标题 21 字判失败、小红书标题 20 字判通过、口播脚本 301 字判失败、
口播脚本 250 字判通过。覆盖：`tests/test_ac3_limits.py` 6 项（参数化）。

## AC4：用 echo mock 跑通 eval-run 并生成报告

- `python scripts/eval_run.py` 输出：`eval-run: 40/40 passed`，
  4 类各 `10/10 passed`，报告在 `reports/eval-report.json`。
  40/40 是 echo mock 下的规则检查通过率，不是真实模型准确率。
- echo mock 输出字数实测范围（40 条全量）：朋友圈短文 80 至 85 字；
  小红书标题 10 至 15 字、正文 152 至 167 字；口播脚本 252 至 267 字。
  口播脚本含开头钩子、结尾行动号召、分镜与停顿标记（三项均经规则检查，
  见 M2 测试）。
- 报告每条结果保存输出正文（`output`）与逐点 verdict（`points`，每条 6 个点），
  可直接逐条复核核心观点，无须重跑 mock（见 M3 测试）。
- 覆盖：`tests/test_ac4_eval_run.py` 2 项 + `tests/test_m1_m2_m3.py` 15 项。

## 返工（GPT 第 24 批终审必改 M1–M3，2026-11-28）

- M1：`check_output()` 改为逐项执行 `expected_points` 与 `forbidden_points`
 （`check_points()`，每条 6 个点单独出 verdict），并在 README 写清评分边界
  （规则能判什么、不能判什么；不能判的以 `manual_note` 记入报告，40 条共 200 条）。
- M2：口播脚本补开头钩子、结尾行动号召、停顿标记三项检查；数字集合比对补
  中文数字短语核对，反例已入测试（素材“三家”→输出“五家”判失败，
  素材“每周三次”→输出“每周五次”判失败）。
- M3：报告 JSON 每条结果保存输出正文（`output`）与逐点 verdict（`points`），
  测试验证正文在场且含核心观点。

## 全部测试

- `pytest -q`：36 passed in 12.43s（AC1 2 项、AC2 2 项、AC3 6 项、AC4 2 项、通用 9 项、M1–M3 15 项）。
- 变异自证：`MUTATION CHECK: PASS`（A 相 36 passed；
  B 相朋友圈上限 150 改 10 后 AC3 测试 1 failed, 5 passed 变红；
  B2 相 mock 口播脚本去掉 [停顿] 后口播三要素测试 1 failed 变红；
  C 相恢复后 36 passed，配置文件与 mock 文件哈希一致）。
- 一键复跑：`bash setup.sh`，实测 `SELFTEST: PASS`。
- 清单核验：`sha256sum -c MANIFEST` 全 OK（不含 MANIFEST 自身与自测输出日志
  `evidence/selftest-setup-sh-20261127.log` 与 `evidence/selftest-setup-sh-20261128.log`，
  后者写入即改变自身哈希，无法列入清单自证；该日志仍在仓内，README 已写明）。

## 原始日志

`evidence/` 下：pytest、eval-lint、eval-pii-scan、eval-run、mutation-check、
selftest-setup-sh 各有 20261127 与 20261128 两份原始日志（20261128 版对应返工后代码）。
