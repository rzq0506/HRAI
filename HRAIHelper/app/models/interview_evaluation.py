from datetime import datetime
from sqlalchemy import BigInteger, Integer, String, DECIMAL, Text, JSON, DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class InterviewEvaluation(Base):
    __tablename__ = "interview_evaluation"
    __table_args__ = {
        "comment": "面试评价表"
    }

    # 主键
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    
    # 关联ID
    resume_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    recording_id: Mapped[int | None] = mapped_column(BigInteger, default=None)
    summary_id: Mapped[int | None] = mapped_column(BigInteger, default=None)
    
    # 五项评分 + 评语
    professional_score: Mapped[int] = mapped_column(Integer, nullable=False, comment="专业能力")
    professional_comment: Mapped[str | None] = mapped_column(String(200), default=None)
    
    logic_score: Mapped[int] = mapped_column(Integer, nullable=False, comment="逻辑思维")
    logic_comment: Mapped[str | None] = mapped_column(String(200), default=None)
    
    communication_score: Mapped[int] = mapped_column(Integer, nullable=False, comment="沟通表达")
    communication_comment: Mapped[str | None] = mapped_column(String(200), default=None)
    
    learning_score: Mapped[int] = mapped_column(Integer, nullable=False, comment="学习能力")
    learning_comment: Mapped[str | None] = mapped_column(String(200), default=None)
    
    teamwork_score: Mapped[int] = mapped_column(Integer, nullable=False, comment="团队协作")
    teamwork_comment: Mapped[str | None] = mapped_column(String(200), default=None)
    
    culture_score: Mapped[int] = mapped_column(Integer, nullable=False, comment="文化匹配")
    culture_comment: Mapped[str | None] = mapped_column(String(200), default=None)
    
    # 综合得分
    total_score: Mapped[float] = mapped_column(DECIMAL(5,2), nullable=False, index=True, comment="综合得分")
    
    # 评级与建议
    recommendation: Mapped[str] = mapped_column(String(20), nullable=False, comment="推荐等级")
    ai_comment: Mapped[str | None] = mapped_column(Text, default=None, comment="AI评语")
    key_strengths: Mapped[dict | None] = mapped_column(JSON, default=None, comment="核心优势")
    improvement_areas: Mapped[dict | None] = mapped_column(JSON, default=None, comment="待提升")
    hiring_suggestion: Mapped[str | None] = mapped_column(Text, default=None, comment="录用建议")
    hr_comment: Mapped[str | None] = mapped_column(Text, default=None, comment="HR评价")
    
    # 时间
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)