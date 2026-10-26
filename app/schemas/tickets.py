from pydantic import BaseModel, EmailStr, Field


class TicketIn(BaseModel):
    subject: str = Field(min_length=1, max_length=255)
    message: str = Field(min_length=1)


class TicketUpdate(BaseModel):
    subject: str | None = Field(None, min_length=1, max_length=255)
    status: str | None = Field(None, pattern='^(open|closed)$')


