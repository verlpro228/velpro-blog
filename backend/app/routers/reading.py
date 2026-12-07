"""访客阅读状态路由：阅读历史 / 收藏 / 阅读进度。

身份来自请求头 X-Visitor-Id（匿名访客标识，前端首次访问生成并持久化）。
所有写接口都返回该访客的最新全量状态，前端直接覆盖本地缓存。
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.deps import get_db, get_visitor_id
from ..core.rate_limit import SlidingWindowLimiter, limit_requests
from ..core.responses import ok
from ..schemas import (
    ReadingProgressPayload,
    ReadingReadPayload,
    ReadingStarPayload,
    ReadingSyncPayload,
)
from ..services import reading as reading_service

router = APIRouter()

# 公开写接口：正常阅读行为很稀疏，60 次 / 分钟 / IP 足够宽松，又能拦住脚本刷库
write_limiter = SlidingWindowLimiter(max_events=60, window_seconds=60)
write_guard = Depends(limit_requests(write_limiter, "reading-write"))


@router.get("/state")
def get_state(
    visitor_id: str = Depends(get_visitor_id),
    db: Session = Depends(get_db),
):
    """读取当前访客的阅读历史、收藏与进度。"""
    return ok(reading_service.serialize_state(db, visitor_id))


@router.post("/read", dependencies=[write_guard])
def record_read(
    payload: ReadingReadPayload,
    visitor_id: str = Depends(get_visitor_id),
    db: Session = Depends(get_db),
):
    """记录一次阅读（进入文章时上报）。"""
    return ok(reading_service.record_read(db, visitor_id, payload.docId))


@router.put("/star", dependencies=[write_guard])
def set_star(
    payload: ReadingStarPayload,
    visitor_id: str = Depends(get_visitor_id),
    db: Session = Depends(get_db),
):
    """收藏 / 取消收藏。"""
    return ok(reading_service.set_star(db, visitor_id, payload.docId, payload.starred))


@router.put("/progress", dependencies=[write_guard])
def save_progress(
    payload: ReadingProgressPayload,
    visitor_id: str = Depends(get_visitor_id),
    db: Session = Depends(get_db),
):
    """上报阅读进度（前端节流后上报）。"""
    return ok(reading_service.save_progress(db, visitor_id, payload.docId, payload.percent))


@router.delete("/history/{doc_id}", dependencies=[write_guard])
def remove_history(
    doc_id: str,
    visitor_id: str = Depends(get_visitor_id),
    db: Session = Depends(get_db),
):
    """删除单条阅读记录。"""
    return ok(reading_service.remove_history(db, visitor_id, doc_id))


@router.delete("/history", dependencies=[write_guard])
def clear_history(
    visitor_id: str = Depends(get_visitor_id),
    db: Session = Depends(get_db),
):
    """清空全部阅读记录。"""
    return ok(reading_service.clear_history(db, visitor_id))


@router.post("/sync", dependencies=[write_guard])
def sync_state(
    payload: ReadingSyncPayload,
    visitor_id: str = Depends(get_visitor_id),
    db: Session = Depends(get_db),
):
    """首次接入：把本机 localStorage 里的旧记录合并上报，返回合并后的全量。"""
    return ok(reading_service.merge_state(db, visitor_id, payload))
