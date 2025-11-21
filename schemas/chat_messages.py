from pydantic import BaseModel
from datetime import datetime

class ChatMessageBase(BaseModel):
    username: str
    message: str

class ChatMessageCreate(ChatMessageBase):
    pass

class ChatMessageResponse(ChatMessageBase):
    id: int
    timestamp: datetime

    class Config:
        orm_mode = True
