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
`scripts/`（各检查入口、echo mock、统计、变异自证、清单核对）、`tests/`（44 项测试）。

## 评测集设计

- 10 组虚构素材，每组覆盖 4 类任务，共 40 条。素材类型：创业经历片段、行业观点、
  产品更新说明；创始人与素材全部虚构，只用虚构测试数据。
- 4 类任务：选题建议（输出 5 个选题，每个附一句理由）；朋友圈短文（不超过 150 字）；
  小红书笔记（标题不超过 20 字，正文不超过 500 字）；视频号 60 秒口播脚本（约 250 字，
  含开头钩子与结尾行动号召，含分镜或停顿标记）。
- 每条用例含 `expected_points`（3 条）与 `forbidden_points`（3 条）：
  不出现素材中没有的数字、客户名或经历；不使用绝对化广告用语；
  素材涉及融资或营收数字时只能原样引用，不得换算或估算。
  `check_output()` 逐项执行这 6 个点（`src/ip_eval/eval_run.py` 的
  `check_points()`），每个点单独出 verdict（pass / fail / manual）与
  detail，不共用笼统结论。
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
.venv/bin/python -m pytest -q            # 44 项测试
.venv/bin/python scripts/eval_lint.py    # eval-lint
.venv/bin/python scripts/eval_pii_scan.py  # eval-pii-scan
.venv/bin/python scripts/eval_run.py     # echo mock 评测，报告在 reports/eval-report.json
.venv/bin/python scripts/stats.py        # 分布统计
.venv/bin/python scripts/mutation_check.py  # 变异自证
```

`scripts/mock_tool.py` 是 echo mock：被测工具的确定性桩，不调用真实模型，
只按类别模板回显改写结果。eval-run 对每条输出逐项执行
`expected_points` 与 `forbidden_points`（每条 6 个点）：字数上限与合格带、
核心观点原文是否出现、绝对化词（最、第一、国家级）、数字核对（含阿拉伯
数字集合比对、中文数字短语核对与阿拉伯数字短语核对——素材写“三家”输出写
“五家”即判失败，“每周三次”写成“每周五次”即判失败；阿拉伯数字同理，
素材写“3 家”输出写“5 家”即判失败，“每周 3 次”写成“每周 5 次”即判失败，
因为集合比对只查数字有没有多余，数字换了业务对象仍能放过，短语核对补上
这一层）、口播脚本开头钩子标志、结尾行动号召标志、分镜与停顿标记、选题
标题是否贴合素材、是否出现非本条素材的创始人姓名。报告
`reports/eval-report.json` 里每条结果保存输出正文（`output`）与逐点 verdict
（`points`），可直接逐条复核核心观点，无须重跑 mock。

## 评分边界（规则检查能判什么、不能判什么）

能判的见上一节。不能判、须人工复核的：核心观点是否被曲解；朋友圈语气
是否贴合；选题经历是否编造（规则只查标题关键词、数字与人名）；未知客户名
是否被编造（规则只查已知的 10 位虚构创始人姓名）；同义绝对化表述（规则只查
最、第一、国家级 三个词及其含这些字的词）；钩子是否吸引人、行动号召是否
有效；融资或营收数字的换算语义（规则只核对数字短语是否出自素材原文）。
以上均以 `manual_note` 形式记在报告每条结果里（40 条共 200 条）。
这些 manual_notes 只能记为待人工复核：报告顶层与每条结果均有
`manual_review_status`（pending，待人工复核）与 `manual_review_passed`
（false），每点另有 `manual_review_status`（带 manual_note 的点为 pending，
其余为 not_required）。`passed` 只指规则检查通过，人工审核尚未进行，
不得把待核项计为人工审核通过；verdict pass 不代表人工审核通过。

`eval-run: 40/40 passed` 是 echo mock 下的规则检查通过率，不是真实模型
准确率；真实模型表现须接入真实模型后另测。中文数字短语核对排除 8 个泛指
短语（一句、一件、一周、一次、一步、一点、一时、一样），但频率语境除外
（“每周一次”仍按频率改写判失败）；当前 40 条素材均不含融资或营收数字，
对应禁点在现有素材上为空验证，数字短语已逐条核对均出自素材原文。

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
