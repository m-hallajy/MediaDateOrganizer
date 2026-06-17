from pathlib import Path
from typing import Any

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.organizer import organize_media, preview_organize
from app.validator import validate_media


BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
LOG_DIR = BASE_DIR / "logs"

app = FastAPI(title="MediaDateOrganizer")
app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")

templates = Jinja2Templates(directory=WEB_DIR / "templates")


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "organize.html",
        _organize_context(request, status="Ready"),
    )


@app.get("/organize", response_class=HTMLResponse)
async def organize_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "organize.html",
        _organize_context(request, status="Ready"),
    )


@app.post("/organize/preview", response_class=HTMLResponse)
async def organize_preview(
    request: Request,
    input_folder: str = Form(...),
    output_folder: str = Form(...),
    mode: str = Form("copy"),
) -> HTMLResponse:
    form = _organize_form(input_folder, output_folder, mode)
    try:
        summary = preview_organize(input_folder, output_folder)
        context = _organize_context(
            request,
            form=form,
            status="Completed",
            preview=summary,
        )
    except Exception as exc:
        context = _organize_context(request, form=form, status="Error", error=str(exc))

    return templates.TemplateResponse("organize.html", context)


@app.post("/organize/start", response_class=HTMLResponse)
async def organize_start(
    request: Request,
    input_folder: str = Form(...),
    output_folder: str = Form(...),
    mode: str = Form("copy"),
) -> HTMLResponse:
    form = _organize_form(input_folder, output_folder, mode)
    try:
        result = organize_media(input_folder, output_folder, mode=mode)
        context = _organize_context(
            request,
            form=form,
            status="Completed",
            result=result,
        )
    except Exception as exc:
        context = _organize_context(request, form=form, status="Error", error=str(exc))

    return templates.TemplateResponse("organize.html", context)


@app.get("/validate", response_class=HTMLResponse)
async def validate_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "validate.html",
        _validate_context(request, status="Ready"),
    )


@app.post("/validate/start", response_class=HTMLResponse)
async def validate_start(
    request: Request,
    folder_to_validate: str = Form(...),
    filename_date_format: str = Form("auto"),
    compare_level: str = Form("date_only"),
    allowed_difference_days: int = Form(0),
    mismatch_action: str = Form("report"),
    mismatch_output_folder: str = Form(""),
) -> HTMLResponse:
    form = _validate_form(
        folder_to_validate,
        filename_date_format,
        compare_level,
        allowed_difference_days,
        mismatch_action,
        mismatch_output_folder,
    )
    try:
        result = validate_media(
            folder_to_validate,
            filename_date_format=filename_date_format,
            compare_level=compare_level,
            allowed_difference_days=allowed_difference_days,
            mismatch_action=mismatch_action,
            mismatch_output_folder=mismatch_output_folder or None,
        )
        context = _validate_context(
            request,
            form=form,
            status="Completed",
            result=result,
        )
    except Exception as exc:
        context = _validate_context(request, form=form, status="Error", error=str(exc))

    return templates.TemplateResponse("validate.html", context)


@app.get("/logs/{filename}")
async def download_log(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    log_path = LOG_DIR / safe_name
    if not log_path.is_file():
        raise HTTPException(status_code=404, detail="Log file not found.")

    return FileResponse(
        log_path,
        media_type="text/csv",
        filename=safe_name,
    )


def _organize_context(
    request: Request,
    form: dict[str, Any] | None = None,
    status: str = "Ready",
    preview: dict[str, Any] | None = None,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    return {
        "request": request,
        "active_page": "organize",
        "status": status,
        "form": form or _organize_form(),
        "preview": preview,
        "result": result,
        "error": error,
    }


def _validate_context(
    request: Request,
    form: dict[str, Any] | None = None,
    status: str = "Ready",
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    return {
        "request": request,
        "active_page": "validate",
        "status": status,
        "form": form or _validate_form(),
        "result": result,
        "error": error,
    }


def _organize_form(
    input_folder: str = "",
    output_folder: str = "",
    mode: str = "copy",
) -> dict[str, str]:
    return {
        "input_folder": input_folder,
        "output_folder": output_folder,
        "mode": mode if mode in {"copy", "move"} else "copy",
    }


def _validate_form(
    folder_to_validate: str = "",
    filename_date_format: str = "auto",
    compare_level: str = "date_only",
    allowed_difference_days: int = 0,
    mismatch_action: str = "report",
    mismatch_output_folder: str = "",
) -> dict[str, Any]:
    return {
        "folder_to_validate": folder_to_validate,
        "filename_date_format": filename_date_format,
        "compare_level": compare_level,
        "allowed_difference_days": allowed_difference_days,
        "mismatch_action": mismatch_action,
        "mismatch_output_folder": mismatch_output_folder,
    }
