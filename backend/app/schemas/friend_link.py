from pydantic import BaseModel, Field


class LinkMutationPayload(BaseModel):
    """友链增改：由后台提交。"""

    name: str = Field(min_length=1, max_length=255)
    url: str = Field(min_length=1, max_length=512)
    description: str = ""
    avatar: str = ""
    sortOrder: int = 0


class LinkVisibilityPayload(BaseModel):
    visible: bool


class LinkApplicationPayload(BaseModel):
    """友链申请：由前台访客提交。contact 必填，便于审核沟通。"""

    name: str = Field(min_length=1, max_length=255)
    url: str = Field(min_length=1, max_length=512)
    description: str = ""
    avatar: str = ""
    contact: str = Field(min_length=1, max_length=512)


class LinkReviewPayload(BaseModel):
    approved: bool