import asyncio
import base64
import uuid

from fastapi import HTTPException, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from langchain_openai import OpenAI
from minio import Minio
from minio.error import S3Error
import io

import urllib

## minio配置
MINIO_ENDPOINT = "localhost:9000"
MINIO_ACCESS_KEY = "minioadmin"
MINIO_SECRET_KEY = "minioadmin"
MINIO_SECURE = False
MINIO_BUCKET_NAME = "resumes"
MINIO_BUCKET_NAME_RECORDINGS = "recordings"

## 创建minio客户端
minio_client = Minio(
    MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=MINIO_SECURE
)

## 如果桶不存在就创建桶
def ensure_bucket():
    if not minio_client.bucket_exists(MINIO_BUCKET_NAME):
        minio_client.make_bucket(MINIO_BUCKET_NAME)
    if not minio_client.bucket_exists(MINIO_BUCKET_NAME_RECORDINGS):
        minio_client.make_bucket(MINIO_BUCKET_NAME_RECORDINGS)
ensure_bucket()


## 上传文件
def upload_to_minio(file_bytes: bytes,filename: str,content_type: str):
    """上传文件到minio"""
    object_name = f"resumes/{filename}"
    data = io.BytesIO(file_bytes)
    size = len(file_bytes)

    minio_client.put_object(
        bucket_name=MINIO_BUCKET_NAME,
        object_name=object_name,
        data=data,
        length=size,
        content_type=content_type
    )
    return object_name


## 下载文件
# async def download_from_minio(file_path: str,file_name: str):

#     try:

#         response = minio_client.get_object(MINIO_BUCKET_NAME,file_path,file_name)



#         async def file_stream():
#             for chunk in response.stream(32 * 1024):
#                 yield chunk

#         return StreamingResponse(file_stream(),media_type="application/octet-stream",headers={"Content-Disposition": f"attachment; filename*=UTF-8''{os.path.basename(file_name)}"})
#     except Exception as e:
#         raise Exception(f"文件下载失败：{str(e)}")


# 下载文件（已修复中文文件名）
async def download_from_minio(file_path: str, file_name: str):
    try:
        response = minio_client.get_object(MINIO_BUCKET_NAME, file_path)

        # 包装成普通生成器（不是async），这是最兼容的方式
        def sync_stream():
            yield from response.stream(32 * 1024)

        filename_encoded = urllib.parse.quote(file_name)

        return StreamingResponse(
            sync_stream(),  # 不用 async！！！
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{filename_encoded}"
            }
        )
    except Exception as e:
        raise Exception(f"文件下载失败：{str(e)}")





async def get_minio_client(file_path: str):
    response = minio_client.get_object(MINIO_BUCKET_NAME, file_path)
    return response




import io
import zipfile
import urllib.parse
from fastapi.responses import StreamingResponse
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession

class ZipStreamWriter:
    """流式 ZIP 写入器"""
    def __init__(self):
        self.buffer = io.BytesIO()
        self.zip_file = zipfile.ZipFile(self.buffer, 'w', zipfile.ZIP_DEFLATED)
    
    def add_file(self, filename: str, content: bytes):
        """添加文件到 ZIP"""
        self.zip_file.writestr(filename, content)
    
    def finalize(self):
        """完成 ZIP 写入"""
        self.zip_file.close()
        self.buffer.seek(0)
        return self.buffer.getvalue()





## 允许格式
ALLOWED_EXTENSIONS = {"wav", "mp3", "m4a", "flac", "pcm"}
def allowed_file(filename: str):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

## 上传录音
async def upload_recording(file_stream: io.BytesIO, filename: str, content_type: str):
    try:
        # 1. 校验文件格式
        if not allowed_file(filename):
            raise HTTPException(
                status_code=400,
                detail="只支持 wav/mp3/m4a 格式录音"
            )

        # 2. 生成唯一文件名
        file_ext = filename.split(".")[-1].lower()
        unique_filename = f"audio_{uuid.uuid4()}.{file_ext}"

        # 3. 上传 MinIO（直接用流）
        minio_client.put_object(
            bucket_name=MINIO_BUCKET_NAME_RECORDINGS,
            object_name=unique_filename,
            data=file_stream,  # 🔥 改这里
            length=len(file_stream.getvalue()),  # 🔥 改这里
            part_size=10*1024*1024,
            content_type=content_type
        )

        file_url = f"http://{MINIO_ENDPOINT}/{MINIO_BUCKET_NAME_RECORDINGS}/{unique_filename}"
        return file_url

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"上传失败：{str(e)}")
    



# import dashscope,os
# from dashscope.audio.asr import Recognition, Transcription
# DASHSCOPE_API_KEY = "sk-f98d31cbb97f493da73e3a303d681eec"
# asr_client = OpenAI(
#     api_key=DASHSCOPE_API_KEY,
#     base_url="https://dashscope.aliyuncs.com/v1/"
# )



# dashscope.api_key = "sk-f98d31cbb97f493da73e3a303d681eec"




import dashscope
import os

# 1. 配置 API Key（请替换为你的实际 API Key）
dashscope.api_key = "sk-f98d31cbb97f493da73e3a303d681eec"

audio_url = "C:/Users/24102902/Desktop/py/测试录音.m4a"



## 这个是使用url方式，要使用https，不能识别本地minio，这个不是太好
async def test_audio():
    # file_path = r"C:\\Users\\24102902\\Desktop\\py\\测试录音.m4a"
    file_path = r"http://localhost:9001/browser/resumes/audio_c2d6edbf-c690-44b1-9e0b-0f0f956c3c91.m4a"
    # 3. 调用时直接传入路径字符串
    response = dashscope.MultiModalConversation.call(
        model="qwen3-asr-flash",
        messages=[{
            "role": "user",
            "content": [
                {
                    "audio": file_path  # 直接放字符串，不用加 file://
                }
            ]
        }]
    )
    # 4. 打印结果
    if response.status_code == 200:
        # 提取识别结果
        result_text = response.output.choices[0].message.content[0]["text"]
        print("识别结果:", result_text)
    else:
        print(f"错误码: {response.status_code}, 错误信息: {response.message}")



## 这个是使用字节流方式，这个比较合适
async def audio_to_text_by_bytes(file_bytes: bytes):
    dashscope.api_key = "sk-f98d31cbb97f493da73e3a303d681eec"

    # 将字节流包装成类文件对象
    # 2. 将字节流转换为 Base64 Data URL
    # 先进行 base64 编码，再添加 data URL 前缀
    audio_base64 = base64.b64encode(file_bytes).decode('utf-8')
    
    # M4A 文件的 MIME 类型是 audio/mp4 或 audio/x-m4a
    # 如果格式是 WAV 则用 audio/wav，MP3 用 audio/mpeg
    audio_data_url = f"data:audio/mp4;base64,{audio_base64}"
    
    # 3. 调用 API
    response = dashscope.MultiModalConversation.call(
        model="qwen3-asr-flash",
        messages=[{
            "role": "user",
            "content": [{
                "audio": audio_data_url  # 使用 Base64 Data URL
            }]
        }]
    )
    
    # 4. 处理结果
    if response.status_code == 200:
        result_text = response.output.choices[0].message.content[0]["text"]
        print("识别结果:", result_text)
        return result_text,None
    else:
        print(f"错误码: {response.status_code}, 错误信息: {response.message}")
        return None,response.message
    




def extract_object_name_from_url(url: str) -> str:
    """
    从 MinIO URL 中提取对象名称
    例如：http://localhost:9000/recordings/audio_xxx.m4a -> audio_xxx.m4a
    """
    parsed = urllib.parse.urlparse(url)
    # 获取路径部分，去掉开头的 '/'
    path = parsed.path.lstrip('/')
    
    # 如果路径包含桶名，去掉桶名前缀
    # 例如：/recordings/audio_xxx.m4a -> audio_xxx.m4a
    parts = path.split('/', 1)
    if len(parts) > 1:
        return parts[1]  # 返回去掉桶名后的部分
    return path

# 下载录音
async def download_recordings_from_minio(file_path: str):
    try:
        file_name = extract_object_name_from_url(file_path)
        response = minio_client.get_object(MINIO_BUCKET_NAME_RECORDINGS, file_name)
        file_bytes = response.read()
        return file_bytes
    except Exception as e:
        raise Exception(f"文件下载失败：{str(e)}")



async def delete_file_from_minio(file_path: str):
    """
    根据 file_path 删除录音
    """
    try:
        # 执行删除
        file_name = extract_object_name_from_url(file_path)
        minio_client.remove_object(
            bucket_name=MINIO_BUCKET_NAME_RECORDINGS,
            object_name=file_name
        )
        return True
    
    except S3Error as e:
        if e.code == "NoSuchKey":
            return True
        raise Exception(f"MinIO删除失败：{str(e)}")
    







import re

def get_audio_mime_type(filename: str) -> str:
    ext = filename.split(".")[-1].lower()  # 取后缀
    return f"audio/{ext}"


# 下载录音
async def download_recording(file_path: str, request: Request):
    try:
        match = re.search(r"localhost:9000/([^/]+)/(.+)", file_path)
        if not match:
            return Response("文件路径错误", status_code=400)

        bucket_name = match.group(1)
        object_name = match.group(2)

        stat = await asyncio.to_thread(
            minio_client.stat_object, bucket_name, object_name
        )
        file_size = stat.size
        if file_size == 0:
            return Response("文件为空", status_code=404)

        # 流式读取
        def sync_iter():
            obj = minio_client.get_object(bucket_name, object_name)
            try:
                while True:
                    chunk = obj.read(32*1024)
                    if not chunk:
                        break
                    yield chunk
            finally:
                obj.close()
                obj.release_conn()

        # 🔥 🔥 🔥 强制处理 RANGE —— 这是你最关键的修复点
        range_header = request.headers.get("range")
        start = 0
        end = file_size - 1
        status_code = 200
        content_length = file_size

        # 即使没有 range，也构造一个默认 range，让浏览器能解析时长
        if not range_header:
            # 浏览器第一次请求不带 range，我们手动返回前 1024 字节
            end = min(1023, file_size - 1)
            status_code = 206
            content_length = end - start + 1
        else:
            m = re.search(r"bytes=(\d*)-(\d*)", range_header)
            if m:
                s = m.group(1)
                e = m.group(2)
                if s:
                    start = int(s)
                if e:
                    end = int(e)
                end = min(end, file_size - 1)
                content_length = end - start + 1
                status_code = 206

        headers = {
            "Content-Disposition": f'inline; filename="{urllib.parse.quote(object_name)}"',
            "Content-Type": "audio/mp4",
            "Content-Length": str(content_length),
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
            "Cache-Control": "no-cache",
        }

        return StreamingResponse(
            sync_iter(),
            headers=headers,
            status_code=status_code
        )

    except S3Error as e:
        return Response(f"文件不存在: {e}", status_code=404)
    except Exception as e:
        print(f"错误详情: {e}", exc_info=True)
        return Response(f"错误：{str(e)}", status_code=500)