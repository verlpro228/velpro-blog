from typing import Literal

from pydantic import BaseModel, Field


class DocMutationPayload(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    summary: str = ""
    content: str = ""
    tags: list[str] = []
    category: str = Field(default="", max_length=64)
    status: Literal["published", "draft"] = "published"
    pinned: bool = False


class LikePayload(BaseModel):
    """点赞/取消点赞：liked=false 表示撤销，点赞数不会减到负数。"""

    liked: bool = True
