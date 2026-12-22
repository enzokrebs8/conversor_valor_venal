from __future__ import annotations
import os, re, logging
from decimal import Decimal
from playwright.async_api import async_playwright
from .config import BCB_URL

log = logging.getLogger(__name__)

def parse_br(raw: str):
    raw = raw.strip().replace("R$", "").replace(" ", "")
    if "," in raw: raw = raw.replace(".", "").replace(",", ".")
    try: return Decimal(raw)
    except Exception: return None

async def fetch_corrected_1000(start_date: str, end_date: str):
    """Tenta consultar o BCB. Retorna Decimal ou None para fallback manual."""
    pw = await async_playwright().start()
    browser = await pw.chromium.launch(headless=True)
    page = await browser.new_page()
    try:
        await page.goto(BCB_URL, wait_until="domcontentloaded", timeout=30000)
        index_sel = os.getenv("BCB_INDEX_SELECTOR", "select")
        select = page.locator(index_sel).first
        options = await select.locator("option").all_text_contents()
        index_label = next((x for x in options if "IPC-SP" in x.upper() and "FIPE" in x.upper()), None)
        if not index_label:
            return None, "IPC-SP (FIPE) não identificado; informe o resultado manualmente."
        await select.select_option(label=index_label)
        start_sel = os.getenv("BCB_START_SELECTOR", "")
        end_sel = os.getenv("BCB_END_SELECTOR", "")
        value_sel = os.getenv("BCB_VALUE_SELECTOR", "")
        if not (start_sel and end_sel and value_sel):
            return None, "Seletores de datas/valor ainda não configurados; confira a calculadora e informe o resultado manualmente."
        await page.locator(start_sel).fill(start_date)
        await page.locator(end_sel).fill(end_date)
        await page.locator(value_sel).fill("1000")
        submit_sel = os.getenv("BCB_SUBMIT_SELECTOR", "")
        if submit_sel:
            await page.locator(submit_sel).click()
        else:
            await page.get_by_role("button", name=re.compile("calcular", re.I)).first.click()
        await page.wait_for_timeout(1500)
        result_sel = os.getenv("BCB_RESULT_SELECTOR", "")
        raw = await page.locator(result_sel).inner_text() if result_sel else await page.locator("body").inner_text()
        match = re.search(r"valor\s+corrigido\s*[:\-]?\s*(?:R\$\s*)?([\d.]+,\d{2,}|[\d.]+)", raw, re.I)
        if match:
            return parse_br(match.group(1)), "Resultado capturado; valide o índice, período e moeda na página oficial."
        return None, "Não foi possível identificar o resultado; informe manualmente."
    except Exception as exc:
        log.warning("BCB automation error: %s", exc)
        return None, "Consulta automática indisponível; utilize o valor exibido no BCB."
    finally:
        await browser.close()
        await pw.stop()
