from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.db.database import engine, Base
from app.models import JobPosition
from app.api.v1.position import router as position_router  # 岗位
from app.api.v1.user import router as user_router  # 人员
from app.api.v1.resume import router as resume_router  # 简历管理
from app.api.v1.test import router as test  # 测试
from app.api.v1.screening import router as screening_router  # 智能筛选
from app.api.v1.interview_question import router as interview_router  # 面试题生成
from app.api.v1.interview_recording import router as interview_recording_router  # 录音管理
from app.api.v1.interview_summary import router as interview_summary_router  # 面试摘要
from app.api.v1.interview_evaluation import router as interview_evaluation_router  # 面试评价
from app.api.v1.candidate_comparison import router as candidate_comparison_router  # 候选人对比
import logging,os

app = FastAPI(
    title="HR智能助手API",
    description="企业HR智能助手后端接口",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


## 配置到公网映射
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有域名（公网必备）
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 定义日志打印
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    encoding="utf-8"
)

# 注册路由
app.include_router(test)  # 测试
app.include_router(position_router)  # 岗位
app.include_router(user_router)  # 用户
app.include_router(resume_router)  # 简历
app.include_router(screening_router)  # 智能筛选
app.include_router(interview_router)  # 面试题生成
app.include_router(interview_recording_router)  # 录音管理
app.include_router(interview_summary_router)  # 面试摘要
app.include_router(interview_evaluation_router)  # 面试评价
app.include_router(candidate_comparison_router)  # 候选人对比




# @app.on_event("startup")
# def startup():
#     Base.metadata.create_all(bind=engine)
#     print("✅ 数据库表创建完成")

# @app.get("/")
# def root():
#     return {"message": "HR智能助手API运行中", "docs": "/docs"}