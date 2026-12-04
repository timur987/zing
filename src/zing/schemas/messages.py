from dataclasses import dataclass, Field
from enum import StrEnum
from pydantic import BaseModel
from typing import Any

class EventType(StrEnum):
	CONVERSATION_CREATED = "conversation_created"
	CUSTOMER_MESSAGE = "customer_message"
	SUPPORT_MESSAGE = "support_message"
	STATUS = "status"
	CONVERSATION_CLOSED = "conversation_closed"
	ERROR = "error"

@dataclass
class Event(BaseModel):
	event_id: str
	type: EventType
	conversation_id: str | None = None
	operator_id: str | None = None
	assignment_id: str | None = None
	payload: dict[str, Any] = Field(default_factory=dict)
