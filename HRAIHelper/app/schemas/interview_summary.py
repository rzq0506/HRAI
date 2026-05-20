from datetime import datetime,date
from pydantic import BaseModel
from typing import List, Optional, Any


## 上传录音
# 【正确】面试摘要返回结构体
class InterviewSummaryQAModel(BaseModel):
    question: str
    answer_summary: str
    answer_quality: str


class GenerateInterviewSummaryResponse(BaseModel):
    summary_overview: str
    key_qa: Optional[List[InterviewSummaryQAModel]] = None
    technical_skills: Optional[List[str]] = None
    soft_skills: Optional[List[str]] = None
    highlights: Optional[List[str]] = None
    concerns: Optional[List[str]] = None
    candidate_questions: Optional[List[str]] = None