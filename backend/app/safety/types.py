"""Shared types for the safety layers."""

from pydantic import BaseModel, ConfigDict, Field


class SafetyResult(BaseModel):
    """Outcome of one safety check. Never contains the message text."""

    model_config = ConfigDict(frozen=True)

    is_crisis: bool
    layer: int = Field(description="Which layer decided: 1 = rules (later: 2 = classifier).")
    matched_rule_ids: list[str] = Field(default_factory=list)
    # Rules have no score; a later classifier layer will fill this in.
    score: float | None = None
