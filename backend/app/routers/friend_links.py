from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from ..core.deps import get_current_user, get_db
from ..core.rate_limit import SlidingWindowLimiter, limit_requests
from ..core.responses import ok
from ..models import User
from ..schemas import (
    LinkApplicationPayload,
    LinkMutationPayload,
    LinkReviewPayload,
    LinkVisibilityPayload,
)
from ..services import friend_links as link_service

router = APIRouter()

# 公开提交申请：防脚本批量刷申请，3 次 / 10 分钟 / IP
application_limiter = SlidingWindowLimiter(max_events=3, window_seconds=600)


@router.get("")
def list_links(response: Response, db: Session = Depends(get_db)):
    """前台公开接口：只返回开启展示的友链。"""
    response.headers["Cache-Control"] = "public, max-age=30"
    return ok(link_service.list_visible_links(db))


@router.post("/apply", dependencies=[Depends(limit_requests(application_limiter, "link-apply"))])
def submit_application(payload: LinkApplicationPayload, db: Session = Depends(get_db)):
    """前台提交友链申请：限流 + URL 去重，提交后等待后台审核。"""
    application = link_service.create_application(db, payload)
    return ok(link_service.serialize_application(application), "申请已提交，等待审核")


@router.get("/manage")
def list_all_links(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """后台管理接口：全部友链（含已隐藏）。"""
    return ok(link_service.list_all_links(db))


@router.get("/applications")
def list_all_applications(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """后台审核接口：全部申请记录（含已处理）。"""
    return ok(link_service.list_applications(db))


@router.post("/applications/{application_id}/review")
def review_application(
    application_id: str,
    payload: LinkReviewPayload,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """审核申请：通过则自动创建并上架友链，拒绝则标记 rejected。"""
    application = link_service.review_application(db, application_id, payload.approved)
    message = "已通过并上架友链" if payload.approved else "已拒绝该申请"
    return ok(link_service.serialize_application(application), message)


@router.delete("/applications/{application_id}")
def delete_application(
    application_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """删除申请记录（如拒绝后清理、误提交清除）。"""
    link_service.delete_application(db, application_id)
    return ok({"success": True}, "删除成功")


@router.post("")
def create_link(
    payload: LinkMutationPayload,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """后台手动新增友链（可绕过申请直接上架）。"""
    link = link_service.create_link(db, payload)
    return ok(link_service.serialize_link(link), "创建成功")


@router.put("/{link_id}")
def update_link(
    link_id: str,
    payload: LinkMutationPayload,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    link = link_service.update_link(db, link_id, payload)
    return ok(link_service.serialize_link(link), "更新成功")


@router.put("/{link_id}/visibility")
def update_link_visibility(
    link_id: str,
    payload: LinkVisibilityPayload,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    link = link_service.set_link_visibility(db, link_id, payload.visible)
    message = "已更新展示状态" if payload.visible else "已改为前台隐藏"
    return ok(link_service.serialize_link(link), message)


@router.delete("/{link_id}")
def delete_link(
    link_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    link_service.delete_link(db, link_id)
    return ok({"success": True}, "删除成功")