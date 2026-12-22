```python
from __future__ import annotations

import csv
import io
import logging
import secrets
import time

from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

from starlette.middleware.sessions import SessionMiddleware

from .config import (
    APP_NAME,
    SECRET_KEY,
    SESSION_HTTPS_ONLY,
    SESSION_MAX_AGE,
)
from .security import sign_in
from .db import (
    get_profile,
    save_calculation,
    list_calculations,
    get_calculation,
)
from .calculo import decimal_br, compute, money


# ============================================================
# CONFIGURAÇÕES INICIAIS
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

log = logging.getLogger("conversor")

if len(SECRET_KEY) < 32:
    raise RuntimeError(
        "Configure SECRET_KEY com pelo menos 32 caracteres "
        "nas variáveis de ambiente."
    )

app = FastAPI(
    title=APP_NAME,
    docs_url=None,
    redoc_url=None,
)

app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    https_only=SESSION_HTTPS_ONLY,
    same_site="lax",
    max_age=SESSION_MAX_AGE,
)

BASE_DIR = Path(__file__).resolve().parent.parent

templates = Jinja2Templates(
    directory=str(BASE_DIR / "app" / "templates")
)

app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "app" / "static")),
    name="static",
)


# ============================================================
# FUNÇÃO PADRÃO PARA RENDERIZAR TEMPLATES
# ============================================================

def render_template(
    request: Request,
    name: str,
    context: dict,
    status_code: int = 200,
):
    return templates.TemplateResponse(
        request=request,
        name=name,
        context=context,
        status_code=status_code,
    )


# ============================================================
# AUTENTICAÇÃO E SESSÃO
# ============================================================

def current_user(request: Request):
    session_user = request.session.get("user")

    if not session_user:
        return None

    if int(time.time()) > int(session_user.get("expires_at", 0)):
        request.session.clear()
        return None

    return session_user


def require_user(request: Request):
    user = current_user(request)

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Faça login novamente.",
        )

    return user


# ============================================================
# PROTEÇÃO CSRF
# ============================================================

def csrf_token(request: Request) -> str:
    token = request.session.get("csrf")

    if not token:
        token = secrets.token_urlsafe(32)
        request.session["csrf"] = token

    return token


def check_csrf(request: Request, token: str):
    if not secrets.compare_digest(
        request.session.get("csrf", ""),
        token,
    ):
        raise HTTPException(
            status_code=403,
            detail="Sessão expirada. Atualize a página e tente novamente.",
        )


# ============================================================
# PÁGINA INICIAL
# ============================================================

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    user = current_user(request)

    if not user:
        return RedirectResponse("/login", status_code=303)

    return render_template(
        request,
        "index.html",
        {
            "user": user,
            "csrf": csrf_token(request),
            "app_name": APP_NAME,
            "result": None,
            "error": None,
        },
    )


# ============================================================
# LOGIN - EXIBIÇÃO
# ============================================================

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return render_template(
        request,
        "login.html",
        {
            "csrf": csrf_token(request),
            "error": None,
            "app_name": APP_NAME,
        },
    )


# ============================================================
# LOGIN - AUTENTICAÇÃO
# ============================================================

@app.post("/login", response_class=HTMLResponse)
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    csrf: str = Form(...),
):
    check_csrf(request, csrf)

    try:
        auth = sign_in(username, password)

        if not auth:
            return render_template(
                request,
                "login.html",
                {
                    "csrf": csrf_token(request),
                    "error": "E-mail ou senha inválidos.",
                    "app_name": APP_NAME,
                },
                status_code=401,
            )

        profile = get_profile(
            auth["access_token"],
            auth["user"]["id"],
        )

        if not profile or not profile.get("active", True):
            return render_template(
                request,
                "login.html",
                {
                    "csrf": csrf_token(request),
                    "error": (
                        "Usuário sem perfil ativo. "
                        "Solicite liberação ao administrador."
                    ),
                    "app_name": APP_NAME,
                },
                status_code=403,
            )

        request.session.clear()

        request.session["user"] = {
            "id": profile["id"],
            "username": profile["email"],
            "display_name": (
                profile.get("display_name") or profile["email"]
            ),
            "role": profile.get("role", "user"),
            "access_token": auth["access_token"],
            "expires_at": int(time.time()) + min(
                int(auth.get("expires_in", 3600)),
                SESSION_MAX_AGE,
            ),
        }

        request.session["csrf"] = secrets.token_urlsafe(32)

        return RedirectResponse("/", status_code=303)

    except Exception:
        log.exception("Falha no login")

        return render_template(
            request,
            "login.html",
            {
                "csrf": csrf_token(request),
                "error": (
                    "Não foi possível autenticar. "
                    "Confira a configuração do Supabase."
                ),
                "app_name": APP_NAME,
            },
            status_code=503,
        )


# ============================================================
# LOGOUT
# ============================================================

@app.post("/logout")
async def logout(
    request: Request,
    csrf: str = Form(...),
):
    require_user(request)
    check_csrf(request, csrf)

    request.session.clear()

    return RedirectResponse("/login", status_code=303)


# ============================================================
# CÁLCULO DO VALOR VENAL
# ============================================================

@app.post("/calculate", response_class=HTMLResponse)
async def calculate(
    request: Request,
    cci: str = Form(...),
    edificada: str = Form(...),
    terreno: str = Form(...),
    epoch_value: str = Form(...),
    corrected_1000: str = Form(...),
    start_date: str = Form("01/1994"),
    end_date: str = Form("01/2026"),
    source_smar: str = Form("manual"),
    notes: str = Form(""),
    csrf: str = Form(...),
):
    user = require_user(request)
    check_csrf(request, csrf)

    try:
        ed, ter, ep, bcb = map(
            decimal_br,
            [edificada, terreno, epoch_value, corrected_1000],
        )

        result = compute(ed, ter, ep, bcb)

        created = (
            datetime.now(timezone.utc)
            .astimezone()
            .isoformat(timespec="seconds")
        )

        record = {
            "created_at": created,
            "username": user["username"],
            "display_name": user["display_name"],
            "cci": cci.strip(),
            "edificada_2025": str(ed),
            "terreno_2025": str(ter),
            "total_2025": str(result["total"]),
            "value_epoch": str(ep),
            "index_name": "IPC-SP (FIPE)",
            "start_date": start_date,
            "end_date": end_date,
            "corrected_1000": str(bcb),
            "factor": str(result["factor"]),
            "result_x": str(result["x"]),
            "difference": str(result["difference"]),
            "difference_percent": str(result["percent"]),
            "source_smar": "manual",
            "notes": notes.strip(),
        }

        calc_id = save_calculation(
            record,
            user["access_token"],
        )

        view = {
            **record,
            "id": calc_id,
            "total_fmt": money(result["total"]),
            "x_fmt": money(result["x"]),
            "factor_fmt": str(result["factor"]),
            "diff_fmt": money(result["difference"]),
            "percent_fmt": f'{result["percent"]:.2f}',
        }

        return render_template(
            request,
            "index.html",
            {
                "user": user,
                "csrf": csrf_token(request),
                "app_name": APP_NAME,
                "result": view,
                "error": None,
            },
        )

    except Exception as exc:
        log.exception("Erro ao calcular/salvar")

        return render_template(
            request,
            "index.html",
            {
                "user": user,
                "csrf": csrf_token(request),
                "app_name": APP_NAME,
                "result": None,
                "error": str(exc),
            },
            status_code=400,
        )


# ============================================================
# HISTÓRICO DE CÁLCULOS
# ============================================================

@app.get("/history", response_class=HTMLResponse)
async def history(
    request: Request,
    cci: str = "",
):
    user = require_user(request)

    rows = list_calculations(
        250,
        cci.strip(),
        "" if user.get("role") == "admin" else user["id"],
        user["access_token"],
    )

    return render_template(
        request,
        "history.html",
        {
            "user": user,
            "rows": rows,
            "csrf": csrf_token(request),
            "filter_cci": cci,
        },
    )


# ============================================================
# DETALHES DE UM CÁLCULO
# ============================================================

@app.get("/history/{calc_id}", response_class=HTMLResponse)
async def history_detail(
    request: Request,
    calc_id: int,
):
    user = require_user(request)

    row = get_calculation(
        calc_id,
        user["access_token"],
    )

    if not row:
        raise HTTPException(status_code=404)

    if (
        user.get("role") != "admin"
        and row["user_id"] != user["id"]
    ):
        raise HTTPException(status_code=404)

    row["username"] = (
        user["username"]
        if row["user_id"] == user["id"]
        else "outro usuário"
    )

    row["display_name"] = (
        user["display_name"]
        if row["user_id"] == user["id"]
        else row.get("display_name", "")
    )

    return render_template(
        request,
        "detail.html",
        {
            "user": user,
            "row": row,
            "csrf": csrf_token(request),
        },
    )


# ============================================================
# EXPORTAÇÃO DO HISTÓRICO EM CSV
# ============================================================

@app.get("/export.csv")
async def export_csv(
    request: Request,
    cci: str = "",
):
    user = require_user(request)

    rows = list_calculations(
        5000,
        cci.strip(),
        "" if user.get("role") == "admin" else user["id"],
        user["access_token"],
    )

    output = io.StringIO()

    writer = csv.writer(
        output,
        delimiter=";",
    )

    writer.writerow([
        "ID",
        "Data/hora",
        "CCI",
        "Área edificada 2025",
        "Área terreno 2025",
        "Total 2025",
        "Valor época",
        "Índice",
        "Data inicial",
        "Data final",
        "Corrigido base 1000",
        "Fator",
        "X corrigido",
        "Diferença",
        "Diferença %",
        "Origem SMAR",
        "Observações",
    ])

    for r in rows:
        writer.writerow([
            r.get(k, "")
            for k in [
                "id",
                "created_at",
                "cci",
                "edificada_2025",
                "terreno_2025",
                "total_2025",
                "value_epoch",
                "index_name",
                "start_date",
                "end_date",
                "corrected_1000",
                "factor",
                "result_x",
                "difference",
                "difference_percent",
                "source_smar",
                "notes",
            ]
        ])

    data = "\ufeff" + output.getvalue()

    return StreamingResponse(
        iter([data]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                "attachment; filename=historico_conversor.csv"
            )
        },
    )
```