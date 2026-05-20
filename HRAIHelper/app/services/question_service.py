from langchain_openai import OpenAI
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.models.interview_question import InterviewQuestion
from app.models.position import JobPosition
from sqlalchemy import select,update,delete
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.resume import Resume
from app.schemas.interview_question import GenerateQuestionRequest, GenerateQuestionResponse, GenerateQuestionResponseList, UpdateInterviewQestionRequest
from app.services.position_service import get_position_by_id


import os,json,re

from app.utils.llm_util import get_llm_client


## 根据条件生成面试题
async def generate_question_by_condition(generate_data: GenerateQuestionRequest , db: AsyncSession):
    """ 根据条件生成面试题 """

    if generate_data.position_id:
        position = await get_position_by_id(db,generate_data.position_id)
    if generate_data.resume_id:
        from app.services.resume_service import get_resume_id
        resume = await get_resume_id(generate_data.resume_id,db)
    ## 定义提示词参数
    with open("app\\prompt\\interview_question.txt","r",encoding="utf-8") as f:
        propmt =  f.read()
    with open("app\\prompt\\interview_question2.txt","r",encoding="utf-8") as g:
        propmt2 =  g.read()

    ## 判断岗位和简历的赋值信息
    if generate_data.position_id and position:
        if generate_data.resume_id and resume:
            prompt_param = await generate_prompt_position_resume(position,resume,generate_data)
        else:
            prompt_param = await generate_prompt_position(position,generate_data)
    else:
        prompt_param = await generate_prompt_resume(resume,generate_data)

    propmt = propmt.format(**prompt_param)
    prompt_total = propmt + "" + propmt2
    print("------------------------")
    print(prompt_total)
    print("------------------------")

    llm_client = await get_llm_client()
    response1 = await llm_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt_total}],
        max_tokens=1024,    # 最大token，说是最大token越大，响应时间越慢，但是最大token要是小了，返回结果缺失
        temperature=0.3,    # 回答温度
        timeout=15          # 超时保护
    )
    re1 = response1.choices[0].message.content.strip()
    print(re1)
    # response = llm_client.invoke(input = prompt_total)
    json_data = parse_llm_result(re1)
    result_q= await save_question(generate_data,json_data,db)
    return result_q


# 根据岗位生成
async def generate_prompt_position(position: JobPosition,generate_data: GenerateQuestionRequest):
    """ 根据岗位生成的提示词 """
    prompt_param = {
        "candidate_name": "",
        "education": "",
        "school": "",
        "major": "",
        "work_years": "",
        "current_position": "",
        "current_company": "",
        "skills": "",
        # "resume_summary": resume.resume_summary,
        "work_experience_summary": "",
        "project_experience_summary": "",
        "position_name": position.position_name,     
        "job_description": position.job_description,
        "requirements": position.requirements,
        "question_types": generate_data.question_types,
        "difficulty": generate_data.difficulty,
        "count": generate_data.generate_count,
        "with_answer": generate_data.with_answer,
    }
    return prompt_param

# 根据简历生成
async def generate_prompt_resume(resume: Resume,generate_data: GenerateQuestionRequest):
    """ 根据简历生成的提示词 """
    prompt_param = {
        "candidate_name": resume.candidate_name,
        "education": resume.education,
        "school": resume.school,
        "major": resume.major,
        "work_years": resume.work_years,
        "current_position": resume.current_position,
        "current_company": resume.current_company,
        "skills": resume.skills,
        # "resume_summary": resume.resume_summary,
        "work_experience_summary": resume.work_experience,
        "project_experience_summary": resume.project_experience,
        "position_name": "",     
        "job_description": "",
        "requirements": "",
        "question_types": generate_data.question_types,
        "difficulty": generate_data.difficulty,
        "count": generate_data.generate_count,
        "with_answer": generate_data.with_answer,
    }
    return prompt_param

# 根据岗位和简历生成
async def generate_prompt_position_resume(position: JobPosition,resume: Resume,generate_data: GenerateQuestionRequest):
    """ 根据岗位和简历生成的提示词 """
    prompt_param = {
        "candidate_name": resume.candidate_name,
        "education": resume.education,
        "school": resume.school,
        "major": resume.major,
        "work_years": resume.work_years,
        "current_position": resume.current_position,
        "current_company": resume.current_company,
        "skills": resume.skills,
        # "resume_summary": resume.resume_summary,
        "work_experience_summary": resume.work_experience,
        "project_experience_summary": resume.project_experience,
        "position_name": position.position_name,     
        "job_description": position.job_description,
        "requirements": position.requirements,
        "question_types": generate_data.question_types,
        "difficulty": generate_data.difficulty,
        "count": generate_data.generate_count,
        "with_answer": generate_data.with_answer,
    }
    return prompt_param

 
async def save_question(generate_data: GenerateQuestionRequest,json_data: dict,db: AsyncSession):
    """ 保存问题 """
    result = GenerateQuestionResponseList(**json_data)
    for item in result.questions:
        ## 如果两个数据体中有同一个字段，则需要合并，然后使用后面那个
        question_dict = item.model_dump()
        ## 清除不需要的字段
        generate_dict = generate_data.model_dump()
        generate_dict.pop("question_types", None)
        generate_dict.pop("generate_count", None)
        generate_dict.pop("with_answer", None)

        interview_q = InterviewQuestion(**generate_dict,question_type=item.type,question_content=item.question,
                                        reference_answer=item.reference_answer,scoring_points=item.scoring_points,
                                        source=item.source)
        db.add(interview_q)
        await db.commit()
        await db.refresh(interview_q)
        ## 这里赋值id的时候，这个id就不能为必填
        item.id = interview_q.id

    return result






## 对大模型返回的结果去除无关的字符  返回格式化json 
def parse_llm_result(response: str):
    """
    从 LLM 返回结果中提取并解析 JSON，兼容：
    1. 前后有文字
    2. 被 ```json ``` 包裹
    3. 有换行、转义字符
    """
    try:
        # 1. 提取 ```json ... ``` 里面的内容（最关键！）
        match = re.search(r"```json(.*?)```", response, re.DOTALL | re.MULTILINE)
        if match:
            json_str = match.group(1).strip()
        else:
            # 找不到代码块，就找第一个 { 到最后一个 }
            start = response.find("{")
            end = response.rfind("}")
            json_str = response[start:end+1].strip()

        # 2. 清理不可见字符、多余空白
        json_str = json_str.replace("\n", "").replace("\t", "").replace("\r", "")
        json_str = re.sub(r' +', ' ', json_str)

        # 3. 解析
        return json.loads(json_str)

    except Exception as e:
        print(f"【JSON解析失败】错误信息: {str(e)}")
        print(f"【解析的字符串】: {json_str[:500]}...")
        return None
    


async def get_interview_question_by_id(questino_id: int, db: AsyncSession):
    """ 根据id获取面试题 """
    query = select(InterviewQuestion).where(InterviewQuestion.id == questino_id)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def delete_question_by_id(interview_question_id: int,db: AsyncSession):
    """ 根据id删除面试题表的数据 """
    delete_query = delete(InterviewQuestion).where(InterviewQuestion.id == interview_question_id)
    result = await db.execute(delete_query)
    await db.commit()
    return result.rowcount > 0

async def update_question_by_id(questino_id: int,update_data: UpdateInterviewQestionRequest, db: AsyncSession):
    """ 根据id和修改参数修改面试题 """
    query = update(InterviewQuestion).where(InterviewQuestion.id == questino_id).values(**update_data.model_dump(
        exclude_unset=True,  ## 设置不为空的不修改
        exclude_none=True))
    result = await db.execute(query)
    await db.commit()
    result = await get_interview_question_by_id(questino_id,db)
    return result



