"""pytest 入口：把仓库根与 backend/ 加入 sys.path，使 `app.*` 可导入。

无 pytest 时用 tests/run_tests.py（纯标准库 unittest 运行器），
它做同样的路径处理，测试内容完全一致。
"""

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
for _path in (str(_REPO_ROOT), str(_REPO_ROOT / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)
