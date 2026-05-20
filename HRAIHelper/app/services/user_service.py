import logging

from fastapi import HTTPException
from pymysql.constants.ER import USERNAME
from sqlalchemy import select,update,delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.schemas.user import UserRegister
from app.utils.security import get_hash_password,verify_password


async def get_user_by_username(username: str,db: AsyncSession):
    """
    根据用户名获取用户
    """
    query_sql = select(User).where(User.username == username)
    result = await db.execute(query_sql)
    return result.scalar_one_or_none()


## 用户注册
async def add_user(db: AsyncSession,user: UserRegister):
    user_exist = await get_user_by_username(user.username,db)
    logging.info(f"查询用户信息为:{user_exist}")
    if user_exist:
        raise HTTPException(status_code=500,detail="用户名已存在请重新输入")

    hash_pass = get_hash_password(user.password)

    user_add = User(username=user.username,password=hash_pass)
    db.add(user_add)
    await db.commit()
    await db.refresh(user_add)
    return user_add


async def user_login(db: AsyncSession,user: UserRegister):
    user_exist = await get_user_by_username(user.username,db)
    if not user_exist:
        raise HTTPException(status_code=500,detail="用户不存在请注册用户")
    
    # hash_pass = get_hash_password(user.password)
    verify_result = verify_password(user.password,user_exist.password)
    if not verify_result:
        raise HTTPException(status_code=500,detail="密码错误，请重新输入")
    
    return user_exist
    
