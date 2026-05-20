from datetime import datetime
from sqlalchemy import BigInteger, JSON, DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class CandidateComparison(Base):
    __tablename__ = "candidate_comparison"
    __table_args__ = {"comment": "候选人对比表"}

    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    position_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="岗位ID")
    resume_ids: Mapped[list|dict] = mapped_column(JSON, nullable=False, comment="简历ID列表")
    comparison_data: Mapped[dict|None] = mapped_column(JSON, default=None, comment="对比数据")
    ai_analysis: Mapped[dict|None] = mapped_column(JSON, default=None, comment="AI分析")
    ranking: Mapped[dict|None] = mapped_column(JSON, default=None, comment="排名")
    created_by: Mapped[int|None] = mapped_column(BigInteger, default=None, comment="创建人")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)