import asyncio
import io
import json
import logging
import re
import secrets
from pathlib import Path

import aiofiles
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from starlette.templating import Jinja2Templates

from src.helper import llm_pipeline


logger = logging.getLogger(__name__)
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
FILE_ID_PATTERN = re.compile(r"^[0-9a-f]{32}\.pdf$")

app = FastAPI()
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@app.get("/")
async def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.post("/upload")
async def upload_pdf(pdf_file: UploadFile = File(...)):
    contents = await pdf_file.read()
    await pdf_file.close()
    if b"%PDF-" not in contents[:1024]:
        raise HTTPException(status_code=400, detail="Please upload a valid PDF file.")

    try:
        reader = PdfReader(io.BytesIO(contents))
        if reader.is_encrypted:
            raise HTTPException(
                status_code=400,
                detail="Encrypted PDFs are not supported. Upload an unlocked PDF.",
            )
        page_count = len(reader.pages)
    except (PdfReadError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="The uploaded PDF could not be read.") from exc

    if page_count < 1:
        raise HTTPException(status_code=400, detail="The uploaded PDF has no readable pages.")

    file_id = f"{secrets.token_hex(16)}.pdf"
    async with aiofiles.open(UPLOAD_DIR / file_id, "wb") as uploaded_file:
        await uploaded_file.write(contents)

    return {
        "file_id": file_id,
        "filename": Path(pdf_file.filename or "document.pdf").name,
        "page_count": page_count,
        "pdf_url": f"/uploads/{file_id}",
    }


def get_qa_pairs(file_path, on_stage=None):
    answer_generation_chain, ques_list = llm_pipeline(file_path, on_stage=on_stage)
    return [
        {"question": question, "answer": answer_generation_chain.run(question)}
        for question in ques_list
    ]


@app.post("/stream")
async def stream_qa(file_id: str = Form(...)):
    if not FILE_ID_PATTERN.fullmatch(file_id):
        raise HTTPException(status_code=404, detail="The uploaded PDF was not found.")

    file_path = UPLOAD_DIR / file_id
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="The uploaded PDF was not found.")

    async def event_stream():
        event_queue = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def report_stage(stage):
            loop.call_soon_threadsafe(
                event_queue.put_nowait,
                ("progress", {"stage": stage}),
            )

        async def generate_answers():
            try:
                qa_pairs = await asyncio.to_thread(
                    get_qa_pairs,
                    str(file_path),
                    report_stage,
                )
                await event_queue.put(("complete", {"qa_pairs": qa_pairs}))
            except Exception:
                logger.exception("Failed to generate interview Q&A for uploaded PDF %s", file_id)
                await event_queue.put((
                    "error",
                    {"message": "We couldn't generate Q&A from this PDF. Please try again."},
                ))
            finally:
                await event_queue.put(None)

        generation_task = asyncio.create_task(generate_answers())
        try:
            yield ": connected\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(event_queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                if event is None:
                    break
                event_name, payload = event
                event_data = json.dumps(payload, ensure_ascii=False)
                yield f"event: {event_name}\ndata: {event_data}\n\n"
            await generation_task
        finally:
            if not generation_task.done():
                generation_task.cancel()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


if __name__ == "__main__":
    uvicorn.run("app:app", port=8080, reload=True)
