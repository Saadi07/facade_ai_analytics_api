import jwt
from fastapi import Request , HTTPException
from config.configuration import SECRET_KEY
from config.logger import logger

def authentication(request: Request):
    try:
        token = request.headers['Authorization']
        information = jwt.decode(token, SECRET_KEY)
        return information
    except Exception as e:
        # print(e)
        logger.error(f"Cannot authenticate request : {e}")
        raise HTTPException(status_code=401, detail="Not Authorized")