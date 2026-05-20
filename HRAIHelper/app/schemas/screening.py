from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


## 岗位匹配筛选返回结果
class ScreeningPositionResponse(BaseModel):
    resume_id: int
    candidate_name: str
    match_score: int
    similarity: float
    recommendation: str
    match_analysis: str

## 岗位匹配筛选申请条件
class ScreeningPositionRequest(BaseModel):
    position_id: int
    top_n: Optional[int]
    min_education: Optional[str]
    max_work_years: Optional[int]
    required_skills: Optional[list]
    custom_condition: str



## 更改简历是否通过
class ResumePassOrNotRequest(BaseModel):
    is_pass: str
    resume_id: int



## 根据岗位id
class ScreeningSettingRequest(BaseModel):
    position_id: str
    top_n: Optional[int]
    min_education: Optional[str]
    max_work_years: Optional[int]
    required_skills: Optional[list]


## 自定义筛选申请条件
class ScreeningCustomRequest(BaseModel):
    custom_condition: str
    top_n: Optional[int]
    min_education: Optional[str]
    max_work_years: Optional[int]
    required_skills: Optional[list]

