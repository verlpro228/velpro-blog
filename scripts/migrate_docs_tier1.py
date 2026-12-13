"""第一档功能：为 docs 表补齐 category / pinned / update_time 三个字段。

可重复执行：已存在的列会跳过。首次执行时用 create_time 回填 update_time。

用法：
  python scripts/migrate_docs_tier1.py
连接串从环境变量 DATABASE_URL 或项目根目录 .env 读取（与后端共用一套配置）。
"""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import text

from backend.app.core.database import SessionLocal

# 列名 -> 建列语句（AFTER 仅影响可读性，不影响功能）
COLUMNS = {
    "update_time": "VARCHAR(10) NOT NULL DEFAULT '' AFTER create_time",
    "category": "VARCHAR(64) NOT NULL DEFAULT '' AFTER tags",
    "pinned": "TINYINT(1) NOT NULL DEFAULT 0 AFTER status",
}


def main() -> None:
    db = SessionLocal()
    try:
        existing = {
            row[0]
            for row in db.execute(
                text(
                    "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'docs'"
                )
            ).all()
        }

        added = []
        for name, definition in COLUMNS.items():
            if name in existing:
                continue
            db.execute(text(f"ALTER TABLE docs ADD COLUMN {name} {definition}"))
            added.append(name)

        # 新增字段回填：最后更新时间默认等于创建时间
        updated = db.execute(
            text("UPDATE docs SET update_time = create_time WHERE update_time = '' OR update_time IS NULL")
        ).rowcount

        db.commit()
    finally:
        db.close()

    print(f"完成：新增列 {added or '无'}，回填 update_time {updated} 行")


if __name__ == "__main__":
    main()
