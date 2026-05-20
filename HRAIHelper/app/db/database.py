from contextlib import asynccontextmanager

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession, create_async_engine
import logging


# # 模型基类
Base = declarative_base()

# 数据库URL
ASYNC_DATABASE_URL = "mysql+aiomysql://root:123456@localhost:3306/hr_assistant?charset=utf8mb4"

# 创建异步引擎
engine = create_async_engine(
    ASYNC_DATABASE_URL,
    echo=True,  # 可选：输出SQL日志
    pool_size=10,  # 设置连接池中保持的持久连接数
    max_overflow=20  # 设置连接池允许创建的额外连接数
)

# 创建异步会话工厂
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            logging.info("接口进来了")
            yield session
            logging.info("接口完成了")
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()



## async with transaction(db):
@asynccontextmanager
async def transaction(db: AsyncSession):
    """ 事务上下文管理器 """
    try:
        ## 生成器函数   生成返回一个值后暂停，然后执行方法，方法正常结束后执行commit，如果方法异常，执行rollback
        yield db
        await db.commit()
    except Exception:
        await db.rollback()
        raise