from fastapi import FastAPI
from pydantic import BaseModel
from pymilvus import MilvusClient
from sentence_transformers import SentenceTransformer
import uvicorn

# ===================== 1. 初始化服务 =====================
app = FastAPI(title="Milvus 简历匹配 Demo")

# 向量模型（本地运行，可替换为商用API）
embed_model = SentenceTransformer('all-MiniLM-L6-v2')  # 384维

# Milvus 连接（本地单机）
milvus_client = MilvusClient(
    uri="http://localhost:19530",
    token="root:Milvus"
)
COLLECTION_NAME = "resume_vectors"

# ===================== 2. 前端请求结构体 =====================
class MatchRequest(BaseModel):
    position_id: int
    top_n: int = 10
    education: str = None
    work_year: int = None
    match_type: str = "ai"
    custom_require: str = None

# ===================== 3. 模拟数据库（你替换成真实MySQL） =====================
# 模拟岗位表
positions = {
    3: {
        "position_name": "测试岗位",
        "requirements": "熟练掌握接口测试、自动化测试，有3年以上经验",
        "salary_range": "12-30k"
    }
}

# 模拟简历表
resumes = {
    1001: {"candidate_name": "张三", "education": "本科", "work_years": 5, "current_company": "腾讯科技"},
    1002: {"candidate_name": "李四", "education": "硕士", "work_years": 3, "current_company": "阿里"},
}


@app.post("/api/v1/resumes/match")
async def match_resumes(req: MatchRequest):
    # 1. 取岗位JD
    position = positions.get(req.position_id)
    if not position:
        return {"items": []}
    
    jd_text = position["requirements"]
    
    # 2. 向量化
    query_vector = embed_model.encode(jd_text).tolist()

    # milvus中的params参数
    search_params = {
    "metric_type": "COSINE",  # 余弦相似度
    "params": {"nprobe": 10}
}
    
    # 3. Milvus 向量检索
    search_result = milvus_client.search(
        collection_name=COLLECTION_NAME,
        data=[query_vector],
        limit=req.top_n,
        output_fields=["resume_id"],  # 你存的字段
        params=search_params
    )
    
    # 4. 解析结果 + 拼接真实简历信息
    items = []
    for hit in search_result[0]:
        resume_id = hit["entity"]["resume_id"]
        similarity = 1.0 - hit["distance"]  # L2距离转相似度
        # similarity = hit["distance"]      # IP/COS直接用
        
        # 查简历信息
        resume = resumes.get(resume_id, {})
        
        items.append({
            "id": resume_id,
            "candidate_name": resume.get("candidate_name"),
            "education": resume.get("education"),
            "work_years": resume.get("work_years"),
            "current_company": resume.get("current_company"),
            "score": round(similarity * 100),  # 百分制
            "similarity": round(similarity, 3), # 原始相似度
            "advantages": ["经验匹配", "学历符合"],
            "disadvantages": ["无管理经验"],
            "comment": "高度匹配该岗位"
        })
    
    return {"items": items}

# ===================== 启动 =====================
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)