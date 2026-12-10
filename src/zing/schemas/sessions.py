from dataclasses import dataclass


@dataclass
class SessionState:
    support_session_id: str | None = None
