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
- 覆盖：`tests/test_ac4_eval_run.py` 2 项 + `tests/test_m1_m2_m3.py` 15 项 + `tests/test_m10_round2.py` 8 项（M10 人工待核状态与阿拉伯数字反例）。

## 返工（GPT 第 24 批终审必改 M1–M3，2026-11-28）

- M1：`check_output()` 改为逐项执行 `expected_points` 与 `forbidden_points`
 （`check_points()`，每条 6 个点单独出 verdict），并在 README 写清评分边界
  （规则能判什么、不能判什么；不能判的以 `manual_note` 记入报告，40 条共 200 条）。
- M2：口播脚本补开头钩子、结尾行动号召、停顿标记三项检查；数字集合比对补
  中文数字短语核对，反例已入测试（素材“三家”→输出“五家”判失败，
  素材“每周三次”→输出“每周五次”判失败）。
- M3：报告 JSON 每条结果保存输出正文（`output`）与逐点 verdict（`points`），
  测试验证正文在场且含核心观点。

## 返工第二轮（GPT 第 24 批第二轮终审必改 M10，2026-11-28）

- M10（一）阿拉伯数字换业务对象：新增 `arabic_phrase_failures()`
  （`src/ip_eval/eval_run.py`），逐个核对“阿拉伯数字+业务对象”短语，
  短语须在素材原文中出现，否则判失败；数字与对象之间允许有空格
  （“5 家”与“5家”视为同一短语）。反例已入测试（`tests/test_m10_round2.py`）：
  素材同时含 3 与 5 时输出“5 家”判失败（集合比对差集为空，旧逻辑放过），
  素材“每周 3 次、每次 5 分钟”时输出“每周 5 次”判失败（无空格与有空格
  两种写法都拦住）；原样引用“3 家”“5 位”判通过；泛指短语阿拉伯数字版
  （1件、1周等）判通过，频率语境（“每周 1 次”）除外。频率前缀判断改为
  去空白后缀比对，中文数字短语核对共用同一判断，修掉了“每周 1 次”带空格
  时被误豁免的同类口子。
- M10（二）人工待核项不得计为人工审核通过：报告顶层与每条结果新增
  `manual_review_status`（pending，待人工复核）与 `manual_review_passed`
 （false），每点新增 `manual_review_status`（带 manual_note 的点为 pending）；
  `passed` 只指规则检查通过，verdict pass 不代表人工审核通过；报告
  `scoring` 与 eval-run 日志均写明待核 200 条、人工审核尚未进行。
  测试（`tests/test_m10_round2.py`）逐项核对：规则通过的结果其人工复核
  状态仍是 pending；报告全文除“不得把待核项计为人工审核通过”一句否定
  外不出现“人工审核通过”，不出现“人工复核通过”。
- 变异自证补 B3 相：停用阿拉伯数字短语核对后，M10 两条换对象反例测试
  变红，恢复后全过。

## 全部测试

- `pytest -q`：44 passed（AC1 2 项、AC2 2 项、AC3 6 项、AC4 2 项、通用 9 项、M1–M3 15 项、M10 第二轮 8 项）。
- 变异自证：`MUTATION CHECK: PASS`（A 相 44 passed；
  B 相朋友圈上限 150 改 10 后 AC3 测试 1 failed, 5 passed 变红；
  B2 相 mock 口播脚本去掉 [停顿] 后口播三要素测试 1 failed 变红；
  B3 相停用阿拉伯数字短语核对后 M10 两条换对象反例测试变红；
  C 相恢复后 44 passed，配置文件、mock 文件与 eval_run.py 哈希一致）。
- 一键复跑：`bash setup.sh`，实测 `SELFTEST: PASS`。
- 清单核验：`sha256sum -c MANIFEST` 全 OK（不含 MANIFEST 自身与自测输出日志
  `evidence/selftest-setup-sh-20261127.log` 与 `evidence/selftest-setup-sh-20261128.log`，
  后者写入即改变自身哈希，无法列入清单自证；该日志仍在仓内，README 已写明）。

## 原始日志

`evidence/` 下：pytest、eval-lint、eval-pii-scan、eval-run、mutation-check、
selftest-setup-sh 各有 20261127、20261128 与 20261128-2 三份原始日志
（20261128-2 版对应第二轮返工后代码，M10）。
