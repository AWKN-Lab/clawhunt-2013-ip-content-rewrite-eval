"""核对 MANIFEST：清单内每个文件逐字节核对哈希。"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    manifest = ROOT / "MANIFEST"
    if not manifest.exists():
        print("缺少 MANIFEST")
        return 1
    bad = 0
    n = 0
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split(None, 1)
        path = ROOT / rel
        if not path.exists():
            print("FAIL: 缺少 %s" % rel)
            bad += 1
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        n += 1
        if actual != digest:
            print("FAIL: 哈希不符 %s" % rel)
            bad += 1
    print("MANIFEST: %d files checked, %d bad" % (n, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
