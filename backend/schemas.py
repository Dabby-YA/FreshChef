"""輸入驗證：不自動轉換數字為文字，PATCH 只修改提供的欄位。"""
import re
from typing import Annotated
from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

# Batch 17 密碼長度修訂：會員與管理員共用，保留 hash 與登入限流。
PASSWORD_MIN_LENGTH = 4
PASSWORD_MAX_LENGTH = 128
Password=Annotated[str,StringConstraints(strict=True,min_length=PASSWORD_MIN_LENGTH,max_length=PASSWORD_MAX_LENGTH)]
Name=Annotated[str,StringConstraints(strict=True,strip_whitespace=True,min_length=1,max_length=100)]
Email=Annotated[str,StringConstraints(strict=True,strip_whitespace=True,min_length=1,max_length=254)]

class APIModel(BaseModel):
    model_config=ConfigDict(extra="ignore", strict=True)

class ForgotPassword(APIModel):
    email: Email
    @field_validator("email")
    @classmethod
    def valid_email(cls,value):
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
            raise ValueError("Email 格式錯誤")
        return value.lower()

class Login(ForgotPassword):
    password: Password

class Register(Login):
    display_name: Name

class ResetPassword(APIModel):
    reset_token: Annotated[str,StringConstraints(min_length=1,max_length=512)]
    new_password: Password

class UserUpdate(APIModel):
    display_name: Name|None=None
    @field_validator("display_name")
    @classmethod
    def null_not_allowed(cls,value):
        if value is None:
            raise ValueError("display_name 不可為 null")
        return value

class ChangePassword(APIModel):
    current_password: Password
    new_password: Password

class AdminLogin(APIModel):
    username: Name
    password: Password
