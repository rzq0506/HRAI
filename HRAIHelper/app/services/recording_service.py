import io
import tempfile
import uuid

from fastapi import HTTPException, Request, UploadFile
from langchain_openai import OpenAI
import librosa
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.models.interview_recording import InterviewRecording
from sqlalchemy import select,update,delete
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.interview_recordings import RecordingTranscriptEdit, UploadRecordingRequest
from pydub import AudioSegment
from datetime import datetime,date

import os,json

from app.utils.minio_utils import audio_to_text_by_bytes, delete_file_from_minio, download_recording, download_recordings_from_minio, upload_recording


## 需要4个上传字段，position_id resume_id  interviewer interview_date
async def upload_recording_to_minio(resume_id: int,
                                position_id: int   ,
                                interviewer: str  ,
                                interview_date: date  ,
                                file: UploadFile,db: AsyncSession):
    """ 上传录音文件到minio中，同时存入数据库 """
    ## 获取录音的相关路径等
    file_name = file.filename
    file_type = file_name.split(".")[-1].lower()
    if file_type not in ["mp3", "wav", "m4a", "flac"]:
        raise HTTPException(status_code=400, detail="仅支持音频格式")
    
    
    ## 上传录音到minio，保存后获取部分字段
    file_bytes = await file.read()


    ## 2. 把二进制还原成 文件流（关键！解决流为空）
    file_stream = io.BytesIO(file_bytes)

    ## 3. 本地临时保存（用你要的 filename）
    temp_file = f"temp_{uuid.uuid4()}.{file_type}"
    with open(temp_file, "wb") as f:
        f.write(file_bytes)

    
    file_size = len(file_bytes)
    file_path = await upload_recording(file_stream, file.filename, file.content_type)
    duration = await get_audio_duration(file_bytes,file_type)


    ## 解析录音，解析后获取部分字段
    # transcript,message = await audio_to_text_by_bytes(file_bytes)
    # transcript_status = 0
    # transcript_error = None
    # if not transcript:
    #     transcript_status = 3
    #     transcript_error = message
    
    ## 整理保存到数据库
    recordings = InterviewRecording(resume_id=resume_id,
                              position_id=  position_id,
                              file_name=file_name,file_path=file_path,
                              file_type=file_type,file_size=file_size,
                              duration=duration,transcript=None,
                              transcript_status=None,
                              transcript_error=None,
                              interviewer= interviewer,
                              interview_date= interview_date)
    db.add(recordings)
    await db.commit()
    ## 更新返回插入用户
    await db.refresh(recordings)
    return recordings


async def get_audio_duration(file_bytes: bytes, file_ext: str) -> int | None:
    """
    获取录音时长的方法
    """
    with tempfile.NamedTemporaryFile(suffix=f".{file_ext}", delete=False) as tmp_file:
        tmp_file.write(file_bytes)
        tmp_path = tmp_file.name
    
    try:
        # 使用 librosa 获取时长（streaming 模式不加载完整音频到内存）
        duration = librosa.get_duration(path=tmp_path)
        return round(duration, 2)
    finally:
        os.unlink(tmp_path)



async def get_all_recordings_pages(page: int , page_size: int , db: AsyncSession):
    """ 分页获取录音列表 """
    #  创建查询全部
    query = select(InterviewRecording)
    # 查询总数
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    # 分页
    items_query = query.order_by(InterviewRecording.created_at.desc()) \
                       .offset((page - 1) * page_size) \
                       .limit(page_size)
    result = await db.execute(items_query)
    items = result.scalars().all()  # 提取列表
    return total, items





async def get_all_recordings_pages_for_summary(page: int , page_size: int , db: AsyncSession):
    """ 分页获取录音列表 """
    #  创建查询全部
    query = select(InterviewRecording).where(InterviewRecording.transcript_status == 2)
    # 查询总数
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    # 分页
    items_query = query.order_by(InterviewRecording.created_at.desc()) \
                       .offset((page - 1) * page_size) \
                       .limit(page_size)
    result = await db.execute(items_query)
    items = result.scalars().all()  # 提取列表
    return total, items



async def get_recordings_detail_by_id(id: int,db: AsyncSession):
    """ 根据id获取录音详情 """
    query = select(InterviewRecording).where(InterviewRecording.id == id)
    result = await db.execute(query)
    return  result.scalar_one_or_none()


async def get_recordings_detail_audio(id: int,db: AsyncSession,request: Request):
    """ 查看录音 """
    query = select(InterviewRecording).where(InterviewRecording.id == id)
    result = await db.execute(query)
    recording =   result.scalar_one_or_none()
    audio_resp = await download_recording(recording.file_path,request)
    return audio_resp



async def start_recording_to_text_from_minio(id: int,db: AsyncSession):
    """ 从minio中获取文件，然后转为文字 """

    result = await get_recordings_detail_by_id(id,db)
    if result.transcript_status > 0:
        raise HTTPException(status_code=400,detail="已转写或正在转写中")

    file_bytes = await download_recordings_from_minio(result.file_path)
    result_text,result_message = await audio_to_text_by_bytes(file_bytes)
    
    ## 判断是否转写成功
    if not result_text:
        result.transcript_status = 3
        result.transcript_error = result_message
    else:
        result.transcript_status = 2
        result.transcript = result_text

    db.add(result)
    await db.commit()
    await db.refresh(result)  # 刷新数据
    return result


async def get_recordings_status_by_id(id: int,db: AsyncSession):
    """ 根据id获取转写状态 """
    result = await get_recordings_detail_by_id(id,db)
    return result.transcript_status


async def get_recordings_transcript_by_id(id: int,db: AsyncSession):
    """ 根据id获取转写结果 """
    ## 根据id获取数据，然后查询是否转写，如果未转写就转写一次，已转写就返回结果
    result = await get_recordings_detail_by_id(id,db)
    if result.transcript_status > 0:
        return result.transcript
    result = await start_recording_to_text_from_minio(id,db)
    return result.transcript


async def update_recordings_transcript_by_id(id: int,update_data: RecordingTranscriptEdit,db: AsyncSession):
    """ 根据id修改录音转写后的文字 """

    result = await get_recordings_detail_by_id(id, db)
    if not result:
        raise HTTPException(status_code=404, detail="记录不存在")

    result.transcript = update_data.transcript
    db.add(result)
    await db.commit()
    await db.refresh(result)
    return result



async def delete_recordings_by_id(id: int,db: AsyncSession):

    """ 根据id删除录音,同时删除minio中的文件 """
    result = await get_recordings_detail_by_id(id, db)
    minio_result = await delete_file_from_minio(result.file_path)

    query = delete(InterviewRecording).where(InterviewRecording.id == id)
    result = await db.execute(query)
    await db.commit()
    return True
    




