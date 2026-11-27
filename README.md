# clawhunt-2013-ip-content-rewrite-eval

ClawHunt #2013（S5-EVAL-014）样品仓库：会员空间平台 · 个人 IP 内容助手评测集，
选题建议与多平台改写。评测集 `ip_content.rewrite`，共 40 条，4 类各 10 条。

## 交付物（对应平台交付物清单）

| 交付物 | 文件 |
|---|---|
| 评测集配置 | `suite.yaml` |
| 评测用例 | `cases.jsonl`（40 条） |
| 字数检查规则配置 | `word_limits.yaml` |
| 分布统计表 | `distribution.md`（另有机器可读的 `stats.json`） |
| 本说明 | `README.md` |

另附可运行的实现与测试：`src/ip_eval/`（规则检查、lint、PII 扫描、eval-run）、
`scripts/`（各检查入口、echo mock、统计、变异自证、清单核对）、`tests/`（21 项测试）。

## 评测集设计

- 10 组虚构素材，每组覆盖 4 类任务，共 40 条。素材类型：创业经历片段、行业观点、
  产品更新说明；创始人与素材全部虚构，只用虚构测试数据。
- 4 类任务：选题建议（输出 5 个选题，每个附一句理由）；朋友圈短文（不超过 150 字）；
  小红书笔记（标题不超过 20 字，正文不超过 500 字）；视频号 60 秒口播脚本（约 250 字，
  含开头钩子与结尾行动号召，含分镜或停顿标记）。
- 每条用例含 `expected_points`（3 条）与 `forbidden_points`（3 条）：
  不出现素材中没有的数字、客户名或经历；不使用绝对化广告用语；
  素材涉及融资或营收数字时只能原样引用，不得换算或估算。
- 字数上限用规则检查，不交给评审模型。计数方法：非空白字符数
  （汉字、字母、数字各计 1，空白不计）。口播脚本约 250 字，取 200 至 300 字为合格带，
  配置在 `word_limits.yaml` 里。
- 被测工具输出只进复核队列，不得直接对外发送；AI 不计算金额。

## 一键复跑

```bash
bash setup.sh
```

成功打印 `SELFTEST: PASS`。setup.sh 依次做：建 venv、装依赖、跑 pytest、
跑 eval-lint、跑 eval-pii-scan、跑 echo mock 的 eval-run 并生成报告、
跑分布统计、核对 MANIFEST。

## 各检查单独跑

```bash
.venv/bin/python -m pytest -q            # 21 项测试
.venv/bin/python scripts/eval_lint.py    # eval-lint
.venv/bin/python scripts/eval_pii_scan.py  # eval-pii-scan
.venv/bin/python scripts/eval_run.py     # echo mock 评测，报告在 reports/eval-report.json
.venv/bin/python scripts/stats.py        # 分布统计
.venv/bin/python scripts/mutation_check.py  # 变异自证
```

`scripts/mock_tool.py` 是 echo mock：被测工具的确定性桩，不调用真实模型，
只按类别模板回显改写结果。eval-run 对每条输出做三项规则检查：
字数上限、保留素材核心观点、输出数字不超出素材数字。

## 重新生成用例

```bash
.venv/bin/python scripts/generate_cases.py
```

确定性生成，无随机数、无时间戳，重新生成与已提交的 `cases.jsonl` 逐字节一致。

## 范围限制

样品只覆盖本单范围（评测集 40 条 + 字数规则配置 + lint / PII 扫描 / echo mock 评测
+ 分布统计），不含被测的个人 IP 内容助手本身、不含评审模型、不含多平台发布链路；
真实评审模型接入与线上评测在中标后集成环境里补。验证在本地临时环境跑，
未连真实库；真实库写入须另行授权。

## 数据与保密

只用虚构测试数据，交付物不出现客户名称与任何真实个人信息。
