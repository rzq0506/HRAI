from fastapi import APIRouter, Depends, HTTPException, Query,UploadFile, File, Form,Body
from app.db.database import get_db
from app.schemas.interview_summary import GenerateInterviewSummaryResponse
from sqlalchemy.ext.asyncio import AsyncSession
import uuid,os,dotenv,sys, io
from langchain_openai import ChatOpenAI

from app.services.summary_service import genereate_interview_summary_by_recording, get_interview_summary_by_id, get_interview_summary_by_recordingid, re_genereate_interview_summary_by_id, update_interview_summary_by_id


router = APIRouter(prefix="/api/v1/summaries", tags=["面试摘要"])


# 生成摘要	POST	/api/v1/summaries/generate	从录音生成摘要
# 获取摘要	GET	    /api/v1/summaries/{recordingId}	获取面试摘要
# 更新摘要	PUT	    /api/v1/summaries/{id}	        编辑摘要
# 重新生成	POST	/api/v1/summaries/{id}/regenerate	重新生成摘要


@router.post("/generate",summary="生成摘要")
async def genereate_interview_summary(id: int,db: AsyncSession = Depends(get_db)):
    result = await genereate_interview_summary_by_recording(id,db)
    return result

@router.get("/{recording_id}",summary="获取面试摘要")
async def get_interview_summary(recording_id: int ,db: AsyncSession = Depends(get_db)):
    result = await get_interview_summary_by_recordingid(recording_id,db)
    return result

@router.put("/{id}",summary="编辑摘要")
async def update_interview_summary(id: int,update_data: GenerateInterviewSummaryResponse, db: AsyncSession = Depends(get_db)):
    result = await update_interview_summary_by_id(id,update_data,db)
    return result


@router.post("/{id}/regenerate",summary="重新生成摘要")
async def re_genereate_interview_summary(id: int,db: AsyncSession = Depends(get_db)):
    result = await re_genereate_interview_summary_by_id(id,db)
    return result