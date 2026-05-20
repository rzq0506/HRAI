from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


# 创建用户
class UserRegister(BaseModel):
    username: str = Field(..., max_length=100, description="用户名")
    password: str = Field(..., max_length=100, description="密码")
    status: int = Field(default=1, description="状态")
    # created_at: Optional[datetime] = Field(alias="createdAt",description="创建时间")
    # updated_at: Optional[datetime] = Field(alias="updatedAt",description="修改时间")

    real_name: Optional[str] = Field(None, max_length=50, description="真实姓名")
    email: Optional[str] = Field(None, max_length=50, description="邮箱")
    phone: Optional[str] = Field(None, max_length=50, description="电话")
    avatar: Optional[str] = Field(None, max_length=50, description="头像URL")

