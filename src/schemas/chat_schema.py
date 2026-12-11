from pydantic import BaseModel, Field


class ChatRequest(BaseModel):

    session_id: str = Field(min_length=1, max_length=128, pattern=r"\S")
    message: str = Field(min_length=1, max_length=10000, pattern=r"\S")


class ChatResponse(BaseModel):

    session_id: str
    response: str
