from datetime import datetime
from sqlalchemy import BigInteger, Text, JSON, DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class InterviewSummary(Base):
    __tablename__ = "interview_summary"
    __table_args__ = {"comment": "面试摘要表"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment="主键ID")
    recording_id: Mapped[int] = mapped_column(BigInteger, unique=True, comment="关联录音ID")
    resume_id: Mapped[int] = mapped_column(BigInteger, index=True, comment="关联简历ID")
    summary_overview: Mapped[str] = mapped_column(Text, comment="面试概要")
    key_qa: Mapped[dict | None] = mapped_column(JSON, default=None, comment="核心问答")
    technical_skills: Mapped[dict | None] = mapped_column(JSON, default=None, comment="技术能力标签")
    soft_skills: Mapped[dict | None] = mapped_column(JSON, default=None, comment="软技能标签")
    highlights: Mapped[str | None] = mapped_column(Text, default=None, comment="亮点")
    concerns: Mapped[str | None] = mapped_column(Text, default=None, comment="疑虑点")
    candidate_questions: Mapped[str | None] = mapped_column(Text, default=None, comment="候选人提问")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False, comment="创建时间")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now(), nullable=False, comment="更新时间")