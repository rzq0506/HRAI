from fastapi import HTTPException, UploadFile
from langchain_openai import OpenAI
import librosa
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.models.candidate_comparison import CandidateComparison
from app.models.position import JobPosition
from typing import List, Optional
from sqlalchemy import select,update,delete
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.resume import Resume
from app.schemas.candidate_comparison import  CandidateComparisonData, CandidateComparisonParam, ComparisonAIResponse, InterviewEvaluationParam
from app.services.evaluation_service import get_interview_evaluation_by_resume_id, get_interview_evaluation_history_by_resume_id
from app.services.position_service import get_position_by_id
from app.services.question_service import parse_llm_result
from pydub import AudioSegment


from app.services.summary_service import get_interview_summary_by_resume_id
from app.utils.llm_util import get_llm_client




async def create_candidate_comparison_by_resumes(create_by: int,position_id: int,resume_ids: List[int],db: AsyncSession):
    """ 根据简历和候选人岗位生成候选人对比 """

    query = select(Resume).where(Resume.id.in_(resume_ids))
    result = await db.execute(query)
    resumes = result.scalars().all()

    position = await get_position_by_id(db, position_id)

    with open("app\\prompt\\candidate_comparison.txt","r",encoding="utf-8") as f:
        prompt =  f.read()
    with open("app\\prompt\\candidate_comparison2.txt","r",encoding="utf-8") as g:
        prompt2 =  g.read()


    format_prompt,evaluation_param_list = await generate_candidate_comparison(resumes,position,prompt,db)

    total_prompt = format_prompt + "" + prompt2

    llm_client = await get_llm_client()

    resp = await llm_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": total_prompt}],
        max_tokens=1024,   
        temperature=0.3,    
        timeout=15         
    )
    response = resp.choices[0].message.content.strip()
    print(response)
    # response = llm_client.invoke(input=total_prompt)

    json_data = parse_llm_result(response)

    comparison_resp = ComparisonAIResponse(**json_data)


    # 1. 把 Pydantic 模型 → 字典
    # ai_dict = comparison_resp.model_dump()

    # 2. 构建数据库模型
    comparison = CandidateComparison(
        position_id=position_id,
        resume_ids=resume_ids,
        comparison_data={
            "comparison_summary": comparison_resp.comparison_summary,
            "recommendation": comparison_resp.recommendation.model_dump(),
            "hiring_advice": comparison_resp.hiring_advice
        },
        ai_analysis={
            "candidate_analysis": [item.model_dump() for item in comparison_resp.candidate_analysis]
        },
        ranking={
            "ranking_list": [item.model_dump() for item in comparison_resp.ranking]
        },
        created_by = create_by
    )

    # 3. 存入数据库
    # db.add(comparison)
    # await db.commit()
    # await db.refresh(comparison)  # 刷新获取自增ID

    comparison_param = CandidateComparisonParam(
        position_id=position_id,
        resume_ids=resume_ids,
        comparison_data=comparison.comparison_data,
        ai_analysis=comparison.ai_analysis,
        ranking=comparison.ranking,
        created_by=create_by
    )

    


    resule_data = CandidateComparisonData(comparison=comparison_param,evaluation_list=evaluation_param_list)

    return resule_data


async def generate_candidate_comparison(resumes: List[Resume], position: JobPosition,prompt: str,db: AsyncSession) -> str:
    """
    候选人部分直接构建提示词，然后循环加载后再赋值进去
    """
    # 获取岗位信息
    position_name = position.position_name if position else "未知岗位"
    requirements = position.requirements if position else "无具体要求"
    
    # 验证候选人数量
    candidate_count = len(resumes)
    if candidate_count < 2:
        raise ValueError("至少需要2位候选人才能进行对比分析")
    if candidate_count > 5:
        raise ValueError("最多支持5位候选人进行对比")
    
    # 动态构建候选人信息
    evaluation_param_list = []

    candidates_list = []
    letters = ['A', 'B', 'C', 'D', 'E']
    for idx, resume in enumerate(resumes, start=1):
        letter = letters[idx]
        evaluation = await get_interview_evaluation_by_resume_id(resume.id,db)
        summary = await get_interview_summary_by_resume_id(resume.id,db)
        
        # 构建候选人信息
        info = f"""
候选人{letter} - {resume.candidate_name}：
- 学历：{resume.education} - {resume.school}
- 工作年限：{resume.work_years}年
- 当前职位：{resume.current_position} @ {resume.current_company}
- 技能：{resume.skills}"""
        
        if evaluation:
            info += f"""
- 面试评分：专业{evaluation.professional_score}分、逻辑{evaluation.logic_score}分、沟通{evaluation.communication_score}分、学习{evaluation.learning_score}分、团队{evaluation.teamwork_score}分、文化{evaluation.culture_score}分
- 综合得分：{evaluation.total_score}分
- 面试亮点：{summary.highlights}
- 面试疑虑：{summary.concerns}"""
        
        candidates_list.append(info.strip())


        evaluation_param = InterviewEvaluationParam(
            resume_id = evaluation.resume_id,
            professional_score=evaluation.professional_score,
            logic_score=evaluation.logic_score,
            communication_score=evaluation.communication_score,
            learning_score=evaluation.learning_score,
            teamwork_score=evaluation.teamwork_score,
            culture_score=evaluation.culture_score,
            candidate_name = resume.candidate_name,
            education = resume.education,
            major= resume.major,
            work_years = resume.work_years

        )

        evaluation_param_list.append(evaluation_param)
    
    candidates_section = "\n\n".join(candidates_list)
    
    # 构建完整提示词
    prompt = prompt.format(position_name=position_name,requirements=requirements,candidates_section=candidates_section)
    
    return prompt.strip(),evaluation_param_list







async def save_create_candidate_comparison(comparison_save: CandidateComparisonData,db: AsyncSession):

    comparison = CandidateComparison(
        position_id=comparison_save.comparison.position_id,
        resume_ids=comparison_save.comparison.resume_ids,
        comparison_data=comparison_save.comparison.comparison_data,
        ai_analysis=comparison_save.comparison.ai_analysis,
        ranking=comparison_save.comparison.ranking,
        created_by = comparison_save.comparison.created_by
    )
    
    # position_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="岗位ID")
    # resume_ids: Mapped[list|dict] = mapped_column(JSON, nullable=False, comment="简历ID列表")
    # comparison_data: Mapped[dict|None] = mapped_column(JSON, default=None, comment="对比数据")
    # ai_analysis: Mapped[dict|None] = mapped_column(JSON, default=None, comment="AI分析")
    # ranking: Mapped[dict|None] = mapped_column(JSON, default=None, comment="排名")
    # created_by: Mapped[int|None] = mapped_column(BigInteger, default=None, comment="创建人")
    # created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)


    db.add(comparison)
    await db.commit()
    await db.refresh(comparison) 
    return comparison