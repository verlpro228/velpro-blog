"""路由层统一依赖出口：数据库会话、当前登录用户、当前访客标识。

路由里统一 `from ..core.deps import get_current_user, get_db, get_visitor_id`，
避免同一件事在不同模块各写一遍依赖来源。
"""

import re

from fastapi import Header, HTTPException

from .database import get_db
from .security import get_current_user

# 前端生成的 UUID v4 / 兜底随机串都在这个字符集内；长度上限与库字段一致
VISITOR_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def get_visitor_id(x_visitor_id: str | None = Header(default=None, alias="X-Visitor-Id")) -> str:
    """取匿名访客标识（前端首次访问生成并持久化，随每个请求带上）。

    缺失或格式非法直接 400：没有稳定标识就无法把记录归属到人，
    与其写入一堆无法再被读回的孤儿数据，不如让前端重新生成。
    """
    candidate = (x_visitor_id or "").strip()
    if not VISITOR_ID_PATTERN.fullmatch(candidate):
        raise HTTPException(status_code=400, detail="缺少有效的访客标识")
    return candidate


__all__ = ["get_current_user", "get_db", "get_visitor_id"]
