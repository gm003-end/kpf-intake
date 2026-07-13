"""
Бэкенд конвейера проектного финансирования — диалоговый интейк.

Реализует три вызова Claude API, описанные в разделах 4, 5 и 8 ТЗ:
  1. /applications/{id}/turn        — экстракция данных + диалог уточнений (раздел 8.3-8.4)
  2. /applications/{id}/screening   — скрининг по 6 критериям (раздел 4)
  3. /applications/{id}/report      — итоговый инвестиционный меморандум (раздел 6)

Запуск:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    uvicorn main:app --reload

Пример вызова см. в README.md.
"""
import base64
import io
import json
import os
from pathlib import Path

import anthropic
import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

import db
from prompts import REPORT_SYSTEM_PROMPT, SCREENING_SYSTEM_PROMPT, extraction_system_prompt

MODEL = "claude-sonnet-4-6"
MAX_ROUNDS_BEFORE_FORCED_STOP = 3
STATIC_DIR = Path(__file__).parent / "static"

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

app = FastAPI(title="КПФ — Диалоговый интейк заявок")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # сузьте до домена сайта в продакшене
    allow_methods=["*"],
    allow_headers=["*"],
)

db.init_db()


@app.get("/")
def serve_frontend():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(500, "Файл static/index.html не найден рядом с main.py")
    return FileResponse(index_path)


@app.get("/health")
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def file_to_block(upload: UploadFile, raw: bytes) -> dict:
    """Конвертирует загруженный файл в content-block формата Anthropic Messages API."""
    content_type = upload.content_type or ""
    name = upload.filename or "file"

    if content_type.startswith("image/"):
        return {
            "type": "image",
            "source": {"type": "base64", "media_type": content_type, "data": base64.b64encode(raw).decode()},
        }

    if content_type == "application/pdf" or name.lower().endswith(".pdf"):
        return {
            "type": "document",
            "source": {"type": "base64", "media_type": "application/pdf", "data": base64.b64encode(raw).decode()},
        }

    if name.lower().endswith((".xlsx", ".xls")):
        try:
            sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None)
            parts = [f"\n--- Лист: {sheet} ---\n{df.to_csv(index=False)}" for sheet, df in sheets.items()]
            return {"type": "text", "text": f'Файл "{name}" (таблица):' + "".join(parts)}
        except Exception as e:  # noqa: BLE001
            return {"type": "text", "text": f'Файл "{name}" — не удалось разобрать таблицу ({e}).'}

    if content_type.startswith("text/") or name.lower().endswith((".csv", ".txt", ".md")):
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("utf-8", errors="replace")
        return {"type": "text", "text": f'Файл "{name}":\n{text}'}

    return {
        "type": "text",
        "text": f'Файл "{name}" — формат не поддерживается автоматически. '
        "Попросите заявителя пересохранить в PDF, изображение или CSV/XLSX.",
    }


def call_claude(system: str, messages: list) -> str:
    response = client.messages.create(model=MODEL, max_tokens=4000, system=system, messages=messages)
    return "".join(block.text for block in response.content if block.type == "text")


def parse_json_loose(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
    return json.loads(cleaned)


# ---------------------------------------------------------------------------
# endpoints
# ---------------------------------------------------------------------------

@app.post("/applications")
def create_application():
    app_id = db.create_application()
    return {"id": app_id, "status": "draft"}


@app.get("/applications")
def list_applications():
    return db.list_applications()


@app.get("/applications/{app_id}")
def get_application(app_id: str):
    application = db.get_application(app_id)
    if not application:
        raise HTTPException(404, "Заявка не найдена")
    application["conversation"] = json.loads(application["conversation"])
    application["profile"] = json.loads(application["profile"]) if application["profile"] else None
    application["screening"] = json.loads(application["screening"]) if application["screening"] else None
    return application


@app.post("/applications/{app_id}/turn")
async def submit_turn(app_id: str, text: str = Form(""), files: list[UploadFile] = File(default=[])):
    application = db.get_application(app_id)
    if not application:
        raise HTTPException(404, "Заявка не найдена")

    content_blocks = []
    for f in files:
        raw = await f.read()
        content_blocks.append(file_to_block(f, raw))
    if text:
        content_blocks.append({"type": "text", "text": text})
    if not content_blocks:
        raise HTTPException(400, "Нужен текст или хотя бы один файл")

    conversation = json.loads(application["conversation"])
    conversation.append({"role": "user", "content": content_blocks})

    try:
        raw_response = call_claude(extraction_system_prompt(), conversation)
        parsed = parse_json_loose(raw_response)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Ошибка обращения к Claude API: {e}") from e

    conversation.append({"role": "assistant", "content": raw_response})

    round_number = parsed.get("round_number", application["round_number"] + 1)
    if parsed.get("ready_for_screening"):
        status = "ready"
    elif round_number >= MAX_ROUNDS_BEFORE_FORCED_STOP:
        status = "incomplete"
    else:
        status = "clarifying"

    db.update_application(
        app_id,
        conversation=json.dumps(conversation, ensure_ascii=False),
        profile=json.dumps(parsed, ensure_ascii=False),
        status=status,
        round_number=round_number,
    )

    return JSONResponse({**parsed, "status": status})


@app.post("/applications/{app_id}/screening")
def run_screening(app_id: str):
    application = db.get_application(app_id)
    if not application:
        raise HTTPException(404, "Заявка не найдена")
    if not application["profile"]:
        raise HTTPException(400, "Сначала нужно провести интейк (нет профиля заявки)")

    profile = application["profile"]
    messages = [{"role": "user", "content": [{"type": "text", "text": f"Профиль заявки для скрининга:\n{profile}"}]}]

    try:
        raw_response = call_claude(SCREENING_SYSTEM_PROMPT, messages)
        result = parse_json_loose(raw_response)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Ошибка обращения к Claude API: {e}") from e

    db.update_application(app_id, screening=json.dumps(result, ensure_ascii=False), status="screened")
    return result


@app.post("/applications/{app_id}/report")
def run_report(app_id: str):
    application = db.get_application(app_id)
    if not application:
        raise HTTPException(404, "Заявка не найдена")
    if not application["screening"]:
        raise HTTPException(400, "Сначала нужно пройти скрининг")

    text = (
        f"Профиль заявки:\n{application['profile']}\n\n"
        f"Результат скрининга:\n{application['screening']}"
    )
    messages = [{"role": "user", "content": [{"type": "text", "text": text}]}]

    try:
        report_text = call_claude(REPORT_SYSTEM_PROMPT, messages)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Ошибка обращения к Claude API: {e}") from e

    db.update_application(app_id, report=report_text, status="reported")
    return {"report": report_text}
