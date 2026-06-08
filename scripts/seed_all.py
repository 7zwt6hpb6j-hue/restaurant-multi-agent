"""一键填充数据库与知识库。用法: python scripts/seed_all.py"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db.seed import seed_all  # noqa: E402


if __name__ == "__main__":
    print("正在填充演示数据...")
    result = seed_all(force=True)
    print("完成！")
    print(result)
