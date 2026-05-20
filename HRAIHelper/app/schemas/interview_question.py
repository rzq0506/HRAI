from datetime import datetime
from pydantic import BaseModel
from typing import Optional, Any


## 面试问题表
class GenerateQuestionRequest(BaseModel):
    position_id: Optional[int] = None
    resume_id: Optional[int] = None
    question_types: list[str]
    difficulty: str
    generate_count: int
    with_answer: Optional[str] = None
    is_saved: Optional[int] = 0


## 生成的面试题返回体
class GenerateQuestionResponse(BaseModel):
    id: Optional[int] = None
    type: str
    difficulty: str
    question: str
    reference_answer: str
    scoring_points: list[str]
    source: str

    ## 转为字符串
    def __str__(self):
        return (
            f"类型：{self.type}\n"
            f"难度：{self.difficulty}\n"
            f"题目：{self.question}\n"
            f"答案：{self.reference_answer}"
        )
    
class GenerateQuestionResponseList(BaseModel):
    questions: list[GenerateQuestionResponse]


# question_content 题目内容
# reference_answer 参考答案
# scoring_points 评分要点
## 修改面试题请求
class UpdateInterviewQestionRequest(BaseModel):
    question_content: str = None
    reference_answer: str = None
    scoring_points: Any = None
    




