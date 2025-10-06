import os
from fastapi import FastAPI
from fastapi.openapi.models import Info
from fastapi.middleware.cors import CORSMiddleware
from config.configuration import PORT
from config.database import get_mongo_client
from routers.analytics_router import analytics_router
import uvicorn

app = FastAPI(
    title="Facade Ai Analytics Server",
    description="This is a simple API built with FastAPI.",
    version="1.0.0",
    openapi_info=Info(
        title="My FastAPI App",
        description="This is a simple API built with FastAPI.",
        version="1.0.0"
    )
)

mongo_client = get_mongo_client()

origins = ["*"]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


@app.get('/')
def home():
    return {"message": "Welcome to Facade-Ai Analytics Server."}

app.include_router(analytics_router, prefix='/analytics', tags=['analytics'])


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(PORT))
