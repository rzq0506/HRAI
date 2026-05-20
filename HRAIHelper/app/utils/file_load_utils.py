import io,re
from PyPDF2 import PdfReader
from docx import Document

# 提取 PDF 文本
def extract_pdf_text(file_bytes: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
        return text.strip()
    except:
        return ""

# 提取 DOCX 文本
def extract_docx_text(file_bytes: bytes ,file_type: str) -> str:
    try:

        file_type = file_type.lower()
        if file_type == "docx":
            doc = Document(io.BytesIO(file_bytes))
            text = "\n".join([para.text for para in doc.paragraphs])
        
        # 2. 处理 PDF（新增！）
        elif file_type == "pdf":
            reader = PdfReader(io.BytesIO(file_bytes))
            pages = [page.extract_text() for page in reader.pages]
            text = "\n".join(pages)

        text = text.encode("utf-8", "surrogatepass").decode("utf-8", "surrogatepass")
        
        # 清理零宽字符、空白异常字符（不删汉字！）
        text = re.sub(r'[\u0000-\u001F\u007F-\u009F\u200B\uFEFF]', '', text)
        return text.strip()
    except Exception as e:
        print(e)
        return ""

# 主方法：自动根据文件后缀提取文本
def extract_text_from_file(file_bytes: bytes, filename: str) -> str:
    filename = filename.lower()

    if filename.endswith(".pdf"):
        return extract_pdf_text(file_bytes)
    elif filename.endswith(".docx"):
        return extract_docx_text(file_bytes)
    elif filename.endswith(".txt"):
        try:
            return file_bytes.decode("utf-8")
        except:
            return file_bytes.decode("gbk", errors="ignore")
    else:
        return ""