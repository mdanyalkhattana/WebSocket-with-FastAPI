from sqlalchemy.orm import Session
from models.chat_messages import ChatMessage
from schemas.chat_messages import ChatMessageCreate

class ChatRepository:

    @staticmethod
    def create(db: Session, data: ChatMessageCreate):
        new_msg = ChatMessage(
            username=data.username,
            message=data.message
        )
        db.add(new_msg)
        db.commit()
        db.refresh(new_msg)
        return new_msg

    @staticmethod
    def get_last_messages(db: Session, limit: int = 50):
        return db.query(ChatMessage).order_by(ChatMessage.timestamp.desc()).limit(limit).all()
