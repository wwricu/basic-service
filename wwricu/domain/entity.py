from datetime import datetime

from sqlalchemy import TEXT, Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from wwricu.domain.enum import PostStatusEnum


class AbstractBase(DeclarativeBase):
    __abstract__ = True


class Base(AbstractBase):
    __abstract__ = True

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    create_time: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    update_time: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class BlogPost(Base):
    __tablename__ = 'wwr_blog_post'
    title: Mapped[str] = mapped_column(String, default='')
    cover_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content: Mapped[str] = mapped_column(TEXT, default='')
    preview: Mapped[str] = mapped_column(TEXT, default='')
    status: Mapped[str] = mapped_column(String, default=PostStatusEnum.DRAFT.value, index=True)
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)


class PostTag(Base):
    __tablename__ = 'wwr_post_tag'

    name: Mapped[str] = mapped_column(String, index=True)
    type: Mapped[str] = mapped_column(String, index=True)
    count: Mapped[int] = mapped_column(Integer, default=0)


class EntityRelation(Base):
    __tablename__ = 'wwr_entity_relation'

    '''
    DO NOT use composite index here cause there is fixed ordinality for src_id and dst_id,
    refer to wwricu.service.common.clean_post_resource where select with dst_id and type only;
    while wwricu.service.common.hard_delete_expiration where select with src_id and type only
    '''
    src_id: Mapped[int] = mapped_column(Integer, index=True)
    dst_id: Mapped[int] = mapped_column(Integer, index=True)
    type: Mapped[str] = mapped_column(String, index=True)


class PostResource(Base):
    __tablename__ = 'wwr_post_resource'
    post_id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    key: Mapped[str] = mapped_column(String, unique=True)
    type: Mapped[str | None] = mapped_column(String, nullable=True)
    url: Mapped[str | None] = mapped_column(TEXT, nullable=True)


class SysConfig(Base):
    __tablename__ = 'wwr_sys_config'
    key: Mapped[str] = mapped_column(String, unique=True)
    value: Mapped[str | None] = mapped_column(TEXT, nullable=True)


class Share(Base):
    __tablename__ = 'wwr_share'
    key: Mapped[str] = mapped_column(String, unique=True)
    filename: Mapped[str | None] = mapped_column(String, nullable=True)
    size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    password: Mapped[str | None] = mapped_column(String, nullable=True)
    expire_time: Mapped[datetime] = mapped_column(DateTime)
    file_reads: Mapped[int | None] = mapped_column(Integer, nullable=True)
    text_reads: Mapped[int | None] = mapped_column(Integer, nullable=True)

    @property
    def has_text(self) -> bool:
        return self.content is not None

    @property
    def has_password(self) -> bool:
        return self.password is not None

    @property
    def is_text(self) -> bool:
        return self.content is not None


class BlogPostSearch(AbstractBase):
    __tablename__ = 'wwr_blog_post_search'

    # FTS5 rows are keyed by rowid; a second id column would be tokenized into the index and matched by queries.
    rowid: Mapped[int] = mapped_column('rowid', Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String)
    preview: Mapped[str] = mapped_column(TEXT)
    search_content: Mapped[str] = mapped_column(TEXT)
