from datetime import datetime

from pydantic import Field

from wwricu.domain.common import BaseModel, UploadTicketVO
from wwricu.domain.enum import PostResourceTypeEnum, PostStatusEnum
from wwricu.domain.tag import TagVO


class PageRequestRO(BaseModel):
    page_index: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)


class PostRequestRO(PageRequestRO):
    tag_list: list[str] | None = None
    category: str | None = None
    status: PostStatusEnum | None = None
    deleted: bool = False


class PostUpdateRO(BaseModel):
    """All not null fields are mandatory"""
    id: int
    title: str
    cover_id: int | None = None
    preview: str
    content: str
    tag_id_list: list[int]
    category_id: int | None = None


class PostUploadRO(BaseModel):
    post_id: int
    filename: str
    size: int = Field(gt=0, le=10 * 1024 * 1024)
    file_type: PostResourceTypeEnum


class PostFileUploadVO(UploadTicketVO):
    id: int
    name: str | None = None
    location: str


class PostResourceVO(BaseModel):
    id: int
    name: str | None = None
    key: str
    url: str | None = None
    type: PostResourceTypeEnum | None = None


class PostPreviewVO(BaseModel):
    id: int
    title: str
    cover: PostResourceVO | None = None
    preview: str = ''
    tag_list: list[TagVO] = Field(default_factory=list)
    category: TagVO | None = None
    status: PostStatusEnum | None = None
    create_time: datetime
    update_time: datetime


class PostDetailVO(PostPreviewVO):
    content: str = ''


class PostSearchVO(PostPreviewVO):
    snippet: str | None = None


class PostQueryDTO(BaseModel):
    post_ids: list[int] | None = None
    defer: bool = True
    category_id: int | None = None
    deleted: bool | None = False
    status: PostStatusEnum | None = None
    page_index: int | None = None
    page_size: int | None = None
