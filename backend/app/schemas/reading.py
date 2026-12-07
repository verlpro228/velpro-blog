from pydantic import BaseModel, Field


class ReadingReadPayload(BaseModel):
    """记录一次阅读（进入文章时上报）。"""

    docId: str = Field(min_length=1, max_length=64)


class ReadingStarPayload(BaseModel):
    """收藏 / 取消收藏。"""

    docId: str = Field(min_length=1, max_length=64)
    starred: bool


class ReadingProgressPayload(BaseModel):
    """上报阅读进度百分比。"""

    docId: str = Field(min_length=1, max_length=64)
    percent: int = Field(ge=0, le=100)


class ReadingHistoryItemPayload(BaseModel):
    """本机旧记录的单条阅读历史（仅用于首次合并上报）。"""

    id: str = Field(min_length=1, max_length=64)
    title: str = Field(default="", max_length=255)
    readAt: int = Field(ge=0)


class ReadingSyncPayload(BaseModel):
    """首次接入时把本机 localStorage 里的旧数据合并上报。

    长度上限只是防滥用：正常本机记录最多 20 条历史、几十个收藏。
    """

    history: list[ReadingHistoryItemPayload] = Field(default_factory=list, max_length=200)
    starredIds: list[str] = Field(default_factory=list, max_length=500)
    likedIds: list[str] = Field(default_factory=list, max_length=500)
    progressMap: dict[str, int] = Field(default_factory=dict)
