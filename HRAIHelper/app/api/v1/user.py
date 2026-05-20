from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
from app.db.database import get_db
from app.schemas.user import UserRegister
from app.services import user_service as user_service
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils.response import success_response

router = APIRouter(prefix="/api/v1/user", tags=["用户管理"])



@router.post("/register",summary="用户注册")
async def register_user(user: UserRegister,db: AsyncSession = Depends(get_db)):
    """
    用户注册，先判断是否存在，不存在再添加
    """
    result = await user_service.add_user(db,user)
    return success_response(message="注册成功",data=result)


@router.post("/login",summary="用户登录")
async def login_user(user: UserRegister,db: AsyncSession = Depends(get_db)):
    result = await user_service.user_login(db,user)
    return success_response(message="登录成功",data=result)


