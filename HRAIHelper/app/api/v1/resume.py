
from fastapi import APIRouter, Depends, HTTPException, Query,UploadFile, File, Form,Body
from typing import Optional
from app.db.database import get_db
from app.schemas.resume import IntelligentPositionRequest, ResumeListResponse, ResumeResponse, UpdateResume
from app.services import resume_service as crud
from sqlalchemy.ext.asyncio import AsyncSession
import uuid,os,dotenv,sys, io
from langchain_openai import ChatOpenAI

from app.utils.response import success_response
from typing import List




router = APIRouter(prefix="/api/v1/resumes", tags=["简历管理"])


@router.get("",summary="获取简历主页面", response_model=ResumeListResponse)
async def get_resumes(page: int = Query(1,ge=1,description="页码"),
                      page_size: int = Query(10,ge=1,le=100,description="每页数量"),
                      candidate_name: Optional[str] = Query(None,description="候选人姓名"),
                      position_id: Optional[int] = Query(None,description="关联岗位id"),
                      work_years: Optional[str] = Query(None,description="工作年限"),
                      education: Optional[str] = Query(None,description="学历"),
                      status: Optional[int] = Query(None,description="状态"),
                      db: AsyncSession = Depends(get_db)
                      ):
    total,items = await crud.get_resume_list(db,page,page_size,candidate_name,position_id,work_years,education,status)
    return ResumeListResponse(
        total = total,
        page=page,
        page_size=page_size,
        items=[ResumeResponse.model_validate(item) for item in items]
    )



@router.get("/listForEvaluation",summary="获取评价的候选人，需要先有摘要才展示", response_model=ResumeListResponse)
async def get_resumes(page: int = Query(1,ge=1,description="页码"),
                      page_size: int = Query(10,ge=1,le=100,description="每页数量"),
                      candidate_name: Optional[str] = Query(None,description="候选人姓名"),
                      position_id: Optional[int] = Query(None,description="关联岗位id"),
                      work_years: Optional[str] = Query(None,description="工作年限"),
                      education: Optional[str] = Query(None,description="学历"),
                      status: Optional[int] = Query(None,description="状态"),
                      db: AsyncSession = Depends(get_db)
                      ):
    total,items = await crud.get_resume_list(db,page,page_size,candidate_name,position_id,work_years,education,status)
    return ResumeListResponse(
        total = total,
        page=page,
        page_size=page_size,
        items=[ResumeResponse.model_validate(item) for item in items]
    )





    

@router.post("/upload",summary="上传文件到minio")
async def upload_resumes(
    file: UploadFile = File(...),
    position_id: int = Form(None),
    auto_parse: str = Form("1"),
    db: AsyncSession = Depends(get_db)
):
    resume_json = await crud.upload_resumes(file,position_id,auto_parse,db)
    
    return success_response(message="上传成功",data=resume_json)


@router.get("/{resume_id}",summary="根据id获取详情")
async def get_detail_by_id(resume_id: int, db: AsyncSession = Depends(get_db)):
    result = await crud.get_resume_id(resume_id,db)
    return success_response(message="查询成功",data=result)



@router.get("/download/{resume_id}",summary="下载文件")
async def download_file(resume_id: int, db: AsyncSession = Depends(get_db)):
    result = await crud.download_file_by(resume_id,db)
    return result


@router.post("/batch-download",summary="批量下载文件")
async def download_file(resumes: List[int], db: AsyncSession = Depends(get_db)):
    result = await crud.batch_download_resumes_streaming(resumes,db)
    return result



@router.delete("/{resume_id}",summary="删除简历")
async def delete_resume(resume_id: int,db: AsyncSession = Depends(get_db)):
    result = await crud.delete_resume_by_id(resume_id,db)
    return success_response(message="删除成功",data=result)


@router.post("/batch-delete",summary="批量删除简历")
async def delete_resume(ids: List[int] = Body(...,embed=True),db: AsyncSession = Depends(get_db)):
    result = await crud.delete_resume_by_batch(ids,db)
    return success_response(message="删除成功",data=result)



@router.put("/{resume_id}",summary="修改简历状态和关联岗位")
async def update_resume_status(resume_id: int,
                               update_data: UpdateResume,
                               db: AsyncSession = Depends(get_db)):
    result = await crud.update_status_position(db,resume_id,update_data)
    return success_response(message="修改成功",data=result)



@router.get("/{id}/getPositionName",summary="获取候选人关联的岗位名")
async def get_position_name(id: int,db: AsyncSession = Depends(get_db)):
    result = await crud.get_position_name_by_id(id,db)
    return result




@router.get("/intelligentPositionMatching/{id}",summary="智能匹配岗位")
async def intelligent_position_matching(id: int,db: AsyncSession = Depends(get_db)):
    result = await crud.intelligent_position_matching_by_id(id,db)
    return result