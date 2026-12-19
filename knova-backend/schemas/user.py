
from pydantic import BaseModel, EmailStr, Field


# Signup request
class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str = Field(min_length=8)


# Login request
class UserLogin(BaseModel):
    email: EmailStr
    password: str
