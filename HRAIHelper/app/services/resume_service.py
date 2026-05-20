from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.core.milvus_core import delete_resume_milvus_data, save_content_to_milvus
from app.models.interview_summary import InterviewSummary
from app.models.position import JobPosition
from app.models.resume import Resume
from typing import Optional
from sqlalchemy import select,update,delete
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import UploadFile
from app.schemas.resume import IntelligentPositionRequest, ResumeListResponse, ResumeResponse, UpdateResume
import uuid,os,dotenv,io
from langchain_openai import ChatOpenAI
from datetime import datetime

from app.schemas.screening import ResumePassOrNotRequest

from app.services.question_service import parse_llm_result
from app.utils.file_load_utils import extract_docx_text
from app.utils.llm_util import get_llm_chat_client, get_llm_client
from app.utils.minio_utils import ZipStreamWriter, download_from_minio, get_minio_client, upload_to_minio
from typing import List
import logging,re,json
import urllib.parse





## 获取简历列表
async def get_resume_list(db: AsyncSession,  page: int = 1,page_size: int = 10,candidate_name: Optional[str] = None,
    position_id: Optional[str] = None,work_years: Optional[str] = None,education: Optional[str] = None,status: Optional[int] = None
):
    """获取简历列表（分页+筛选）"""
    #  创建查询
    query = select(Resume).where(Resume.is_deleted == 0)

    # 筛选条件
    if candidate_name:
        query = query.where(Resume.candidate_name.like(f"%{candidate_name}%"))
    if position_id:
        query = query.where(Resume.position_id == position_id)
    if work_years:
        query = query.where(Resume.work_years == work_years)
    if education:
        query = query.where(Resume.education == education)
    if status:
        query = query.where(Resume.status == status)

    # 查询总数
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    # 分页
    items_query = query.order_by(Resume.created_at.desc()) \
                       .offset((page - 1) * page_size) \
                       .limit(page_size)
    result = await db.execute(items_query)
    items = result.scalars().all()  # 提取列表
    return total, items










## 上传文件
async def upload_resumes(file: UploadFile,position_id: int ,
    auto_parse: str ,db: AsyncSession 
):
    
    """ 上传文件，是否解析的选项暂未使用 """
    # 1.读取文件
    file_bytes = await file.read()
    filename = file.filename
    # 获取文件类型标识，如果没有就使用万能标识
    content_type = file.content_type or "application/octet-stream"
    file_size = len(file_bytes)

    # 2.生成唯一文件名
    unique_filename = f"{uuid.uuid4().hex}_{filename}"
    file_type = filename.split(".")[-1].lower()

    # 3.上传到minio
    minio_path = upload_to_minio(file_bytes,unique_filename,content_type)

    ##  由于一个方法中file.read()只能使用一次
    # 调用直接获取文档内容的方法，后续需补齐根据后缀名选择方法
    resume_text = extract_docx_text(file_bytes=file_bytes,file_type=file_type)

    # 4.简历解析 app\prompt\resume_prompt.txt
    with open("app\\prompt\\resume_prompt.txt","r",encoding="utf-8") as f:

        resume_prompt = f.read()
        resume_prompt = resume_prompt.format(resume_text=resume_text)
    

    # 便宜的大模型
    # chat_model = await get_llm_client()
    # response = chat_model.invoke(resume_prompt)

    chat_model = await get_llm_client()
    response1 = await chat_model.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": resume_prompt}],
        max_tokens=1024,   
        temperature=0.3,    
        timeout=15          # 超时保护
    )
    re1 = response1.choices[0].message.content.strip()
    print(re1)
    ##  大模型这里不能使用await
    # response = chat_model.chat.completions.create(messages=[{"role": "user", "content": resume_prompt}])
    # response = chat_model.invoke(resume_prompt)
    # response = response.content
    logging.info(f"大模型返回信息为:{re1}")

    # resume_json = json.loads(json_str)
    from app.services.question_service import parse_llm_result
    resume_json = parse_llm_result(re1)

    resume = Resume(
        # AI解析出来的字段
        candidate_name=resume_json.get("candidate_name"),
        phone=resume_json.get("phone"),
        email=resume_json.get("email"),
        education=resume_json.get("education"),
        school=resume_json.get("school"),
        major=resume_json.get("major"),
        work_years=resume_json.get("work_years"),
        current_company=resume_json.get("current_company"),
        current_position=resume_json.get("current_position"),
        skills=resume_json.get("skills"),
        work_experience=resume_json.get("work_experience"),
        project_experience=resume_json.get("project_experience"),
        education_experience=resume_json.get("education_experience"),
        resume_summary=resume_json.get("resume_summary"),

        # 文件相关字段
        original_content=resume_text,
        file_path=minio_path,
        file_name=filename,
        file_type=file_type,
        file_size=file_size,

        # 业务字段
        position_id=position_id,
        status=1,          # 待筛选
        parse_status=2,     # 解析成功
        is_deleted=0,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )


    db.add(resume)
    await db.commit()
    await db.refresh(resume)

    ## 解析存入milvus中
    save_content_to_milvus(resume.id,resume.original_content)

    # 5.存入数据库
    return resume_json


## 根据id获取简历详情
async def get_resume_id(resume_id: int ,db: AsyncSession ):

    """ 根据id获取简历详情 """

    query = select(Resume).where(Resume.id == resume_id)
    result = await db.execute(query)
    return result.scalar_one_or_none()


## 下载文件
async def download_file_by(resume_id: int ,db: AsyncSession ):

    """ 下载文件 """
    resumes = await get_resume_id(resume_id,db)
    result = await download_from_minio(resumes.file_path,resumes.file_name)
    return result


## 删除简历  由于是软删除，所以不用清空minio中的附件,但是需要清空milvus中的数据，不然后面会有影响
async def delete_resume_by_id(resume_id: int ,db: AsyncSession ):

    """ 删除简历  由于是软删除，所以不用清空minio中的附件 """
    
    update_sql = update(Resume).where(Resume.id == resume_id).values(is_deleted = 1)
    result = await db.execute(update_sql)
    await db.commit()

    idx = [resume_id]
    await delete_resume_milvus_data(idx)

    return await get_resume_id(resume_id,db)


## 批量删除
async def delete_resume_by_batch(resumes: List[int] ,db: AsyncSession ):

    """ 批量删除,只修改值，不删除关联数据 """

    update_sql = update(Resume).where(Resume.id.in_(resumes)).values(is_deleted = 1)
    result = await db.execute(update_sql)
    await db.commit()

    await delete_resume_milvus_data(resumes)

    return True






## 批量下载
async def batch_download_resumes_streaming(resume_ids: List[int], db: AsyncSession):
    """
    批量下载简历（流式打包），打包成 ZIP 文件
    """
    try:
        zip_writer = ZipStreamWriter()
        
        for resume_id in resume_ids:
            # 获取简历信息
            resume = await get_resume_id(resume_id, db)
            if not resume:
                continue
            
            try:
                # 从 MinIO 获取文件对象
                response = await get_minio_client(resume.file_path)
                
                # 读取文件内容
                file_content = response.read()
                response.close()
                response.release_conn()
                
                # 添加到 ZIP
                zip_writer.add_file(resume.file_name, file_content)
                
            except Exception as e:
                print(f"下载文件 {resume.file_name} 失败: {e}")
                continue
        
        # 完成打包
        zip_data = zip_writer.finalize()
        
        # 生成 ZIP 文件名（包含时间戳）
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_filename = f"resumes_{timestamp}_{len(resume_ids)}files.zip"
        zip_filename_encoded = urllib.parse.quote(zip_filename)
        
        return StreamingResponse(
            io.BytesIO(zip_data),
            media_type="application/zip",
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{zip_filename_encoded}"
            }
        )
        
    except Exception as e:
        raise Exception(f"批量下载失败：{str(e)}")
    



async def update_status_position(db: AsyncSession,resume_id: int,update_data: UpdateResume):

    """ 修改简历状态和关联岗位 """

    query = update(Resume).where(Resume.id == resume_id).values(**update_data.model_dump(
            exclude_unset=True,  ## 设置不为空的不修改
            exclude_none=True))
    result = await db.execute(query)
    await db.commit()
    # await db.refresh(result)
    response = await get_resume_id(resume_id,db)
    return response


#状态：1-待筛选 2-初筛通过 3-面试中 4-已录用 5-已淘汰
async def update_status(db: AsyncSession,status_data: ResumePassOrNotRequest):

    """ 点击通过或者不通过修改简历状态 """

    if status_data.is_pass == "通过":
        sta = 2
    else:
        sta = 5
    query = update(Resume).where(Resume.id == status_data.resume_id).values(status = sta)
    result = await db.execute(query)
    await db.commit()
    # await db.refresh(result)
    response = await get_resume_id(status_data.resume_id,db)
    return response



async def get_position_name_by_id(id: int,db: AsyncSession):
    query = select(Resume).where(Resume.id == id)
    result = await db.execute(query)
    resume = result.scalar_one_or_none()
    if not resume.position_id:
        return "未填写"
    
    query_position = select(JobPosition).where(JobPosition.id == resume.position_id)
    result_position = await db.execute(query_position)
    position = result_position.scalar_one_or_none()
    return position.position_name





async def intelligent_position_matching_by_id(id: int,db: AsyncSession):
    ## 根据resumeid查询简历详情
    ## 查询出所有的岗位
    ## 根据简历详情中的学历、专业、工作年限、技能匹配适合的岗位，返回岗位的id
    ## 将返回的岗位名在页面上显示，也可以直接赋值给岗位

    query_resume = select(Resume).where(Resume.id == id)
    result_resume = await db.execute(query_resume)
    resume = result_resume.scalar_one_or_none()

    query_all = select(JobPosition).where(JobPosition.is_deleted == 0)
    result_all = await db.execute(query_all)
    position_all = result_all.scalars().all()

    with open("app\\prompt\\resume_match_position.txt","r",encoding="utf-8") as f:
        resume_prompt = f.read()



    resume_position_list = []
    for idx, position in enumerate(position_all, start=1):
        # 构建所有岗位
        info = f"""
- 第{idx}个岗位id：{position.id}
- 第{idx}个岗位名称：{position.position_name}
- 第{idx}个核心要求：{position.requirements}
"""     
        resume_position_list.append(info.strip())
    resume_position_section = "\n\n".join(resume_position_list)

    prompt_param = {
        "education": resume.education,
        "major": resume.major,
        "work_years": resume.work_years,
        "skills": resume.skills,
        "resume_position_section":resume_position_section
    }
    resume_prompt = resume_prompt.format(**prompt_param)
    
    llm_client = await get_llm_client()
    response1 = await llm_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": resume_prompt}],
        max_tokens=1024,    
        temperature=0.3,   
        timeout=15          # 超时保护
    )
    re1 = response1.choices[0].message.content.strip()
    print(re1)
    # json_data = parse_llm_result(re1)
    return re1


    