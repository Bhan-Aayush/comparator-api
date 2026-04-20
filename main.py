from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from pipeline import run_pipeline

app = FastAPI(title="Comparator API", version="1.0.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/process-report")
async def process_report(
    file: UploadFile = File(...),
    user_id: str = Form(...),
    query_name: str = Form(...),
    cleanup_days: int = Form(30),
) -> dict:
    suffix = Path(file.filename or "report.html").suffix or ".html"

    try:
        with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write(await file.read())

        return run_pipeline(
            html_path=str(temp_path),
            user_id=user_id,
            query_name=query_name,
            cleanup_days=cleanup_days,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    finally:
        if "temp_path" in locals() and temp_path.exists():
            temp_path.unlink()
