from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CENT = Decimal("0.01")

def decimal_br(value: str) -> Decimal:
    raw = value.strip().replace("R$", "").replace(" ", "")
    if not raw:
        raise ValueError("Preencha todos os valores obrigatórios.")
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    try:
        return Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"Valor inválido: {value}") from exc

def money(value: Decimal) -> str:
    q = value.quantize(CENT, rounding=ROUND_HALF_UP)
    return f"{q:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def compute(edificada: Decimal, terreno: Decimal, epoca: Decimal, corrigido_1000: Decimal) -> dict:
    if min(edificada, terreno, epoca) < 0:
        raise ValueError("Valores monetários não podem ser negativos.")
    if corrigido_1000 <= 0:
        raise ValueError("O valor corrigido da base 1.000 deve ser maior que zero.")
    total = edificada + terreno
    factor = corrigido_1000 / Decimal("1000")
    # X representa o valor da época atualizado pelo fator do índice.
    x = epoca * factor
    diff = x - total
    percent = (diff / total * Decimal("100")) if total else Decimal("0")
    return {"total": total, "factor": factor, "x": x, "difference": diff, "percent": percent}
