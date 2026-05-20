from fastapi import APIRouter, Depends, HTTPException, Query,UploadFile, File, Form,Body
from app.core.milvus_core import  save_interview_question_bank
from app.db.database import get_db
from app.schemas.interview_question import GenerateQuestionRequest, GenerateQuestionResponse, UpdateInterviewQestionRequest
from sqlalchemy.ext.asyncio import AsyncSession
import uuid,os,dotenv,sys, io
from langchain_openai import ChatOpenAI

from app.services.question_service import delete_question_by_id, generate_question_by_condition, update_question_by_id
from app.utils.response import success_response


router = APIRouter(prefix="/api/v1/questions", tags=["面试题生成"])


## 流式输出是一个字一个字推测出来的吗？
# 生成面试题	POST	/api/v1/questions/generate	智能生成面试题
# 获取题目列表	GET	/api/v1/questions	获取题目列表
# 编辑题目	PUT	/api/v1/questions/{id}	编辑题目
# 删除题目	DELETE	/api/v1/questions/{id}	删除题目
# 保存到题库	POST	/api/v1/questions/save-to-bank	保存到题库

@router.post("/generate",summary="生成面试题")
async def generate_interview_question(generate_data: GenerateQuestionRequest , db: AsyncSession = Depends(get_db)): 
    ## 从岗位表中获取jd，然后根据jd塞进去提示词内，然后调用大模型
    result = await generate_question_by_condition(generate_data,db)

    return result



@router.get("",summary="获取题目列表")
async def get_question_list(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(10, ge=1, le=100, description="每页条数"),
    db: AsyncSession = Depends(get_db)):
    pass

@router.put("/{id}",summary="编辑面试题")
async def update_interview_question(id: int,update_data: UpdateInterviewQestionRequest, db: AsyncSession = Depends(get_db)):
    result = await update_question_by_id(id,update_data,db)
    return success_response(message="修改成功",data=result)

@router.delete("/{id}",summary="删除面试题")
async def delete_interview_question(id: int,db: AsyncSession = Depends(get_db)):
    result = await delete_question_by_id(id,db)
    return success_response(message="删除成功",data=result)


@router.post("/save-to-bank",summary="保存到题库")
async def save_interview_question(question_data: GenerateQuestionResponse,db: AsyncSession = Depends(get_db)):
    result = await save_interview_question_bank(question_data)
    return success_response(message="保存成功",data=result)
    

## apikey:   sk-f98d31cbb97f493da73e3a303d681eec