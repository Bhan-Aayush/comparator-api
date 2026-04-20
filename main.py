from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import tempfile, os
from pipeline import run_pipeline

app = FastAPI(title="Comparator Report API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/upload-report")
async def upload_report(
    file: UploadFile = File(...),
    user_id: str = Form(...),
    query_name: str = Form(...),
    cleanup_days: int = Form(30),
):
    # Save uploaded HTML to a temp file
    contents = await file.read()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as tmp:
        tmp.write(contents)
        tmp_path = tmp.name

    try:
        result = run_pipeline(
            html_path=tmp_path,
            user_id=user_id,
            query_name=query_name,
            cleanup_days=cleanup_days,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        os.unlink(tmp_path)
