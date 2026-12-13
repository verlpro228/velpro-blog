"""文档业务逻辑：列表查询、单篇读取、增删改、浏览量与点赞计数。"""

import time
import uuid
from datetime import date

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import Doc, DocViewDaily, VisitorDocState
from ..schemas import DocMutationPayload
from .stats import stats_today


def serialize_doc(doc: Doc, *, include_content: bool = True) -> dict:
    data = {
        "id": doc.id,
        "title": doc.title,
        "summary": doc.summary or "",
        "tags": list(doc.tags or []),
        "category": doc.category or "",
        "createTime": doc.create_time,
        "updateTime": doc.update_time or doc.create_time,
        "views": doc.views,
        "likes": doc.likes,
        "status": doc.status,
        "pinned": bool(doc.pinned),
    }

    if include_content:
        data["content"] = doc.content or ""

    return data


def create_doc_id() -> str:
    millis = int(time.time() * 1000)
    return f"doc-{millis}-{uuid.uuid4().hex[:6]}"


def get_doc_or_404(db: Session, doc_id: str) -> Doc:
    doc = db.get(Doc, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    return doc


def get_published_doc_or_404(db: Session, doc_id: str) -> Doc:
    """单篇详情用：草稿同样返回 404，避免未发布内容被直接链接访问。"""
    doc = get_doc_or_404(db, doc_id)
    if doc.status != "published":
        raise HTTPException(status_code=404, detail="文档不存在")
    return doc


def list_doc_rows(db: Session, *, published_only: bool) -> list:
    """列表只取轻量列；content 是 70KB+ 大字段，整列拉取会让跨区链路的列表接口超时。"""
    query = db.query(
        Doc.id,
        Doc.title,
        Doc.summary,
        Doc.tags,
        Doc.category,
        Doc.create_time,
        Doc.update_time,
        Doc.views,
        Doc.likes,
        Doc.status,
        Doc.pinned,
    )
    if published_only:
        query = query.filter(Doc.status == "published")
    # 置顶优先，其次按创建时间倒序
    return query.order_by(Doc.pinned.desc(), Doc.create_time.desc(), Doc.id.desc()).all()


def list_docs(db: Session, *, published_only: bool) -> list[dict]:
    """文档列表（不含正文 content）。"""
    rows = list_doc_rows(db, published_only=published_only)
    return [serialize_doc(row, include_content=False) for row in rows]


def create_doc(db: Session, payload: DocMutationPayload) -> Doc:
    today = date.today().isoformat()
    doc = Doc(
        id=create_doc_id(),
        title=payload.title,
        summary=payload.summary,
        content=payload.content,
        tags=list(payload.tags),
        category=payload.category,
        create_time=today,
        update_time=today,
        status=payload.status,
        pinned=payload.pinned,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def update_doc(db: Session, doc_id: str, payload: DocMutationPayload) -> Doc:
    doc = get_doc_or_404(db, doc_id)
    doc.title = payload.title
    doc.summary = payload.summary
    doc.content = payload.content
    doc.tags = list(payload.tags)
    doc.category = payload.category
    doc.status = payload.status
    doc.pinned = payload.pinned
    doc.update_time = date.today().isoformat()
    db.commit()
    db.refresh(doc)
    return doc


def delete_doc(db: Session, doc_id: str) -> None:
    doc = get_doc_or_404(db, doc_id)
    # 按日聚合表与访客阅读状态表都没有外键级联，手动清理，避免残留已删文档的记录
    db.query(DocViewDaily).filter(DocViewDaily.doc_id == doc_id).delete()
    db.query(VisitorDocState).filter(VisitorDocState.doc_id == doc_id).delete()
    db.delete(doc)
    db.commit()


def record_daily_view(db: Session, doc_id: str) -> None:
    """把本次浏览累加到「今天」的按日聚合行（无则新建），同一事务内提交。"""
    day = stats_today()
    row = db.get(DocViewDaily, {"doc_id": doc_id, "view_date": day})
    if row is None:
        row = DocViewDaily(doc_id=doc_id, view_date=day, count=0)
        db.add(row)
    row.count += 1


def report_view(db: Session, doc_id: str) -> int:
    """浏览量 +1（客户端每会话去重，公开文档才计数），同时记录按日趋势。"""
    doc = get_published_doc_or_404(db, doc_id)
    doc.views = doc.views + 1
    # 趋势统计是附加能力：用 SAVEPOINT 隔离，聚合表异常时不影响主计数与本次阅读
    try:
        with db.begin_nested():
            record_daily_view(db, doc_id)
    except Exception:  # noqa: BLE001
        pass
    db.commit()
    db.refresh(doc)
    return doc.views


def set_like(db: Session, doc_id: str, liked: bool) -> int:
    """点赞/取消点赞，点赞数不会减到负数。"""
    doc = get_published_doc_or_404(db, doc_id)
    if liked:
        doc.likes = doc.likes + 1
    else:
        doc.likes = max(0, doc.likes - 1)
    db.commit()
    db.refresh(doc)
    return doc.likes
