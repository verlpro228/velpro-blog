from datetime import date

from sqlalchemy import Date, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base


class DocViewDaily(Base):
    """按日聚合的文档浏览量（doc_id + view_date 联合主键）。

    不用逐条 view_logs：每次浏览一行会无限增长，低内存 MySQL 承受不住；
    聚合表体量 = 文档数 × 天数，且足以支撑"近 N 天趋势"与"今日浏览"。
    """

    __tablename__ = "doc_view_daily"

    doc_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    view_date: Mapped[date] = mapped_column(Date, primary_key=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)