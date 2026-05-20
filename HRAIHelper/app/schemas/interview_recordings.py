from datetime import datetime,date
from pydantic import BaseModel
from typing import Optional, Any


## 上传录音
class UploadRecordingRequest(BaseModel):
    position_id: Optional[int] = None
    resume_id: int
    interviewer: str = None
    interview_date: datetime = None



## 列表返回体
class RecordingsResponse(BaseModel):
    id: int
    resume_id: int
    position_id: Optional[int]
    file_name: str
    file_path: str
    file_type: str
    file_size: int
    duration: Optional[int]
    transcript: Optional[str]
    transcript_status: int
    transcript_error: Optional[str]
    interviewer: Optional[str]
    interview_date: Optional[date]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

    def __init__(self, **data):
        super().__init__(**data)
        # 状态名称映射
        ## 状态：1-待筛选 2-初筛通过 3-面试中 4-已录用 5-已淘汰
        transcript_status_map = {1: "待筛选", 2: "初筛通过", 3: "面试中", 4: "已录用", 5: "已淘汰"}
        self.transcript_status_name = transcript_status_map.get(self.transcript_status, "未知")

# 分页响应
class RecordingsListResponse(BaseModel):
    total: int
    items: list[RecordingsResponse]
    page: int
    page_size: int


## 修改转写后的文字
class RecordingTranscriptEdit(BaseModel):
    transcript: str  # 编辑后的文字内容