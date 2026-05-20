from fastapi import APIRouter, Depends, HTTPException, Query, Request,UploadFile, File, Form,Body
from app.db.database import get_db
from app.schemas.interview_recordings import RecordingTranscriptEdit, RecordingsListResponse, RecordingsResponse, UploadRecordingRequest
from sqlalchemy.ext.asyncio import AsyncSession
import uuid,os,dotenv,sys, io
from datetime import datetime,date
from langchain_openai import ChatOpenAI

from app.services.recording_service import delete_recordings_by_id, get_all_recordings_pages, get_all_recordings_pages_for_summary, get_recordings_detail_audio, get_recordings_detail_by_id, get_recordings_status_by_id, get_recordings_transcript_by_id, start_recording_to_text_from_minio, update_recordings_transcript_by_id, upload_recording_to_minio

from app.utils.response import success_response


router = APIRouter(prefix="/api/v1/recordings", tags=["录音管理"])


# 上传录音	POST	/api/v1/recordings/upload	上传录音文件
# 获取录音列表	GET	/api/v1/recordings	获取录音列表
# 获取录音详情	GET	/api/v1/recordings/{id}	获取录音详情
# 开始转写	POST	/api/v1/recordings/{id}/transcribe	开始语音转文字
# 获取转写状态	GET	/api/v1/recordings/{id}/status	查询转写状态
# 获取文字稿	GET	/api/v1/recordings/{id}/transcript	获取文字稿
# 更新文字稿	PUT	/api/v1/recordings/{id}/transcript	编辑文字稿
# 删除录音	DELETE	/api/v1/recordings/{id}	删除录音


#  上传录音到minio，上传后将地址赋值给file_path，使用librosa.get_duration获取录音时长，拼接数据后保存到数据库
#  转文字我用的字节流，也可以使用本地路径或者建立临时文件，但是这两个都有各自的限制
#  获取文字稿时，先检查是否转换过，若没有转过文字，先转文字再输出
#  删除录音的时候需同时删除minio中的文件


@router.post("/upload",summary="上传录音到minio")
async def upload_recording_minio(resume_id: int = Form(...),
                                position_id: int | None = Form(None),
                                interviewer: str | None = Form(None),
                                interview_date: date | None = Form(None),
                                file: UploadFile=(...),db: AsyncSession = Depends(get_db)):
    result = await upload_recording_to_minio(resume_id,position_id,interviewer,interview_date,file,db)
    return result


@router.get("",summary="获取录音列表")
async def get_all_recordings(page: int = Query(1,ge=1,description="页码"),
                      page_size: int = Query(10,ge=1,le=100,description="每页数量"),
                      db: AsyncSession = Depends(get_db)):
    total, items = await get_all_recordings_pages(page,page_size,db)
    return RecordingsListResponse(
        total = total,
        page=page,
        page_size=page_size,
        items=[RecordingsResponse.model_validate(item) for item in items]
    )




@router.get("/listForSummary",summary="获取录音列表")
async def get_all_recordings_listForSummary(page: int = Query(1,ge=1,description="页码"),
                      page_size: int = Query(10,ge=1,le=100,description="每页数量"),
                      db: AsyncSession = Depends(get_db)):
    total, items = await get_all_recordings_pages_for_summary(page,page_size,db)
    return RecordingsListResponse(
        total = total,
        page=page,
        page_size=page_size,
        items=[RecordingsResponse.model_validate(item) for item in items]
    )


@router.get("/{id}",summary="获取录音详情")
async def get_recordings_detail(id: int,request: Request,db: AsyncSession = Depends(get_db)):
    result = await get_recordings_detail_audio(id,db,request)
    return result


@router.post("/{id}/transcribe",summary="开始转写为文字")
async def start_recording_to_text(id: int,db: AsyncSession = Depends(get_db)):
    result = await start_recording_to_text_from_minio(id,db)
    return success_response(message=f"转写id={id}的录音文件成功",data=result)


@router.get("/{id}/status",summary="查询转写状态")
async def get_recordings_status(id: int,db: AsyncSession = Depends(get_db)):
    result = await get_recordings_status_by_id(id,db)
    return success_response(message=f"转写id={id}的转写状态",data=result)


@router.get("/{id}/transcript",summary="获取文字稿")
async def get_recordings_transcript(id: int,db: AsyncSession = Depends(get_db)):
    result = await get_recordings_transcript_by_id(id,db)
    return success_response(message="获取文字稿成功",data=result)


@router.put("/{id}/transcript",summary="编辑文字稿")
async def update_recordings_transcript(id: int,update_data: RecordingTranscriptEdit,db: AsyncSession = Depends(get_db)):
    result = await update_recordings_transcript_by_id(id,update_data,db)
    return success_response(message="修改文字稿成功",data=result)

@router.delete("/{id}",summary="删除录音")
async def delete_recordings(id: int,db: AsyncSession = Depends(get_db)):
    result = await delete_recordings_by_id(id,db)
    return success_response(message="删除成功",data=result)
