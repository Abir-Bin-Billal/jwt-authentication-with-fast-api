from pydantic import BaseModel, Field
from fastapi_users import schemas
import uuid



class PostCreate(BaseModel):
    title: str = Field(..., max_length=255)
    content: str = Field(...)


class PostResponse(BaseModel):
    title: str = Field(..., max_length=255)
    content: str = Field(...)

class UserRead(schemas.BaseUser[uuid.UUID]):
    pass

class UserCreate(schemas.BaseUserCreate):
    pass

class UserUpdate(schemas.BaseUserUpdate):
    pass
