from datetime import datetime
from pydantic import BaseModel
from typing import List, Optional, Any

from app.models.candidate_comparison import CandidateComparison
from app.models.interview_evaluation import InterviewEvaluation
from app.models.resume import Resume


## 面试问题表
class CreateComparisonRequest(BaseModel):
    position_id: int
    resume_ids: List[int]
    create_by: int

    

class CandidateAnalysis(BaseModel):
    name: str
    advantages_over_others: List[str]
    disadvantages: List[str]
    suitable_scenarios: str
    risk_points: str

class Ranking(BaseModel):
    rank: int
    name: str
    score: Any
    reason: str

class Recommendation(BaseModel):
    best_choice: str
    reason: str
    alternative: str
    alternative_reason: str


# AI生成对比返回结果
class ComparisonAIResponse(BaseModel):
    comparison_summary: str
    candidate_analysis: List[CandidateAnalysis]
    ranking: List[Ranking]
    recommendation: Recommendation
    hiring_advice: str






class CandidateComparisonParam(BaseModel):
    position_id: Optional[int] 
    resume_ids: Optional[List[int]]
    comparison_data: Optional[dict]
    ai_analysis: Optional[dict]
    ranking: Optional[dict]
    created_by: Optional[int]



class InterviewEvaluationParam(BaseModel):
    resume_id: int
    professional_score: Optional[int]     
    logic_score: Optional[int]     
    communication_score: Optional[int]     
    learning_score: Optional[int]     
    teamwork_score: Optional[int]     
    culture_score: Optional[int] 
    candidate_name: str
    education: Optional[str]
    major: Optional[str]
    work_years: Optional[int]





class CandidateComparisonData(BaseModel):
    comparison: CandidateComparisonParam
    evaluation_list: List[InterviewEvaluationParam]

