#!/usr/bin/env python3
"""纯标准库验收测试运行器（P0-8），无 pytest 也能跑。

用法（仓库根目录）：
    python3 tests/run_tests.py            # 全部验收测试
    python3 tests/run_tests.py seed       # 只跑文件名含 seed 的测试模块

有 pytest 时等价命令：python3 -m pytest tests/ -q
退出码：全部通过（含如实 skip）为 0，有失败为 1。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
for _path in (str(REPO_ROOT), str(REPO_ROOT / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)


def main(argv: list[str]) -> int:
    pattern = f"test_*{argv[0]}*.py" if argv else "test_*.py"
    suite = unittest.TestLoader().discover(
        start_dir=str(REPO_ROOT / "tests"),
        pattern=pattern,
        top_level_dir=str(REPO_ROOT),
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(
        f"\n汇总：ran={result.testsRun} "
        f"passed={result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped)} "
        f"skipped={len(result.skipped)} "
        f"failed={len(result.failures)} errors={len(result.errors)}"
    )
    for test, reason in result.skipped:
        print(f"  SKIP {test}: {reason}")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
