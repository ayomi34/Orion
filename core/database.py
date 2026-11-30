"""SQLite database models and operations via SQLAlchemy."""

from __future__ import annotations
import datetime
from typing import List, Optional
from sqlalchemy import (
    create_engine, Column, Integer, String, Text,
    DateTime, Boolean, ForeignKey, func
)
from sqlalchemy.orm import DeclarativeBase, relationship, Session, sessionmaker
from core.config import DB_PATH


class Base(DeclarativeBase):
    pass


class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(Integer, primary_key=True)
    title = Column(String(200), default="New Conversation")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.id")


class Message(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"))
    role = Column(String(20))  # user / assistant / system
    content = Column(Text)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    has_attachment = Column(Boolean, default=False)
    attachment_name = Column(String(300), nullable=True)
    conversation = relationship("Conversation", back_populates="messages")


class Preference(Base):
    __tablename__ = "preferences"
    id = Column(Integer, primary_key=True)
    key = Column(String(100), unique=True)
    value = Column(Text)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


_engine = None
_Session = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
        Base.metadata.create_all(_engine)
    return _engine


def get_session() -> Session:
    global _Session
    if _Session is None:
        _Session = sessionmaker(bind=get_engine())
    return _Session()


class DB:
    """High-level database operations."""

    @staticmethod
    def new_conversation(title: str = "New Conversation") -> Conversation:
        with get_session() as s:
            conv = Conversation(title=title)
            s.add(conv)
            s.commit()
            s.refresh(conv)
            return conv

    @staticmethod
    def list_conversations() -> List[dict]:
        with get_session() as s:
            rows = (
                s.query(Conversation)
                .order_by(Conversation.updated_at.desc())
                .all()
            )
            return [
                {
                    "id": r.id,
                    "title": r.title,
                    "created_at": r.created_at,
                    "updated_at": r.updated_at,
                    "message_count": len(r.messages),
                }
                for r in rows
            ]

    @staticmethod
    def get_messages(conversation_id: int) -> List[dict]:
        with get_session() as s:
            msgs = (
                s.query(Message)
                .filter(Message.conversation_id == conversation_id)
                .order_by(Message.id)
                .all()
            )
            return [
                {
                    "id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "created_at": m.created_at,
                    "has_attachment": m.has_attachment,
                    "attachment_name": m.attachment_name,
                }
                for m in msgs
            ]

    @staticmethod
    def add_message(
        conversation_id: int,
        role: str,
        content: str,
        attachment_name: Optional[str] = None,
    ) -> int:
        with get_session() as s:
            msg = Message(
                conversation_id=conversation_id,
                role=role,
                content=content,
                has_attachment=attachment_name is not None,
                attachment_name=attachment_name,
            )
            s.add(msg)
            # touch updated_at on conversation
            s.query(Conversation).filter(
                Conversation.id == conversation_id
            ).update({"updated_at": datetime.datetime.utcnow()})
            s.commit()
            return msg.id

    @staticmethod
    def rename_conversation(conversation_id: int, title: str):
        with get_session() as s:
            s.query(Conversation).filter(Conversation.id == conversation_id).update({"title": title})
            s.commit()

    @staticmethod
    def delete_conversation(conversation_id: int):
        with get_session() as s:
            s.query(Conversation).filter(Conversation.id == conversation_id).delete()
            s.commit()

    @staticmethod
    def search_conversations(query: str) -> List[dict]:
        with get_session() as s:
            q = f"%{query}%"
            ids = (
                s.query(Message.conversation_id)
                .filter(Message.content.ilike(q))
                .distinct()
                .subquery()
            )
            rows = s.query(Conversation).filter(Conversation.id.in_(ids)).all()
            return [{"id": r.id, "title": r.title, "updated_at": r.updated_at} for r in rows]

    @staticmethod
    def auto_title(conversation_id: int, first_user_message: str):
        """Generate a short title from the first user message."""
        title = first_user_message[:60].strip().rstrip(".?!")
        if len(first_user_message) > 60:
            title += "…"
        DB.rename_conversation(conversation_id, title)
        return title


# Initialise DB on import
get_engine()
