
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

## 候选人姓名  手机号  学历  工作年限   当前公司  关联岗位  状态  上传时间 
# 岗位响应
class ResumeResponse(BaseModel):
    id: int
    candidate_name: str
    phone: Optional[str]
    education: Optional[str]
    work_years: Optional[int]
    current_company: Optional[str]
    position_id: Optional[int]
    status: int
    created_at: datetime
    file_name: Optional[str]

    class Config:
        from_attributes = True

    def __init__(self, **data):
        super().__init__(**data)
        # 状态名称映射
        ## 状态：1-待筛选 2-初筛通过 3-面试中 4-已录用 5-已淘汰
        status_map = {1: "待筛选", 2: "初筛通过", 3: "面试中", 4: "已录用", 5: "已淘汰"}
        self.status_name = status_map.get(self.status, "未知")

# 分页响应
class ResumeListResponse(BaseModel):
    total: int
    items: list[ResumeResponse]
    page: int
    page_size: int



## 修改状态和关联岗位
class UpdateResume(BaseModel):
    position_id: Optional[int] = None
    status: Optional[int] = None



## 智能匹配岗位请求体
class IntelligentPositionRequest(BaseModel):
    position_id: Optional[int] = None
    resume_id: Optional[int] = None