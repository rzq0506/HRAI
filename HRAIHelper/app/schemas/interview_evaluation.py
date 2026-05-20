from datetime import datetime, date
from pydantic import BaseModel
from typing import List, Optional, Any


# 评分项
class ScoreItem(BaseModel):
    score: int
    comment: str


# 评分项目
class InterviewScores(BaseModel):
    professional: ScoreItem
    logic: ScoreItem
    communication: ScoreItem
    learning: ScoreItem
    teamwork: ScoreItem
    culture_fit: ScoreItem


# 综合返回
class InterviewEvaluation(BaseModel):
    id: int
    resume_id: int
    scores: InterviewScores
    total_score: float
    recommendation: str
    ai_comment: str
    key_strengths: List[str]
    improvement_areas: List[str]
    hiring_suggestion: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None