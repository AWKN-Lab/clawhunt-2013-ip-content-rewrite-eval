#!/usr/bin/env bash
# 一键复跑：建 venv、装依赖、跑全部测试、跑 lint 与 PII 扫描、
# 跑 echo mock 评测并生成报告、核对 MANIFEST。
# 成功打印 SELFTEST: PASS。
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install -q -r requirements.txt

echo "=== pytest ==="
.venv/bin/python -m pytest -q

echo "=== eval-lint ==="
.venv/bin/python scripts/eval_lint.py

echo "=== eval-pii-scan ==="
.venv/bin/python scripts/eval_pii_scan.py

echo "=== eval-run (echo mock) ==="
.venv/bin/python scripts/eval_run.py

echo "=== stats ==="
.venv/bin/python scripts/stats.py

echo "=== MANIFEST ==="
sha256sum -c MANIFEST

echo "SELFTEST: PASS"
