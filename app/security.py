from __future__ import annotations
import httpx
from .config import SUPABASE_URL, SUPABASE_ANON_KEY


def sign_in(username: str, password: str) -> dict | None:
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        raise RuntimeError("Configure SUPABASE_URL e SUPABASE_ANON_KEY na Vercel.")
    # O campo de login aceita e-mail; contas são administradas no Supabase Auth.
    response = httpx.post(
        f"{SUPABASE_URL}/auth/v1/token",
        params={"grant_type": "password"},
        headers={"apikey": SUPABASE_ANON_KEY},
        json={"email": username.strip().lower(), "password": password},
        timeout=15,
    )
    if response.status_code in (400, 401):
        return None
    response.raise_for_status()
    return response.json()
