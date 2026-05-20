from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.models.position import JobPosition
from app.schemas.position import PositionCreate, PositionUpdate
from typing import Optional
from sqlalchemy import select,update,delete
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

async def get_position_list(
    db: AsyncSession,  # 这里必须是 AsyncSession
    page: int = 1,
    page_size: int = 10,
    position_name: Optional[str] = None,
    department: Optional[str] = None,
    status: Optional[int] = None
):
    """获取岗位列表（分页+筛选）"""
    #  创建查询
    query = select(JobPosition).where(JobPosition.is_deleted == 0)

    # 筛选条件
    if position_name:
        query = query.where(JobPosition.position_name.like(f"%{position_name}%"))
    if department:
        query = query.where(JobPosition.department == department)
    if status:
        query = query.where(JobPosition.status == status)

    # 查询总数
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    # 分页
    items_query = query.order_by(JobPosition.created_at.desc()) \
                       .offset((page - 1) * page_size) \
                       .limit(page_size)
    result = await db.execute(items_query)
    items = result.scalars().all()  # 提取列表
    return total, items

async def get_position_by_id(db: AsyncSession, position_id: int):
    """根据ID获取岗位"""
    query = select(JobPosition).where(JobPosition.id == position_id)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def create_position(db: AsyncSession, position: PositionCreate):
    """创建岗位"""
    db_position = JobPosition(**position.model_dump())
    db.add(db_position)
    await db.commit()
    await db.refresh(db_position)
    return db_position


async def update_position(db: AsyncSession, position_id: int, position: PositionUpdate):
    """更新岗位"""

    # 根据id查询实体
    db_position = await get_position_by_id(db, position_id)
    if db_position:

        query = update(JobPosition).where(JobPosition.id == position_id).values(**position.model_dump(
            exclude_unset=True,  ## 设置不为空的不修改
            exclude_none=True))
        result = await db.execute(query)
        await db.commit()
        await db.refresh(db_position)
    return db_position


async def delete_position(db: AsyncSession, position_id: int):
    """删除岗位（软删除）"""
    update_sql = update(JobPosition).where(JobPosition.id == position_id).values(is_deleted = 1)
    result = await db.execute(update_sql)
    await db.commit()
    return get_position_by_id(db,position_id)
