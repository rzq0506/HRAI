from decimal import Decimal
from fastapi import HTTPException, UploadFile
from langchain_openai import OpenAI
import librosa
from sqlalchemy import and_, desc
from app.models.interview_evaluation import InterviewEvaluation
from app.models.interview_recording import InterviewRecording
from app.models.interview_summary import InterviewSummary
from app.models.position import JobPosition
from sqlalchemy import select,update,delete
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.resume import Resume
from app.services.position_service import get_position_by_id
from app.services.question_service import parse_llm_result
from app.services.resume_service import get_resume_id
from pydub import AudioSegment

import os,json

from app.services.summary_service import  get_interview_summary_by_recordingid
from app.utils.llm_util import get_llm_client




async def generate_interview_evaluation_by_recording(id: int ,db: AsyncSession):

    """ 根据录音id生成面试评价 """

    query_exist = select(InterviewEvaluation).where(InterviewEvaluation.recording_id == id)
    evaluation_result = await db.execute(query_exist)
    evaluation_exist = evaluation_result.scalar_one_or_none()
    if evaluation_exist:
        return evaluation_exist
    

    summary = await get_interview_summary_by_recordingid(id,db)

    if summary.resume_id:
        resume = await get_resume_id(summary.resume_id,db)
    if summary.recording_id:
        query = select(InterviewRecording).where(InterviewRecording.id == summary.recording_id)
        result = await db.execute(query)
        recording = result.scalar_one_or_none()
    if recording:
        position = await get_position_by_id(db,recording.position_id)


    ## 定义提示词参数
    with open("app\\prompt\\interview_evaluation.txt","r",encoding="utf-8") as f:
        prompt =  f.read()
    with open("app\\prompt\\interview_evaluation2.txt","r",encoding="utf-8") as g:
        prompt2 =  g.read()

    ## 判断岗位和简历的赋值信息
    prompt_param = await genetara_evaluation_prompt(summary,resume,position)

    prompt = prompt.format(**prompt_param)
    prompt_total = prompt + "" + prompt2
    print("------------------------")
    print(prompt_total)
    print("------------------------")

    llm_client =  await get_llm_client()

    response = await llm_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt_total}],
        max_tokens=1024,    
        temperature=0.3,   
        timeout=15          
    )
    response = response.choices[0].message.content.strip()
    print(response)

    # response = llm_client.invoke(input = prompt_total)
    json_data = parse_llm_result(response)



    scores = json_data.get("scores", {})
    
    # 创建 InterviewEvaluation 实例
    interview_evaluation = await create_interview_evaluation(summary,json_data,scores)

    db.add(interview_evaluation)
    await db.commit()
    await db.refresh(interview_evaluation)

    return interview_evaluation



async def create_interview_evaluation(summary: InterviewSummary,json_data: json,scores: json):
    """ 格式化InterviewEvaluation类 """
    total_score,suggestion = await calculate_scores(json_data)
    evaluation = InterviewEvaluation(
        # 关联ID
        resume_id=summary.resume_id,
        recording_id=summary.recording_id,
        summary_id=summary.id,
        professional_score=scores.get("professional", {}).get("score", 0),
        professional_comment=scores.get("professional", {}).get("comment", ""),
        logic_score=scores.get("logic", {}).get("score", 0),
        logic_comment=scores.get("logic", {}).get("comment", ""),
        communication_score=scores.get("communication", {}).get("score", 0),
        communication_comment=scores.get("communication", {}).get("comment", ""),
        learning_score=scores.get("learning", {}).get("score", 0),
        learning_comment=scores.get("learning", {}).get("comment", ""),
        teamwork_score=scores.get("teamwork", {}).get("score", 0),
        teamwork_comment=scores.get("teamwork", {}).get("comment", ""),
        culture_score=scores.get("culture_fit", {}).get("score", 0),
        culture_comment=scores.get("culture_fit", {}).get("comment", ""),
        total_score=total_score,
        recommendation=suggestion,
        ai_comment=json_data.get("overall_comment", ""),
        key_strengths=json_data.get("key_strengths", []),
        improvement_areas=json_data.get("improvement_areas", []),
        hiring_suggestion=json_data.get("hiring_suggestion", ""),
        hr_comment=None
    )
    return evaluation





## 大模型不等于计算器，算总分有误差
async def calculate_scores(json_data: json):
    """ 计算大模型返回中的总分数 """
    scores = json_data.get("scores", {})
    professional_score=scores.get("professional", {}).get("score", 0)
    logic_score=scores.get("logic", {}).get("score", 0)
    communication_score=scores.get("communication", {}).get("score", 0)
    learning_score=scores.get("learning", {}).get("score", 0)
    teamwork_score=scores.get("teamwork", {}).get("score", 0)
    culture_score=scores.get("culture_fit", {}).get("score", 0)
    total = (professional_score * 0.3 +
         logic_score * 0.2 +
         communication_score * 0.15 +
         learning_score * 0.15 +
         teamwork_score * 0.1 +
         culture_score * 0.1)
    
    if 90 <= total <= 100:
        suggestion = "强烈推荐录用"
    elif 75 <= total <= 89:
        suggestion = "推荐录用"
    elif 60 <= total <= 74:
        suggestion = "可考虑录用"
    elif 0 <= total <= 59:
        suggestion = "不推荐录用"
    else:
        suggestion = "无效分数"



    return round(total, 2),suggestion

    


async def genetara_evaluation_prompt(summary: InterviewSummary,resume: Resume,position: JobPosition):
    """ 生成提示词参数 """
    prompt_param = {
        "candidate_name": resume.candidate_name,
        "position_name": position.position_name,
        "requirements": position.requirements,
        "summary_overview": summary.summary_overview,
        "key_qa_text": summary.key_qa,
        "technical_skills": summary.technical_skills,
        "soft_skills": summary.soft_skills,
        "highlights": summary.highlights,
        "concerns": summary.concerns
    }
    return prompt_param










async def get_interview_evaluation_by_resume_id(resume_id: int,db: AsyncSession):
    query = select(InterviewEvaluation).where(InterviewEvaluation.resume_id == resume_id).order_by(desc(InterviewEvaluation.created_at)).limit(1)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def update_interview_evaluation_by_hr(id: int,hr_comment: str,db: AsyncSession):
    query = select(InterviewEvaluation).where(InterviewEvaluation.id == id)
    result = await db.execute(query)
    evaluation = result.scalar_one_or_none()
    if not evaluation:
        return None
    evaluation.hr_comment = hr_comment
    await db.commit()
    await db.refresh(evaluation)
    return evaluation


async def get_interview_evaluation_history_by_resume_id(resume_id: int,db: AsyncSession):
    query = select(InterviewEvaluation).where(InterviewEvaluation.resume_id == resume_id)
    result = await db.execute(query)
    evaluations = result.scalars().all()
    return evaluations
    