from fastapi import APIRouter, Depends, HTTPException, Query,UploadFile, File, Form,Body
from app.db.database import get_db
from app.models.candidate_comparison import CandidateComparison
from app.schemas.candidate_comparison import CandidateComparisonData, CreateComparisonRequest
from sqlalchemy.ext.asyncio import AsyncSession
import uuid,os,dotenv,sys, io
from langchain_openai import ChatOpenAI

from app.services.comparison_service import create_candidate_comparison_by_resumes, save_create_candidate_comparison


router = APIRouter(prefix="/api/v1/comparison", tags=["候选人对比"])



# 创建对比	POST	/api/v1/comparison/create	创建候选人对比
# 获取对比结果	GET	/api/v1/comparison/{id}	获取对比详情
# AI对比分析	POST	/api/v1/comparison/{id}/analyze	生成AI对比分析
# 导出报告	GET	/api/v1/comparison/{id}/export	导出PDF报告
# 对比历史	GET	/api/v1/comparison/history	获取对比历史列表







@router.post("/create",summary="创建候选人对比,直接存库，不再调用存库的了")
async def create_candidate_comparison(create_data: CreateComparisonRequest,db: AsyncSession = Depends(get_db)): 
    result = await create_candidate_comparison_by_resumes(create_data.create_by,create_data.position_id,create_data.resume_ids,db)
    return result

@router.get("/{id}",summary="获取对比详情")
async def get_comparison_detail(): 
    pass

@router.post("/{id}/analyze",summary="生成AI对比分析")
async def generate_ai_analysis(): 
    pass

@router.get("/history",summary="获取对比历史列表")
async def get_comparison_history(): 
    pass


@router.post("/save",summary="保存对比结果")
async def save_candidate_comparison(comparison_save: CandidateComparisonData,db: AsyncSession = Depends(get_db)): 
    result = await save_create_candidate_comparison(comparison_save,db)
    return result

