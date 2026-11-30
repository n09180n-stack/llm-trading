from typing import Literal

from pydantic import BaseModel, Field


class Decision(BaseModel):
    action: Literal["BUY", "SELL", "HOLD"]
    confidence: float = Field(ge=0, le=1)
    reason: str
