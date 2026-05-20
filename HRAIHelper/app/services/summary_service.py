
from fastapi import HTTPException, UploadFile
from langchain_openai import OpenAI
import librosa
from sqlalchemy.orm import Session
from sqlalchemy import and_, desc
from app.models.interview_recording import InterviewRecording
from app.models.interview_summary import InterviewSummary
from sqlalchemy import select,update,delete
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.interview_summary import GenerateInterviewSummaryResponse
from app.services.position_service import get_position_by_id
from app.services.question_service import parse_llm_result
from app.services.recording_service import get_recordings_detail_by_id
from app.services.resume_service import get_resume_id
from pydub import AudioSegment

import os,json,re

from app.utils.llm_util import get_llm_client




# 面试摘要基本完成
# 根据录音生成摘要：转成文字后，获取recording详情，获取提示词参数后格式化提示词，将提示词给大模型调用（长文本分块还未操作测试），存库
#     这里还是注意提示词操作，可以修改提示词为占位符或者将提示词分为两个文本然后赋值
# 面试摘要页面上部应为转文字成功后的面试录音信息，重新生成摘要我选择获取录音id后删除原摘要信息后重新执行生成操作



## 根据录音id生成摘要
async def genereate_interview_summary_by_recording(id: int,db: AsyncSession):

    """ 根据录音id生成面试摘要 """

    ## 根据id获取recording的详情
    ## 定义提示词参数
    ## 格式化提示词参数
    ## 将提示词给大模型生成摘要
    ## 将摘要格式化,存入数据库显示

    query_exist = select(InterviewSummary).where(InterviewSummary.recording_id == id)
    result_exist = await db.execute(query_exist)
    exist_summary = result_exist.scalar_one_or_none()
    if exist_summary:
        return exist_summary


    recordings = await get_recordings_detail_by_id(id,db)

    ## 定义提示词参数
    with open("app\\prompt\\interview_summary.txt","r",encoding="utf-8") as f:
        prompt =  f.read()
    with open("app\\prompt\\interview_summary2.txt","r",encoding="utf-8") as g:
        prompt2 =  g.read()

    resume = await get_resume_id(recordings.resume_id,db)
    if recordings.position_id:
        position = await get_position_by_id(db,recordings.position_id)
        prompt_param = await generate_prompt_summary_position(position.position_name,resume.candidate_name,recordings)
    else:
        prompt_param = await generate_prompt_summary_position(None,resume.candidate_name,recordings)

    prompt = prompt.format(**prompt_param)
    prompt_total = prompt + "" + prompt2
    
    llm_client = await get_llm_client()


    response = await llm_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt_total}],
        max_tokens=1024,    # 最大token
        temperature=0.3,    # 设置温度
        timeout=15          #超时保护
    )
    response = response.choices[0].message.content.strip()
    print(response)

    # response = llm_client.invoke(input = prompt_total)
    
    result = extract_and_clean_json(response)
    json_data = parse_llm_result(result)
    generate_resp = GenerateInterviewSummaryResponse(**json_data)

    interview_summary = InterviewSummary(
        recording_id=id,
        resume_id=recordings.resume_id,
        summary_overview=generate_resp.summary_overview,
        
        # List/对象 → 转 JSON 存入数据库
        key_qa= [qa.model_dump() for qa in generate_resp.key_qa] if generate_resp.key_qa else None,
        technical_skills=generate_resp.technical_skills,
        soft_skills=generate_resp.soft_skills,
        
        # List → 转字符串存入数据库
        highlights="\n".join(generate_resp.highlights) if generate_resp.highlights else None,
        concerns="\n".join(generate_resp.concerns) if generate_resp.concerns else None,
        candidate_questions="\n".join(generate_resp.candidate_questions) if generate_resp.candidate_questions else None,
    )


    # 存入数据库
    db.add(interview_summary)
    await db.commit()
    await db.refresh(interview_summary)  # 刷新数据

    return interview_summary
 


async def generate_prompt_summary_position(position_name: str, candidate_name: str,recording_data: InterviewRecording):
    """ 生成摘要提示词参数 """
    prompt_param = {
        "candidate_name": candidate_name,
        "position_name": position_name,
        "duration": recording_data.duration / 60,
        "transcript": recording_data.transcript
    }
    return prompt_param


def extract_and_clean_json(llm_response: str) -> str:
    """
    清洗大模型返回内容：
    1. 去掉所有脏前缀（谢谢！请注意...）
    2. 提取 {} 之间的标准 JSON
    3. 修复乱码字符
    4. 返回干净 JSON 字符串
    """
    if not llm_response:
        return ""

    # 1. 替换乱码（�� 这类编码错误）
    text = llm_response.replace("�", "")

    # 2. 正则提取第一个完整 JSON 块
    json_pattern = r"\{[\s\S]*\}"
    match = re.search(json_pattern, text)
    if not match:
        return ""

    json_str = match.group(0).strip()

    # 3. 清理多余空行、空格（可选）
    json_str = re.sub(r"\n{3,}", "\n\n", json_str)

    return json_str




async def get_interview_summary_by_recordingid(recording_id: int,db: AsyncSession):
    """ 根据录音id获取摘要 """
    query = select(InterviewSummary).where(InterviewSummary.recording_id == recording_id)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def get_interview_summary_by_id(id: int,db: AsyncSession):
    """根据id获取面试摘要 """
    query = select(InterviewSummary).where(InterviewSummary.id == id)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def get_interview_summary_by_resume_id(resume_id: int,db: AsyncSession):
    """ 根据简历id获取摘要 """
    query = select(InterviewSummary).where(InterviewSummary.resume_id == resume_id).order_by(desc(InterviewSummary.created_at))
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def update_interview_summary_by_id(id: int,update_data: GenerateInterviewSummaryResponse, db: AsyncSession):
    """ 根据id修改面试摘要 """
    summary = await get_interview_summary_by_id(id,db)
    if not summary:
        raise HTTPException(status_code=404, detail="面试摘要不存在")

    summary.summary_overview=update_data.summary_overview
    # list转换
    # summary.key_qa= [qa.model_dump() for qa in update_data.key_qa] if update_data.key_qa else None
    # summary.technical_skills=update_data.technical_skills
    # summary.soft_skills=update_data.soft_skills
    # summary.highlights="\n".join(update_data.highlights) if update_data.highlights else None
    # summary.concerns="\n".join(update_data.concerns) if update_data.concerns else None
    # summary.candidate_questions="\n".join(update_data.candidate_questions) if update_data.candidate_questions else None

    await db.commit()
    await db.refresh(summary)
    return summary



async def delete_summary_by_id(id: int,db: AsyncSession):
    """ 根据id删除面试摘要记录 """
    delete_query = delete(InterviewSummary).where(InterviewSummary.id == id)
    result = await db.execute(delete_query)
    await db.commit()


async def re_genereate_interview_summary_by_id(id: int,db: AsyncSession):
    """ 根据id重新生成面试摘要 先删除面试摘要，再重新生成存入"""
    summary = await get_interview_summary_by_id(id,db)
    recording_id = summary.recording_id
    await delete_summary_by_id(id,db)
    summary = await genereate_interview_summary_by_recording(recording_id,db)
    return summary





