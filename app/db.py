from __future__ import annotations
from typing import Any
import httpx
from fastapi import HTTPException
from .config import SUPABASE_URL, SUPABASE_ANON_KEY


def _request(method: str, path: str, access_token: str, *, params=None, json=None, prefer=None):
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        raise RuntimeError("Configure SUPABASE_URL e SUPABASE_ANON_KEY nas variáveis da Vercel.")
    headers = {"apikey": SUPABASE_ANON_KEY, "Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    if prefer:
        headers["Prefer"] = prefer
    try:
        response = httpx.request(method, f"{SUPABASE_URL}/rest/v1/{path}", headers=headers, params=params, json=json, timeout=15)
    except httpx.HTTPError as exc:
        raise RuntimeError("Não foi possível conectar ao Supabase.") from exc
    if response.status_code >= 400:
        detail = "Falha ao acessar o banco de dados."
        try:
            detail = response.json().get("message", detail)
        except Exception:
            pass
        raise RuntimeError(detail)
    if not response.content:
        return []
    return response.json()


def get_profile(access_token: str, user_id: str) -> dict[str, Any] | None:
    rows = _request("GET", "profiles", access_token, params={"select": "id,email,display_name,role,active", "id": f"eq.{user_id}", "limit": "1"})
    return rows[0] if rows else None


def save_calculation(data: dict[str, Any], access_token: str) -> int:
    payload = {k: data[k] for k in ("username", "display_name", "cci", "edificada_2025", "terreno_2025", "total_2025", "value_epoch", "index_name", "start_date", "end_date", "corrected_1000", "factor", "result_x", "difference", "difference_percent", "source_smar", "notes")}
    rows = _request("POST", "calculations", access_token, json=payload, params={"select": "id"}, prefer="return=representation")
    if not rows:
        raise RuntimeError("O cálculo não foi retornado pelo banco.")
    return int(rows[0]["id"])


def list_calculations(limit: int = 250, cci: str = "", user_id: str = "", access_token: str = "") -> list[dict[str, Any]]:
    params: dict[str, str] = {"select": "*", "order": "id.desc", "limit": str(limit)}
    if user_id:
        params["user_id"] = f"eq.{user_id}"
    if cci:
        safe = cci.replace("*", "").replace(",", " ")
        params["cci"] = f"ilike.*{safe}*"
    return _request("GET", "calculations", access_token, params=params)


def get_calculation(calc_id: int, access_token: str) -> dict[str, Any] | None:
    rows = _request("GET", "calculations", access_token, params={"select": "*", "id": f"eq.{calc_id}", "limit": "1"})
    return rows[0] if rows else None
