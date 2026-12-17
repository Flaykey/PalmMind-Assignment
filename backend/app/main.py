from fastapi import FastAPI
from database import engine , Base
from routers import upload, chat

Base.metadata.create_all(bind=engine)
app = FastAPI()

app.include_router(upload.router)
app.include_router(chat.router)

@app.get("/")
def home() -> str:
    return "hello world"