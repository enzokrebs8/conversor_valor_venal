# Conversor de Valor Venal — Vercel + Supabase

Leia primeiro `PUBLICAR_VERCEL_SUPABASE.md`.

Esta edição usa Supabase Auth + PostgreSQL, políticas RLS e deploy serverless na Vercel (runtime Python/FastAPI). A integração SMAR APD é manual nesta versão; automação fica para etapa futura autorizada.

Para desenvolvimento local:
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
