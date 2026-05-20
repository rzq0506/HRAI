

from fastapi import APIRouter, Depends, HTTPException, Query,UploadFile, File, Form
from typing import Optional

from sqlalchemy import select
from app.core.milvus_core import  get_resume_from_milvus, save_content_to_milvus
from app.db.database import get_db
from app.models.interview_recording import InterviewRecording
from app.schemas.resume import ResumeListResponse, ResumeResponse
from app.services import resume_service as crud
from sqlalchemy.ext.asyncio import AsyncSession
import uuid,os,dotenv,sys, io
from datetime import datetime
from langchain_openai import ChatOpenAI

from app.services.question_service import parse_llm_result
from app.utils.file_load_utils import extract_docx_text
from app.utils.llm_util import get_llm_client
from app.utils.minio_utils import  audio_to_text_by_bytes, test_audio, upload_recording, upload_to_minio
from app.utils.response import success_response

import logging

router = APIRouter(prefix="/api/v1/test", tags=["test管理"])


PROMPT_RESUME = """
请从以下简历文本中提取结构化信息，以JSON格式返回：

简历内容：
{resume_text}

请严格按以下JSON格式返回，如果某字段无法提取则填null：
{{
    "candidate_name": "姓名",
    "phone": "手机号",
    "email": "邮箱",
    "education": "最高学历(博士/硕士/本科/大专)",
    "school": "毕业院校",
    "major": "专业",
    "work_years": 工作年限数字,
    "current_company": "当前公司",
    "current_position": "当前职位",
    "skills": ["技能1", "技能2"],
    "work_experience": [
        {{
            "company": "公司名",
            "position": "职位",
            "start_date": "开始时间",
            "end_date": "结束时间",
            "description": "工作描述"
        }}
    ],
    "project_experience": [
        {{
            "project_name": "项目名称",
            "role": "担任角色",
            "description": "项目描述"
        }}
    ],
    "education_experience": [
        {{
            "school": "学校",
            "major": "专业",
            "degree": "学历",
            "start_date": "开始时间",
            "end_date": "结束时间"
        }}
    ],
    "resume_summary": "用50字概括该候选人的核心优势"
}}"""


# 接口测试
@router.post("/test_ai", summary="测试接口")
async def upload_resumes(
    file: UploadFile = File(...),
    position_id: int = Form(None),
    auto_parse: str = Form("1"),
    db: AsyncSession = Depends(get_db)
):
    # 1.读取文件
    file_bytes = await file.read()
    ##  由于一个方法中file.read()只能使用一次，所以需要读取二进制转义
    resume_text = extract_docx_text(file_bytes=file_bytes)

    resume_text = resume_text[:50000]    
    

    # resume_prompt = PROMPT_RESUME.format(resume_text=resume_text)
    with open("app\\prompt\\resume_prompt.txt","r",encoding="utf-8") as f:

        resume_prompt = f.read()
        resume_prompt = resume_prompt.format(resume_text=resume_text)

    #  提供大模型
    dotenv.load_dotenv()
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL")
    #  获取大模型
    chat_model = ChatOpenAI(model="gpt-4o-mini", api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)
    ##  大模型这里不能使用await
    response = chat_model.invoke(resume_prompt)
    logging.info(f"大模型返回信息为:{response}")

    return success_response(message="上传成功",data=response)


@router.get("/test_milvus",summary="测试milvus")
async def test_milvus(resume_id: int,db: AsyncSession = Depends(get_db)):
    result = await crud.get_resume_id(resume_id,db)
    save_content_to_milvus(resume_id,result.original_content)

    # result = get_resume_from_milvus(resume_id)
    # return result


@router.get("/get_milvus",summary="获取")
async def get_milvus(resume_id: int,db: AsyncSession = Depends(get_db)):
    result = await crud.get_resume_id(resume_id,db)
    result = get_resume_from_milvus(resume_id)
    return result



# @router.post("/upload_recordings",summary="测试录音上传")
# async def test_upload_recordings(file: UploadFile = File(...)):
#     result = await upload_recording(file)
#     return result



@router.post("/upload_recordings_to_text",summary="测试录音转文字")
async def upload_recordings_to_text(file: UploadFile = File(...)):
    file_bytes = await file.read()
    ext = file.filename.rsplit(".", 1)[1].lower()
    # result = await transcribe_audio("C:\\Users\\24102902\\Desktop\\py\\测试录音.m4a")
    # result = await test_audio()
    result = await audio_to_text_by_bytes(file_bytes)
    return result



from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_text_splitters import RecursiveCharacterTextSplitter
@router.get("/test/langtext",summary="测试长文本")
async def test_lang_text(record_id: int,db: AsyncSession = Depends(get_db)):


    query_record = select(InterviewRecording).where(InterviewRecording.id == record_id)
    result_record = await db.execute(query_record)
    recording = result_record.scalar_one_or_none()

    # 1. 文本分块
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=3000,
        chunk_overlap=200
    )
    chunks = text_splitter.split_text(recording.transcript)

    # 2. 每块提取关键信息
    chunk_summaries = []
    for chunk in chunks:
        summary = await extract_chunk_summary(chunk)
        chunk_summaries.append(summary)

    # 3. 汇总所有块的信息
    final_summary = await consolidate_summaries(chunk_summaries)
    return final_summary



async def extract_chunk_summary(chunk: str):
    with open("app\\prompt\\interview_summary3.txt","r",encoding="utf-8") as f:
        template_prompt = f.read()

    prompt_total = template_prompt.format(chunk=chunk)

    llm_client = await get_llm_client()
    response = await llm_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt_total}],
        max_tokens=1024,    # 最大token,这个token跟chunk_size有没有关系
        temperature=0.3,    # 设置温度
        timeout=15          #超时保护
    )

    return response.choices[0].message.content.strip()






# 把所有小块摘要拼在一起
async def consolidate_summaries(chunk_summaries):
    # 1. 合并所有分块总结
    all_text = "\n".join(chunk_summaries)

    # 2. 提示词（去掉注释，避免模型混乱）
    prompt_template = """
你是专业的面试总结助手。
下面是面试记录的所有分块总结，请你合并、去重、梳理逻辑，生成一份完整的最终总结。

所有分块总结：
{all_summaries}

请严格按照以下JSON格式返回，不要多余内容，不要解释，只返回JSON：
{{
    "summary_overview": "面试整体概述（150-200字，包含面试氛围、候选人整体表现等）",
    "key_qa": [
        {{
            "question": "面试官提出的重要问题（没有则为空）",
            "answer_summary": "回答要点概述（100字以内）",
            "answer_quality": "优秀/良好/一般/较差"
        }}
    ],
    "technical_skills": ["技术标签1","技术标签2"],
    "soft_skills": ["软技能1","软技能2"],
    "highlights": ["亮点1","亮点2"],
    "concerns": ["疑虑1","疑虑2"],
    "candidate_questions": ["问题1","问题2"]
}}

没有内容的字段填空字符串或空数组，不要编造。
"""

    # 3. 创建 Prompt
    prompt = PromptTemplate(
        input_variables=["all_summaries"],
        template=prompt_template
    )
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.3,
        max_tokens=1024,
        timeout=15,
        api_key="sk-6xfjhKptEcSs2qhGFnDILGZt2wxLB0d9swEip74PNUJS2I34", 
        base_url="https://api.openai-proxy.org/v1"
    )

    chain = prompt | llm | StrOutputParser()
    result = await chain.ainvoke({"all_summaries": all_text})
    json_data = parse_llm_result(result)
    return json_data


