from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base


class FriendLink(Base):
    """前台展示的友链：由后台手动维护或通过申请审核自动创建。"""

    __tablename__ = "friend_links"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # 可选头像 URL，留空时前台沿用"站点名首字母"头像
    avatar: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    sort_order: Mapped[int] = mapped_column(nullable=False, default=0)
    # 是否在前台友链页展示
    visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class FriendLinkApplication(Base):
    """友链申请记录：pending 待审核 → approved 通过 / rejected 拒绝，保留留痕便于追溯。"""

    __tablename__ = "friend_link_applications"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    avatar: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    # 联系方式（GitHub 主页 / 邮箱等）必填，便于审核沟通
    contact: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)