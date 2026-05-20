from typing import List

from langchain_openai import OpenAI
from openai import AsyncOpenAI
from sentence_transformers import SentenceTransformer
from pymilvus import MilvusClient, DataType
import logging,warnings

from app.models.position import JobPosition
from app.models.resume import Resume
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.interview_question import GenerateQuestionResponse
from app.schemas.screening import ScreeningCustomRequest, ScreeningPositionRequest
from app.services.position_service import get_position_by_id


# 彻底关闭所有 milvus 日志
logging.getLogger("pymilvus").setLevel(logging.CRITICAL + 10)
logging.getLogger("uvicorn.access").setLevel(logging.WARNING)  # 屏蔽 404 访问日志
# 屏蔽警告
warnings.filterwarnings("ignore")

# 使用下载的模型   TODO:先用small，后面改为large，再看下使用OpenAIEmbeddings怎么样
model = SentenceTransformer("D:\\bge-model\\bge-small-zh-v1__5\\bge-large-zh-v1.5\\dir")

## 连接milvus 
milvus_client = MilvusClient(uri="http://localhost:19530")
COLLECTION = "resumes_contents"

# 创建简历集合
def create_collection():
    if milvus_client.has_collection(COLLECTION):
        # milvus_client.drop_collection(COLLECTION)
        return

    schema = milvus_client.create_schema(auto_id=False)
    schema.add_field("id", DataType.INT64, is_primary=True)
    schema.add_field("embedding", DataType.FLOAT_VECTOR, dim=1024)
    schema.add_field("content", DataType.VARCHAR, max_length=65535)

    index = milvus_client.prepare_index_params()
    index.add_index("embedding", index_type="FLAT",  metric_type="COSINE")

    milvus_client.create_collection(
        collection_name=COLLECTION,
        schema=schema,
        index_params=index
    )
    milvus_client.load_collection(COLLECTION)

create_collection()

# 存入向量化数据到milvus
def save_content_to_milvus(resume_id: int, content: str):
    create_collection()

    """ 存入简历内容向量化数据到milvus """

    try:
        # 空内容判断
        if not content or len(content.strip()) == 0:
            print("简历内容content不能为空")
            return

        #  normalize_embeddings=True  说是因为余弦相似度要使用这个向量归一化  
        #  不归一化：向量有长有短（有的长 10，有的长 0.1）   归一化：所有向量都变成长度 = 1 的单位向量
        embedding = model.encode(content, normalize_embeddings=True).tolist()
        # embedding = model.encode(content).tolist()

        milvus_client.insert(
            collection_name=COLLECTION,
            data=[{
                "id": resume_id,
                "content": content,
                "embedding": embedding
            }]
        )
        print("简历内容存入 Milvus 成功！")
        
    except Exception as e:
        print(f"简历内容存入失败：{str(e)}")

# 测试查询
def get_resume_from_milvus(resume_id: int):
    try:
        milvus_client.load_collection(COLLECTION)
        res = milvus_client.query(
            collection_name=COLLECTION,
            filter=f"id == {resume_id}",
            output_fields=["id", "content", "embedding"]
        )
        return res
    except Exception as e:
        print(f"查询失败：{str(e)}")
        return []
    
## 根据id删除milvus中的数据
async def delete_resume_milvus_data(ids_to_delete: List[int]):
    if not ids_to_delete:
        return
    milvus_client.load_collection(COLLECTION)
    expr = f"id in {ids_to_delete}"
    milvus_client.delete(filter=expr,collection_name=COLLECTION)
    milvus_client.flush(collection_name=COLLECTION)


async def get_score(similarity: float):
    score = round(similarity * 100)
    if 85 <= score <= 100:
        recommendation = "强烈推荐"
    elif 70 <= score <= 84:
        recommendation = "推荐"
    elif 55 <= score <= 69:
        recommendation = "一般"
    else:
        recommendation = "不推荐"
    return recommendation
    


## 根据岗位jd和要求去milvus中查询向量结果
async def milvus_select_by_jd_or_require(request_data: ScreeningPositionRequest, db: AsyncSession):

    """ 根据岗位jd和要求去milvus中查询向量结果 """

    if not milvus_client.has_collection(COLLECTION):
        return
    
    position = await get_position_by_id(db,request_data.position_id)
    jd_text = f"{position.job_description}\n{position.requirements}"
    if request_data.min_education:
        jd_text += f"\n最低学历为{request_data.min_education}"
    if request_data.max_work_years:
        jd_text += f"\n最低工作年限为{request_data.max_work_years}"
    if request_data.custom_condition:
        jd_text += f"\n其他条件为{request_data.custom_condition}"
    query_vector = model.encode(jd_text)
    search_params = {
        "metric_type": "COSINE",  # 余弦相似度
        "params": {"nprobe": 10}
    }
    # 3. Milvus 向量检索
    top_n = getattr(request_data, "top_n", 1)

    search_result = milvus_client.search(
        collection_name=COLLECTION,
        data=[query_vector],
        limit=top_n,
        output_fields=["id"],  # 你存的字段
        params=search_params
    )
    # 4. 解析结果 + 拼接真实简历信息
    items = []
    for hit in search_result[0]:
        resume_id = hit["entity"]["id"]
        # similarity = 1.0 - hit["distance"]  # L2距离转相似度
        similarity = hit["distance"]      # IP/COS直接用
        from app.services.resume_service import get_resume_id
        resume = await get_resume_id(resume_id,db)
        
        ## 建议等级
        recommendation = await get_score(similarity)

        ## 获取大模型分析
        match_analysis = await generate_resume_analysis(resume_id,request_data.position_id,db)

        items.append({
            "resume_id": resume_id,
            "candidate_name": resume.candidate_name,
            "score": round(similarity * 100),  # 百分制
            "similarity": round(similarity, 3), # 原始相似度
            "recommendation": recommendation,
            "match_analysis": match_analysis,
            "education": resume.education,
            "work_years": resume.work_years
        })
        
    return {"items": items}







## 在milvus中查询自定义条件向量相似的结果
async def milvus_select_by_custom(custom_data: ScreeningCustomRequest,db: AsyncSession):

    """ milvus中查询自定义条件向量相似的结果 """

    if not milvus_client.has_collection(COLLECTION):
        return
    
    custom_text = f"{custom_data.custom_condition}\n最低学历为{custom_data.min_education}\n最低工作年限为{custom_data.max_work_years}年"
    query_vector = model.encode(custom_text)
    search_params = {
        "metric_type": "COSINE",  # 余弦相似度
        "params": {"nprobe": 10}
    }
    # 3. Milvus 向量检索
    top_n = getattr(custom_data, "top_n", 1)

    search_result = milvus_client.search(
        collection_name=COLLECTION,
        data=[query_vector],
        limit=top_n,
        output_fields=["id"],  # 你存的字段
        params=search_params
    )
    # 4. 解析结果 + 拼接真实简历信息
    items = []
    for hit in search_result[0]:
        resume_id = hit["entity"]["id"]
        # similarity = 1.0 - hit["distance"]  # L2距离转相似度
        similarity = hit["distance"]      # IP/COS直接用
        from app.services.resume_service import get_resume_id
        resume = await get_resume_id(resume_id,db)
        
        ## 建议等级
        recommendation = await get_score(similarity)

        ## 获取大模型分析
        match_analysis = await generate_resume_analysis_custom(resume_id,custom_data.custom_condition,db)

        items.append({
            "resume_id": resume_id,
            "candidate_name": resume.candidate_name,
            "score": round(similarity * 100),  # 百分制
            "similarity": round(similarity, 3), # 原始相似度
            "recommendation": recommendation,
            "match_analysis": match_analysis,
            "education": resume.education,
            "work_years": resume.work_years
        })
        
    return {"items": items}




async def education_to_num(education: str):
    """ 根据所选的学历筛选需要的学历人士 """
    if not education:
        return ["大专","本科","硕士","博士"]
    if education == "不限":
        return ["大专","本科","硕士","博士"]
    if education == "大专":
        return ["大专","本科","硕士","博士"]
    if education == "本科":
        return ["本科","硕士","博士"]
    if education == "硕士":
        return ["硕士","博士"]
    if education == "博士":
        return ["博士"]









import os,json


llm_client = AsyncOpenAI(
    api_key="sk-6xfjhKptEcSs2qhGFnDILGZt2wxLB0d9swEip74PNUJS2I34" ,
    base_url="https://api.openai-proxy.org/v1"  ,
)


""" 下面是岗位与简历分析的 """
# 个人简历匹配分析提示词
def build_match_prompt(job_position: JobPosition, resume: Resume) -> str:
    """ 个人简历匹配分析提示词 """
    ## 组装prompt
    ctx = {
        "position_name": job_position.position_name,     
        "job_description": job_position.job_description,
        "requirements": job_position.requirements,
        "candidate_name": resume.candidate_name,
        "education": resume.education,
        "school": resume.school,
        "work_years": resume.work_years,
        "current_position": resume.current_position,
        "current_company": resume.current_company,
        "skills": resume.skills,
        "resume_summary": resume.resume_summary
    }

    with open("app\\prompt\\resume_analysis.txt","r",encoding="utf-8") as f:
        prompt = f.read()
        prompt = prompt.format(**ctx)
    return prompt


def build_match_custom_prompt(job_position_description: str, resume: Resume) -> str:
    """ 根据自定义条件匹配分析提示词 """
    ## 组装prompt
    ctx = {
        "job_position_description": job_position_description,
        "candidate_name": resume.candidate_name,
        "education": resume.education,
        "school": resume.school,
        "work_years": resume.work_years,
        "current_position": resume.current_position,
        "current_company": resume.current_company,
        "skills": resume.skills,
        "resume_summary": resume.resume_summary
    }

    with open("app\\prompt\\resume_analysis_custom.txt","r",encoding="utf-8") as f:
        prompt = f.read()
        prompt = prompt.format(**ctx)
    return prompt



# 大模型生成匹配分析
async def generate_resume_analysis(resume_id: int,position_id: int,db: AsyncSession) -> dict:
    """
    大模型生成选择岗位的匹配分析
    """
    from app.services.resume_service import get_resume_id
    resume = await get_resume_id(resume_id,db)
    position = await get_position_by_id(db,position_id)
    prompt = build_match_prompt(position, resume)

    resp = await llm_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1024,    
        temperature=0.3,    
        timeout=15          # 超时保护
    )
    resp = resp.choices[0].message.content.strip()
    print(resp)

    # content = resp.choices[0].message.content.strip()
    # 解析JSON

    ## TODO: 这里为什么会返回空呢
    if not resp:
        return None
    return json.loads(resp)


# 大模型生成匹配分析
async def generate_custom_analysis(resume_id: int,job_position_description: str,db: AsyncSession) -> dict:
    """
    大模型生成选择岗位的匹配分析
    """
    from app.services.resume_service import get_resume_id
    resume = await get_resume_id(resume_id,db)
    prompt = build_match_prompt_custom(job_position_description, resume)
    # resp = llm_client.invoke(
    #    input=prompt
    # )

    resp = await llm_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1024,   
        temperature=0.3,    
        timeout=15          # 超时保护
    )
    resp = resp.choices[0].message.content.strip()
    print(resp)
    # content = resp.choices[0].message.content.strip()
    # 解析JSON

    ## TODO: 这里为什么会返回空呢
    if not resp:
        return None
    return json.loads(resp)




""" 下面是自定义要求简历分析的 """
## 自定义要求提示词
def build_match_prompt_custom(job_position_description: str, resume: Resume) -> str:
    """
    自定义要求和简历分析结果
    """
    ## 组装prompt
    ctx = {
        "job_position_description": job_position_description,     
        "candidate_name": resume.candidate_name,
        "education": resume.education,
        "school": resume.school,
        "work_years": resume.work_years,
        "current_position": resume.current_position,
        "current_company": resume.current_company,
        "skills": resume.skills,
        "resume_summary": resume.resume_summary
    }

    with open("app\\prompt\\resume_analysis_custom.txt","r",encoding="utf-8") as f:
        prompt = f.read()
        prompt = prompt.format(**ctx)
    return prompt


## 自定义生成分析
async def generate_resume_analysis_custom(resume_id: int,job_position_description: str,db: AsyncSession) -> dict:
    from app.services.resume_service import get_resume_id
    resume = await get_resume_id(resume_id,db)
    prompt = build_match_prompt_custom(job_position_description, resume)
    # resp = llm_client.invoke(
    #     model="gpt-4o-mini",
    #     messages=[{"role": "user", "content": prompt}],
    #     temperature=0.3
    # )
    resp = await llm_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1024,   
        temperature=0.3,   
        timeout=15          # 超时保护
    )
    resp = resp.choices[0].message.content.strip()
    print(resp)

    # 解析JSON
    return json.loads(resp)








## 存入题库的时候还不能以positionid为主，可以根据题目类型为主进行存储
# 存入题库：如果以position_id为查看标识：若选择根据简历生成题目没有position不能添加，
#         同理如果以resume_id为查看标识：若选择根据岗位生成就没有resume不能添加，根据简历的不适合后续从题库查询使用，
#         使用题目类型和难度为区分存储题库，此区分不是很好，但是由于岗位不是必填，所以合适
#         最合适的为根据岗位+题目类型+难度进行区分，但需要岗位必填

INTERVIEW_FACTORY_COLLECTION = "interview_question_bank"

# 2. 创建集合（只需要执行一次）
def create_question_bank_collection():
    if milvus_client.has_collection(INTERVIEW_FACTORY_COLLECTION):
        
        return

    schema = milvus_client.create_schema(
        auto_id=True,  # 自动主键 
        description="面试题库向量库"
    )

    # 题目类型+难度
    schema.add_field("id", DataType.INT64, is_primary=True)
    schema.add_field("type", DataType.VARCHAR, max_length=32)  # 技术类/行为类...
    schema.add_field("difficulty", DataType.VARCHAR, max_length=32)  # 难度：初级/中级/高级
    schema.add_field("question", DataType.VARCHAR, max_length=2000)
    schema.add_field("reference_answer", DataType.VARCHAR, max_length=2000)
    # schema.add_field("scoring_points",DataType.VARCHAR, max_length=1000)
    schema.add_field("embedding", DataType.FLOAT_VECTOR, dim=1024)

    # 索引
    index_params = milvus_client.prepare_index_params()
    index_params.add_index(field_name="embedding", index_type="FLAT", metric_type="COSINE")

    milvus_client.create_collection(
        collection_name=INTERVIEW_FACTORY_COLLECTION,
        schema=schema,
        index_params=index_params
    )

create_question_bank_collection()


## 存入milvus中的题库
async def save_interview_question_bank(question_data: GenerateQuestionResponse):
    # milvus_client.drop_collection(INTERVIEW_FACTORY_COLLECTION)
    """ 存入题目向量化数据到milvus """
    try:
        # 空内容判断
        if not question_data or not question_data.type:
            print("面试题不能为空")
            return

        embedding = model.encode(question_data.__str__(), normalize_embeddings=True).tolist()

        milvus_client.insert(
            collection_name=INTERVIEW_FACTORY_COLLECTION,
            data=[{
                "type": question_data.type,
                "difficulty": question_data.difficulty,
                "question": question_data.question,
                "reference_answer": question_data.reference_answer,
                "embedding": embedding
            }]
        )
        print("题目存入 Milvus 成功！")
        
    except Exception as e:
        print(f"题目存入失败：{str(e)}")

# 测试查询
async def get_questiontest(type: str):
    try:
        milvus_client.load_collection(INTERVIEW_FACTORY_COLLECTION)
        res = milvus_client.query(
            collection_name=INTERVIEW_FACTORY_COLLECTION,
            filter=f'type == "{type}"',
            output_fields=["id", "type","difficulty", "question","reference_answer","embedding"]
        )
        return res
    except Exception as e:
        print(f"查询失败：{str(e)}")
        return []




