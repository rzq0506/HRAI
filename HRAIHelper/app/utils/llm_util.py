from langchain_openai import ChatOpenAI, OpenAI
import dotenv,os

from openai import AsyncOpenAI

dotenv.load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL")

async def get_llm_client():
    """ 获取大模型 """

    llm_client = AsyncOpenAI(
        api_key=OPENAI_API_KEY ,
        base_url=OPENAI_BASE_URL  ,
        # model="gpt-4o-mini",
        # max_tokens=6000,
        # temperature=0.3
    )
    return llm_client


async def get_llm_chat_client():
    """ 获取大模型 """

    llm_client = ChatOpenAI(
        api_key=OPENAI_API_KEY ,
        base_url=OPENAI_BASE_URL  ,
        model="gpt-4o",
        max_tokens=6000,
        temperature=0.1
    )
    return llm_client

