from pydantic import BaseModel, Field
from typing import List, Literal, Optional

class NormalizedBoolean(BaseModel):
    boolean_query: str = Field(..., description="Final normalized Boolean query using AND/OR/NOT and parentheses.")
    issues: List[str] = Field(default_factory=list, description="What was fixed or flagged.")
    confidence: float = Field(..., ge=0.0, le=1.0)

class AgentInput(BaseModel):
    text: str

class AgentOutput(BaseModel):
    mode: Literal["freeform_to_boolean", "boolean_lint"]
    boolean_query: str
    issues: List[str] = []
    confidence: Optional[float] = None
    # Optionally expose more debug fields later (e.g., tokens, steps)
