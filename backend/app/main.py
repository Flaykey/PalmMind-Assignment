from fastapi import FastAPI,UploadFile,File
from pathlib import Path
app = FastAPI()


@app.get("/")
def home():
    return "hello world"

@app.post("/upload")
async def upload_file(file : UploadFile = File(...)):
    extension = Path(file.filename).suffix.lower()

    if extension == ".txt":
        contents = await file.read()
        text = contents.decode('utf-8')

        return {
            "filename":file.filename,
            "type": extension,
            "text": text
            }

    
    return {"error": "File type not suppoerted"}
