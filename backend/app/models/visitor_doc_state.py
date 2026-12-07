from sqlalchemy import BigInteger, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base


class VisitorDocState(Base):
    """某个访客在某篇文档上的阅读状态：阅读历史 / 收藏 / 点赞 / 阅读进度四合一。

    为什么合成一张表：
    - 联合主键（visitor_id + doc_id）天然去重，同一访客同一文档永远只有一行；
      低内存 MySQL 最怕的是「每次阅读插一行」的无限增长表，这里不会。
    - 一次 upsert 就能写完三件事，一次查询读回全部状态，读写都是 O(1) 往返。

    时间字段统一用毫秒时间戳（BigInteger）：前端直接消费，且不受数据库时区影响。
    """

    __tablename__ = "visitor_doc_state"

    visitor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    doc_id: Mapped[str] = mapped_column(String(64), primary_key=True)

    # 最近一次阅读时间；为 NULL 表示「不在阅读历史里」（收藏与进度仍可独立存在）
    read_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    starred: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    starred_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    # 点赞状态：访客维度去重，docs.likes 全局计数由此派生
    liked: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    liked_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    # 阅读进度百分比 0~100；读完（>=95）会被清成 NULL
    progress: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # 最后活跃时间，仅用于清理长期不活跃的访客数据
    updated_at: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)

    __table_args__ = (Index("ix_visitor_doc_state_updated_at", "updated_at"),)
