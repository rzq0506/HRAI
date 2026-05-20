from fastapi import APIRouter, Depends, HTTPException, Query,UploadFile, File, Form,Body
from app.db.database import get_db
from sqlalchemy.ext.asyncio import AsyncSession
import uuid,os,dotenv,sys, io
from langchain_openai import ChatOpenAI

from app.services.evaluation_service import generate_interview_evaluation_by_recording, get_interview_evaluation_by_resume_id, get_interview_evaluation_history_by_resume_id, update_interview_evaluation_by_hr


router = APIRouter(prefix="/api/v1/evaluations", tags=["面试评价"])


# 生成评价	    POST	/api/v1/evaluations/generate	AI生成面试评价
# 获取评价	    GET	    /api/v1/evaluations/{resumeId}	获取候选人评价
# HR补充评价	PUT 	/api/v1/evaluations/{id}/hr-comment	添加HR评价
# 评价历史	    GET	    /api/v1/evaluations/history/{resumeId}	获取评价历史



# 面试评价基本完成
# 面试评价中关于计算，大模型不等于计算器，如果想进行逻辑计算，
#     定义计算逻辑在prompt中会计算不准确，分数需要我们自己计算后然后再赋值进去，或者可以做一个工具类调用，我是重新计算后再赋值


# https://pan.baidu.com/s/1SmGCnNT88vCm8omWtERpqg?pwd=6666#list/path=%2F





@router.post("/generate",summary="AI生成面试评价")
async def generate_interview_evaluation(id: int,db: AsyncSession = Depends(get_db)): 
    result = await generate_interview_evaluation_by_recording(id,db)
    return result


@router.get("/{resume_id}",summary="获取候选人评价")
async def get_interview_evaluation(resume_id: int,db: AsyncSession = Depends(get_db)): 
    result = await get_interview_evaluation_by_resume_id(resume_id,db)
    return result

@router.put("/{id}/hr-comment",summary="添加HR评价")
async def update_interview_evaluation(id: int,hr_comment: str,db: AsyncSession = Depends(get_db)): 
    result = await update_interview_evaluation_by_hr(id,hr_comment,db)
    return result

@router.get("/history/{resumeId}",summary="获取评价历史")
async def get_interview_evaluation_history(resume_id: int,db: AsyncSession = Depends(get_db)): 
    result = await get_interview_evaluation_history_by_resume_id(resume_id,db)
    return result