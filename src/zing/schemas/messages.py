from pydantic import BaseModel


class ChatMessage(BaseModel):
    user_id: str
    customer_session_id: str
    text: str
    support_session_id: str | None = None


class TerminalMessage(BaseModel):
    user_id: str
    text: str
    customer_session_id: str | None = None
    support_session_id: str | None = None
