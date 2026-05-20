from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder


def success_response(message: str = "success", data = None):
    content = {
        "code": 200,
        "message": message,
        "data": data
    }

    ## 把任何格式的对象 都正常响应code、message、data
    return JSONResponse(content = jsonable_encoder(content))

def failed_response(message: str = "failed", data = None):
    content = {
        "code": 400,
        "message": message,
        "data": data
    }

    ## 把任何格式的对象 都正常响应code、message、data
    return JSONResponse(content = jsonable_encoder(content))