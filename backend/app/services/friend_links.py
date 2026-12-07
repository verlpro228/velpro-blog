"""友链业务逻辑：前台列表、后台全量列表、增删改、显示开关与申请审核。"""

import uuid
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import FriendLink, FriendLinkApplication
from ..schemas import LinkApplicationPayload, LinkMutationPayload


def serialize_link(link: FriendLink) -> dict:
    return {
        "id": link.id,
        "name": link.name,
        "url": link.url,
        "description": link.description or "",
        "avatar": link.avatar or "",
        "sortOrder": link.sort_order,
        "visible": bool(link.visible),
    }


def serialize_application(application: FriendLinkApplication) -> dict:
    return {
        "id": application.id,
        "name": application.name,
        "url": application.url,
        "description": application.description or "",
        "avatar": application.avatar or "",
        "contact": application.contact,
        "status": application.status,
        "createdAt": application.created_at.isoformat() if application.created_at else "",
    }


def get_link_or_404(db: Session, link_id: str) -> FriendLink:
    link = db.get(FriendLink, link_id)
    if link is None:
        raise HTTPException(status_code=404, detail="友链不存在")
    return link


def get_application_or_404(db: Session, application_id: str) -> FriendLinkApplication:
    application = db.get(FriendLinkApplication, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="申请记录不存在")
    return application


def list_visible_links(db: Session) -> list[dict]:
    """前台公开接口：只返回开启展示的友链。"""
    links = (
        db.query(FriendLink)
        .filter(FriendLink.visible.is_(True))
        .order_by(FriendLink.sort_order, FriendLink.id)
        .all()
    )
    return [serialize_link(link) for link in links]


def list_all_links(db: Session) -> list[dict]:
    """后台管理接口：全部友链（含已隐藏）。"""
    links = db.query(FriendLink).order_by(FriendLink.sort_order, FriendLink.id).all()
    return [serialize_link(link) for link in links]


def list_applications(db: Session) -> list[dict]:
    """后台审核接口：全部申请记录（含已处理），新的在前。"""
    applications = (
        db.query(FriendLinkApplication)
        .order_by(FriendLinkApplication.created_at.desc(), FriendLinkApplication.id)
        .all()
    )
    return [serialize_application(item) for item in applications]


def apply_payload(link: FriendLink, payload: LinkMutationPayload) -> None:
    link.name = payload.name
    link.url = payload.url
    link.description = payload.description
    link.avatar = payload.avatar
    link.sort_order = payload.sortOrder


def create_link(db: Session, payload: LinkMutationPayload) -> FriendLink:
    link = FriendLink(id=f"link-{uuid.uuid4().hex[:8]}")
    apply_payload(link, payload)
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


def update_link(db: Session, link_id: str, payload: LinkMutationPayload) -> FriendLink:
    link = get_link_or_404(db, link_id)
    apply_payload(link, payload)
    db.commit()
    db.refresh(link)
    return link


def set_link_visibility(db: Session, link_id: str, visible: bool) -> FriendLink:
    link = get_link_or_404(db, link_id)
    link.visible = visible
    db.commit()
    db.refresh(link)
    return link


def delete_link(db: Session, link_id: str) -> None:
    link = get_link_or_404(db, link_id)
    db.delete(link)
    db.commit()


def _normalize_url(url: str) -> str:
    """URL 规范化：去首尾空白、去掉末尾斜杠、转小写，用于申请去重。"""
    return url.strip().rstrip("/").lower()


def url_exists(db: Session, url: str) -> bool:
    """申请去重：前台已上架友链或存在未拒绝的申请（待审核/已通过）时禁止重复提交。"""
    normalized = _normalize_url(url)

    links = db.query(FriendLink).all()
    if any(_normalize_url(link.url) == normalized for link in links):
        return True

    applications = (
        db.query(FriendLinkApplication)
        .filter(FriendLinkApplication.status != "rejected")
        .all()
    )
    return any(_normalize_url(item.url) == normalized for item in applications)


def create_application(
    db: Session, payload: LinkApplicationPayload
) -> FriendLinkApplication:
    if url_exists(db, payload.url):
        raise HTTPException(
            status_code=409, detail="该站点地址已在友链或待审核的申请中，请勿重复提交"
        )

    application = FriendLinkApplication(
        id=f"apply-{uuid.uuid4().hex[:8]}",
        name=payload.name,
        url=payload.url,
        description=payload.description,
        avatar=payload.avatar,
        contact=payload.contact,
        status="pending",
        created_at=datetime.now(),
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


def review_application(
    db: Session, application_id: str, approved: bool
) -> FriendLinkApplication:
    application = get_application_or_404(db, application_id)
    if application.status != "pending":
        raise HTTPException(status_code=409, detail="该申请已处理，请勿重复审核")

    application.status = "approved" if approved else "rejected"

    if approved:
        # 通过后自动创建一条可见友链，序号追加到末尾（后台可再拖拽调整）
        max_order = (
            db.query(func.coalesce(func.max(FriendLink.sort_order), -1)).scalar() or -1
        )
        db.add(
            FriendLink(
                id=f"link-{uuid.uuid4().hex[:8]}",
                name=application.name,
                url=application.url,
                description=application.description,
                avatar=application.avatar,
                sort_order=max_order + 1,
                visible=True,
            )
        )

    db.commit()
    db.refresh(application)
    return application


def delete_application(db: Session, application_id: str) -> None:
    application = get_application_or_404(db, application_id)
    db.delete(application)
    db.commit()