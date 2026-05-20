from sqlalchemy import Column, BigInteger, String, Text, Integer, SmallInteger, DateTime
from sqlalchemy.sql import func
from app.db.database import Base

class User(Base):
    """用户表"""
    __tablename__ = "sys_user"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="主键ID")
    username = Column(String(100), nullable=False, comment="用户名")
    password = Column(String(100), nullable=False, comment="密码(加密)")
    real_name = Column(Text, nullable=True, comment="真实姓名")
    email = Column(Text, nullable=True, comment="邮箱")
    phone = Column(String(50), nullable=True, comment="手机号")
    avatar = Column(String(100), nullable=True, comment="头像URL")
    status = Column(SmallInteger, nullable=False, default=1, comment="状态：1-正常 0-禁用")
    last_login_time = Column(DateTime, server_default=func.now(), comment="最后登录时间")
    created_at = Column(DateTime, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    ## 方便打印日志
    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}', password='{self.password}')>"
