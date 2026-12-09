from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=72)


class GoogleIn(BaseModel):
    credential: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: str


class TokenOut(BaseModel):
    access_token: str
    user: UserOut


class ChatIn(BaseModel):
    conversation_id: int | None = None
    message: str = Field(min_length=1, max_length=1000)


class ChatOut(BaseModel):
    conversation_id: int
    answer: str
    eval_telemetry: dict | None = None


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    role: str
    content: str
    created_at: datetime


class StatsOut(BaseModel):
    total_questions: int
    total_users: int
    questions_today: int


class LogOut(BaseModel):
    """Tanpa user_id / nama / email -> anonim."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    question: str
    rewritten_query: str | None
    answer: str
    retrieved: list


class LogPage(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[LogOut]
