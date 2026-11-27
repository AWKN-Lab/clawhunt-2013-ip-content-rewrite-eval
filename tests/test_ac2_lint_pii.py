"""AC2：eval-lint 与 eval-pii-scan 均通过。"""

from ip_eval.lint import lint
from ip_eval.pii_scan import scan


def test_eval_lint_passes():
    assert lint() == []


def test_eval_pii_scan_passes():
    assert scan() == []
