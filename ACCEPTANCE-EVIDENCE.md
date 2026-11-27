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
- echo mock 输出字数实测范围（40 条全量）：朋友圈短文 80 至 85 字；
  小红书标题 10 至 15 字、正文 152 至 167 字；口播脚本 252 至 267 字。
  口播脚本含开头钩子、结尾行动号召、分镜与停顿标记。
- 覆盖：`tests/test_ac4_eval_run.py` 2 项。

## 全部测试

- `pytest -q`：21 passed in 2.41s（AC1 2 项、AC2 2 项、AC3 6 项、AC4 2 项、通用 9 项）。
- 变异自证：`MUTATION CHECK: PASS`（A 相 21 passed；
  B 相朋友圈上限 150 改 10 后 AC3 测试 1 failed, 5 passed 变红；
  C 相恢复后 21 passed，配置文件哈希一致）。
- 一键复跑：`bash setup.sh`，实测 `SELFTEST: PASS`。
- 清单核验：`sha256sum -c MANIFEST` 全 OK（不含 MANIFEST 自身与自测输出日志
  `evidence/selftest-setup-sh-20261127.log`，后者写入即改变自身哈希，无法列入清单自证；
  该日志仍在仓内，README 已写明）。

## 原始日志

`evidence/` 下：pytest、eval-lint、eval-pii-scan、eval-run、mutation-check、
selftest-setup-sh 各一份原始日志。
