from __future__ import annotations
import os, re, logging
from decimal import Decimal
from typing import Optional
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError
from .config import SMAR_URL

log = logging.getLogger(__name__)

def parse_br(raw: str) -> Optional[Decimal]:
    raw = raw.strip().replace("R$", "").replace(" ", "")
    if not raw: return None
    if "," in raw: raw = raw.replace(".", "").replace(",", ".")
    try: return Decimal(raw)
    except Exception: return None

class SmarAutomation:
    """Automação configurável. Sessão isolada por usuário; login sempre humano."""
    def __init__(self):
        self.pw = None
        self.browser = None
        self.context = None
        self.page = None

    async def start(self) -> str:
        if not SMAR_URL:
            raise RuntimeError("SMAR_URL ainda não foi configurada pelo administrador.")
        self.pw = await async_playwright().start()
        # Contexto novo por tentativa; não reutiliza credenciais/sessões de outro servidor.
        self.browser = await self.pw.chromium.launch(headless=True)
        self.context = await self.browser.new_context()
        self.page = await self.context.new_page()
        await self.page.goto(SMAR_URL, wait_until="domcontentloaded", timeout=30000)
        return self.page.url

    async def submit_cci(self, cci: str) -> tuple[Optional[Decimal], Optional[Decimal], str]:
        if not self.page:
            raise RuntimeError("Sessão de automação não iniciada.")
        # ATENÇÃO: esta automação headless só funciona se a sessão já puder autenticar
        # sem interação adicional ou se houver mecanismo institucional autorizado.
        # Para SSO/2FA/CAPTCHA, use o modo manual ou implemente navegador remoto seguro.
        cci_sel = os.getenv("SMAR_CCI_SELECTOR", 'input[name*="cci" i]')
        search_sel = os.getenv("SMAR_SEARCH_SELECTOR", 'button:has-text("Consultar")')
        try:
            await self.page.locator(cci_sel).first.fill(cci, timeout=5000)
            await self.page.locator(search_sel).first.click(timeout=5000)
            await self.page.wait_for_load_state("domcontentloaded", timeout=10000)
            e_sel = os.getenv("SMAR_EDIFICADA_SELECTOR", '[id*="valorAreaEdificada"]')
            t_sel = os.getenv("SMAR_TERRENO_SELECTOR", '[id*="valorAreaTerreno"]')
            e = await self._read(e_sel); t = await self._read(t_sel)
            if e is not None and t is not None:
                return e, t, "Captura automatizada; confirme os valores na fonte."
            body = await self.page.locator("body").inner_text()
            e = self._label(body, r"(?:área\s+edificada|valor\s+área\s+edificada)")
            t = self._label(body, r"(?:área\s+terreno|valor\s+área\s+terreno)")
            return e, t, "Tentativa de extração por texto; confira visualmente."
        except Exception as exc:
            log.warning("Consulta SMAR automatizada falhou: %s", exc)
            return None, None, "Automação indisponível. Utilize o modo manual."
    async def _read(self, selector: str):
        loc = self.page.locator(selector).first
        try: raw = await loc.input_value(timeout=1500)
        except Exception:
            try: raw = await loc.inner_text(timeout=1500)
            except Exception: return None
        return parse_br(raw)
    @staticmethod
    def _label(body: str, label: str):
        m = re.search(rf"{label}\s*[:\-]?\s*(?:R\$\s*)?([\d.]+,\d{{2}}|[\d.]+)", body, re.I)
        return parse_br(m.group(1)) if m else None
    async def close(self):
        if self.context: await self.context.close()
        if self.browser: await self.browser.close()
        if self.pw: await self.pw.stop()
