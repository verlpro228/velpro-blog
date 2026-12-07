"""访客阅读状态业务逻辑：阅读历史、收藏、阅读进度。

数据源是服务端（`visitor_doc_state`），前端只把本地持久化当作离线缓存。
所有写操作都返回该访客的最新全量状态，前端直接覆盖本地，无需再算差异。
"""

import time

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import Doc, VisitorDocState
from ..schemas import ReadingSyncPayload

# 与前端侧栏一致：每个访客最多保留 20 条阅读历史
HISTORY_LIMIT = 20


def now_ms() -> int:
    """当前毫秒时间戳（与前端 Date.now() 同口径）。"""
    return int(time.time() * 1000)


def _commit(db: Session) -> None:
    """提交写入；同一访客同一文档并发插入撞主键时回滚并明确报错，由前端下次拉取兜底。"""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="阅读状态写入冲突，请重试") from exc


def _ensure_published(db: Session, doc_id: str) -> Doc:
    """只允许对已发布文档记录状态，避免草稿内容通过状态接口被探测。"""
    doc = db.get(Doc, doc_id)
    if doc is None or doc.status != "published":
        raise HTTPException(status_code=404, detail="文档不存在")
    return doc


def _get_or_create(db: Session, visitor_id: str, doc_id: str) -> VisitorDocState:
    row = db.get(VisitorDocState, {"visitor_id": visitor_id, "doc_id": doc_id})
    if row is None:
        row = VisitorDocState(visitor_id=visitor_id, doc_id=doc_id, starred=0)
        db.add(row)
    row.updated_at = now_ms()
    return row


def _drop_if_empty(db: Session, row: VisitorDocState) -> None:
    """三项状态都为空时整行删除，避免留下毫无意义的空记录。"""
    if row.read_at is None and not row.starred and not row.liked and row.progress is None:
        if row in db.new:
            # 刚 add 还没 INSERT：直接移出 session，delete 会报 "not persisted"
            db.expunge(row)
        else:
            db.delete(row)


def _prune_history(db: Session, visitor_id: str) -> None:
    """把阅读历史裁剪到最近 HISTORY_LIMIT 条。"""
    rows = (
        db.query(VisitorDocState)
        .filter(
            VisitorDocState.visitor_id == visitor_id,
            VisitorDocState.read_at.isnot(None),
        )
        .order_by(VisitorDocState.read_at.desc())
        .all()
    )
    for row in rows[HISTORY_LIMIT:]:
        row.read_at = None
        _drop_if_empty(db, row)


def serialize_state(db: Session, visitor_id: str) -> dict:
    """读取该访客的完整状态。

    JOIN docs 过滤：文档被删除或转为草稿后，其历史/收藏不再回给前端，
    这样侧栏永远不会出现点进去 404 的条目。
    """
    rows = (
        db.query(VisitorDocState, Doc.title)
        .join(Doc, Doc.id == VisitorDocState.doc_id)
        .filter(VisitorDocState.visitor_id == visitor_id, Doc.status == "published")
        .all()
    )

    history = sorted(
        (
            {"id": state.doc_id, "title": title, "readAt": state.read_at}
            for state, title in rows
            if state.read_at is not None
        ),
        key=lambda item: item["readAt"],
        reverse=True,
    )[:HISTORY_LIMIT]

    starred = sorted(
        (
            {"id": state.doc_id, "title": title, "starredAt": state.starred_at or 0}
            for state, title in rows
            if state.starred
        ),
        key=lambda item: item["starredAt"],
        reverse=True,
    )

    progress_map = {
        state.doc_id: state.progress for state, _ in rows if state.progress is not None
    }
    liked_ids = [state.doc_id for state, _ in rows if state.liked]

    return {
        "history": history,
        "starred": starred,
        "likedIds": liked_ids,
        "progressMap": progress_map,
    }


def record_read(db: Session, visitor_id: str, doc_id: str) -> dict:
    """记录一次阅读：刷新阅读时间，并把历史裁剪到上限。"""
    _ensure_published(db, doc_id)
    row = _get_or_create(db, visitor_id, doc_id)
    row.read_at = now_ms()
    _prune_history(db, visitor_id)
    _commit(db)
    return serialize_state(db, visitor_id)


def set_star(db: Session, visitor_id: str, doc_id: str, starred: bool) -> dict:
    """收藏 / 取消收藏（收藏与阅读历史互不影响）。"""
    _ensure_published(db, doc_id)
    row = _get_or_create(db, visitor_id, doc_id)
    row.starred = 1 if starred else 0
    row.starred_at = now_ms() if starred else None
    _drop_if_empty(db, row)
    _commit(db)
    return serialize_state(db, visitor_id)


def set_like(db: Session, visitor_id: str, doc_id: str, liked: bool) -> dict:
    """点赞/取消点赞：按访客幂等，重复点赞不会重复累加全局计数。"""
    _ensure_published(db, doc_id)
    doc = db.get(Doc, doc_id)
    row = _get_or_create(db, visitor_id, doc_id)
    was_liked = bool(row.liked)
    # 下面 _drop_if_empty 可能删除该行：删除后再读 row.liked 会触发
    # "Instance is not persisted"，所以先把最终结果留在普通变量里
    next_liked = liked

    if liked and not was_liked:
        row.liked = 1
        row.liked_at = now_ms()
        doc.likes = doc.likes + 1
    elif not liked and was_liked:
        row.liked = 0
        row.liked_at = None
        doc.likes = max(0, doc.likes - 1)
        next_liked = False

    _drop_if_empty(db, row)
    _commit(db)
    db.refresh(doc)
    return {"likes": doc.likes, "liked": next_liked}


def save_progress(db: Session, visitor_id: str, doc_id: str, percent: int) -> dict:
    """上报阅读进度：<5% 不记录（刚打开就关），>=95% 视为读完并清除断点。"""
    _ensure_published(db, doc_id)
    row = _get_or_create(db, visitor_id, doc_id)

    if percent >= 95:
        row.progress = None
    elif percent >= 5:
        row.progress = percent

    _drop_if_empty(db, row)
    _commit(db)
    return serialize_state(db, visitor_id)


def remove_history(db: Session, visitor_id: str, doc_id: str) -> dict:
    """删除单条阅读记录（收藏与进度保留）。"""
    row = db.get(VisitorDocState, {"visitor_id": visitor_id, "doc_id": doc_id})
    if row is not None:
        row.read_at = None
        row.updated_at = now_ms()
        _drop_if_empty(db, row)
        _commit(db)
    return serialize_state(db, visitor_id)


def clear_history(db: Session, visitor_id: str) -> dict:
    """清空该访客的全部阅读记录（收藏与进度保留）。"""
    rows = (
        db.query(VisitorDocState)
        .filter(
            VisitorDocState.visitor_id == visitor_id,
            VisitorDocState.read_at.isnot(None),
        )
        .all()
    )
    for row in rows:
        row.read_at = None
        row.updated_at = now_ms()
        _drop_if_empty(db, row)
    _commit(db)
    return serialize_state(db, visitor_id)


def merge_state(db: Session, visitor_id: str, payload: ReadingSyncPayload) -> dict:
    """首次接入：把本机旧记录与服务端已有记录去重合并，返回合并后的全量。

    合并规则：
    - 历史：同文档取较新的 readAt；收藏：取并集；进度：同文档取较大值（>=95 视为读完）。
    - 本机记录里已不存在或已转草稿的文档直接丢弃，避免把脏 id 写进库里。
    """
    incoming_ids = (
        {item.id for item in payload.history}
        | set(payload.starredIds)
        | set(payload.likedIds)
        | set(payload.progressMap)
    )

    valid_ids: set[str] = set()
    if incoming_ids:
        valid_ids = {
            doc_id
            for (doc_id,) in db.query(Doc.id)
            .filter(Doc.id.in_(incoming_ids), Doc.status == "published")
            .all()
        }

    now = now_ms()

    for item in payload.history:
        if item.id not in valid_ids:
            continue
        row = _get_or_create(db, visitor_id, item.id)
        row.read_at = max(row.read_at or 0, item.readAt)

    for doc_id in payload.starredIds:
        if doc_id not in valid_ids:
            continue
        row = _get_or_create(db, visitor_id, doc_id)
        if not row.starred:
            row.starred = 1
            row.starred_at = now

    for doc_id in payload.likedIds:
        if doc_id not in valid_ids:
            continue
        row = _get_or_create(db, visitor_id, doc_id)
        if not row.liked:
            row.liked = 1
            row.liked_at = now
            doc = db.get(Doc, doc_id)
            doc.likes = doc.likes + 1

    for doc_id, percent in payload.progressMap.items():
        if doc_id not in valid_ids:
            continue
        row = _get_or_create(db, visitor_id, doc_id)
        if percent >= 95:
            row.progress = None
        elif percent >= 5:
            row.progress = max(row.progress or 0, percent)

    _prune_history(db, visitor_id)
    _commit(db)
    return serialize_state(db, visitor_id)
