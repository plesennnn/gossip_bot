from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import BigInteger, String, Text, DateTime, Enum, ForeignKey, Integer, UniqueConstraint, Index, Boolean
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from typing import Optional


class Base(DeclarativeBase):
    """Базовый класс для всех моделей"""
    pass


class UserStatus(PyEnum):
    """Статус пользователя"""
    ACTIVE = "active"
    BLOCKED = "blocked"


class PostStatus(PyEnum):
    """Статус поста"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class User(Base):
    """Модель пользователя"""
    __tablename__ = "users"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(255))
    nickname: Mapped[Optional[str]] = mapped_column(String(50), unique=True, index=True)
    nickname_last_change: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    promo_posts_left: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    autoposts_left: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[UserStatus] = mapped_column(
        Enum(UserStatus),
        default=UserStatus.ACTIVE,
        nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow
    )
    
    # Relationships
    posts: Mapped[list["Post"]] = relationship(back_populates="author", cascade="all, delete-orphan")
    sent_messages: Mapped[list["AnonymousMessage"]] = relationship(
        foreign_keys="AnonymousMessage.sender_id",
        back_populates="sender",
        cascade="all, delete-orphan"
    )
    received_messages: Mapped[list["AnonymousMessage"]] = relationship(
        foreign_keys="AnonymousMessage.receiver_id",
        back_populates="receiver",
        cascade="all, delete-orphan"
    )
    blocks_initiated: Mapped[list["UserBlock"]] = relationship(
        foreign_keys="UserBlock.blocker_id",
        back_populates="blocker",
        cascade="all, delete-orphan"
    )
    blocks_received: Mapped[list["UserBlock"]] = relationship(
        foreign_keys="UserBlock.blocked_id",
        back_populates="blocked",
        cascade="all, delete-orphan"
    )
    star_donations: Mapped[list["StarDonation"]] = relationship(
        cascade="all, delete-orphan"
    )
    
    def __repr__(self) -> str:
        return f"<User(id={self.id}, telegram_id={self.telegram_id}, nickname={self.nickname})>"


class Post(Base):
    """Модель поста"""
    __tablename__ = "posts"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    media_type: Mapped[Optional[str]] = mapped_column(String(50))  # photo, video, media_group
    media_ids: Mapped[Optional[str]] = mapped_column(Text)  # JSON array of file_ids
    is_promo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[PostStatus] = mapped_column(
        Enum(PostStatus),
        default=PostStatus.PENDING,
        nullable=False,
        index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        index=True
    )
    moderated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    channel_message_id: Mapped[Optional[int]] = mapped_column(Integer)  # ID сообщения в канале
    
    # Relationships
    author: Mapped["User"] = relationship(back_populates="posts")
    
    def __repr__(self) -> str:
        return f"<Post(id={self.id}, author_id={self.author_id}, status={self.status.value})>"


class AnonymousMessage(Base):
    """Модель анонимного сообщения"""
    __tablename__ = "anonymous_messages"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    receiver_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    media_type: Mapped[Optional[str]] = mapped_column(String(50))  # photo, video, animation, sticker
    media_id: Mapped[Optional[str]] = mapped_column(String(255))
    caption: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        index=True
    )
    
    # Relationships
    sender: Mapped["User"] = relationship(
        foreign_keys=[sender_id],
        back_populates="sent_messages"
    )
    receiver: Mapped["User"] = relationship(
        foreign_keys=[receiver_id],
        back_populates="received_messages"
    )
    reports: Mapped[list["Report"]] = relationship(back_populates="message", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index('idx_sender_receiver', 'sender_id', 'receiver_id'),
    )
    
    def __repr__(self) -> str:
        return f"<AnonymousMessage(id={self.id}, sender_id={self.sender_id}, receiver_id={self.receiver_id})>"


class UserBlock(Base):
    """Модель блокировки пользователя"""
    __tablename__ = "user_blocks"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    blocker_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    blocked_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow
    )
    
    # Relationships
    blocker: Mapped["User"] = relationship(
        foreign_keys=[blocker_id],
        back_populates="blocks_initiated"
    )
    blocked: Mapped["User"] = relationship(
        foreign_keys=[blocked_id],
        back_populates="blocks_received"
    )
    
    __table_args__ = (
        UniqueConstraint('blocker_id', 'blocked_id', name='unique_block'),
        Index('idx_blocker_blocked', 'blocker_id', 'blocked_id'),
    )
    
    def __repr__(self) -> str:
        return f"<UserBlock(blocker_id={self.blocker_id}, blocked_id={self.blocked_id})>"


class Report(Base):
    """Модель жалобы"""
    __tablename__ = "reports"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(
        ForeignKey("anonymous_messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reported_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        index=True
    )
    
    # Relationships
    message: Mapped["AnonymousMessage"] = relationship(back_populates="reports")
    
    __table_args__ = (
        UniqueConstraint('message_id', 'reporter_id', name='unique_report'),
    )
    
    def __repr__(self) -> str:
        return f"<Report(id={self.id}, message_id={self.message_id}, reporter_id={self.reporter_id})>"


class SpamLog(Base):
    """Логи для антиспам системы"""
    __tablename__ = "spam_logs"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(50), nullable=False)  # post, message
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        index=True
    )
    
    __table_args__ = (
        Index('idx_user_action_time', 'user_id', 'action_type', 'created_at'),
    )


class StarDonation(Base):
    """Модель доната Telegram Stars"""
    __tablename__ = "star_donations"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)  # количество звёзд
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="XTR")
    invoice_payload: Mapped[Optional[str]] = mapped_column(String(255))
    telegram_payment_charge_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    provider_payment_charge_id: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        index=True
    )
    
    # Relationships
    user: Mapped["User"] = relationship()
    
    __table_args__ = (
        Index('idx_star_donations_user_time', 'user_id', 'created_at'),
    )
