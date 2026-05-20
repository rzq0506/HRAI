from fastapi import APIRouter, Depends, HTTPException, Query,UploadFile, File, Form,Body
from app.core.milvus_core import generate_resume_analysis, milvus_select_by_custom, milvus_select_by_jd_or_require
from app.db.database import get_db
from app.schemas.screening import ResumePassOrNotRequest, ScreeningCustomRequest, ScreeningPositionRequest
from app.services import resume_service as crud
from sqlalchemy.ext.asyncio import AsyncSession
import uuid,os,dotenv,sys, io
from langchain_openai import ChatOpenAI



router = APIRouter(prefix="/api/v1/screening", tags=["智能筛选"])


@router.post("/match",summary="根据岗位匹配简历")
async def get_resumes_by_position(request_date: ScreeningPositionRequest,db: AsyncSession = Depends(get_db)):
    result = await milvus_select_by_jd_or_require(request_date,db)
    return result


@router.post("/custom",summary="自定义条件筛选")
async def get_resumes_by_custom(custom_data: ScreeningCustomRequest,db: AsyncSession = Depends(get_db)):
    result = await milvus_select_by_custom(custom_data,db)
    return result


@router.get("/analysis/{resumeId}",summary="获取单份简历匹配分析")
async def analysis_resume(resume_id: int,position_id: int,db: AsyncSession = Depends(get_db)):
    result = await generate_resume_analysis(resume_id,position_id,db)
    return result

@router.post("/batch-mark",summary="批量标记筛选结果")
async def update_resume_status(status_data: ResumePassOrNotRequest,db: AsyncSession = Depends(get_db)):
    #状态：1-待筛选 2-初筛通过 3-面试中 4-已录用 5-已淘汰
    result = await crud.update_status(db,status_data)
    return result




#  根据岗位匹配简历 ： 获取岗位jd和要求   将jd和要求向量化   然后使用milvus相似匹配向量检索  可参考下milvus_test.py   /api/v1/screening/match
#  自定义条件筛选    /api/v1/screening/custom
#   获取单份简历匹配分析  /api/v1/screening/analysis/{resumeId}
#   批量标记筛选结果  ： 这个就是修改简历筛选状态   /api/v1/screening/batch-mark


## intel265k  b860主板  16*2  8000频率c36  1t tlc固态    1500  




