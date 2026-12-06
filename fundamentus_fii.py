"""Tabela de FIIs do fundamentus.com.br (fii_resultado.php): cotação, DY, P/VP, vacância etc."""
from __future__ import annotations

import io
import time

import pandas as pd
import requests

URL = "https://www.fundamentus.com.br/fii_resultado.php"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

COLUNAS = {
    "Papel": "ticker", "Segmento": "segmento", "Cotação": "cotacao", "FFO Yield": "ffo_yield",
    "Dividend Yield": "dy", "P/VP": "pvp", "Valor de Mercado": "valor_mercado", "Liquidez": "liquidez",
    "Qtd de imóveis": "qtd_imoveis", "Preço do m2": "preco_m2", "Aluguel por m2": "aluguel_m2",
    "Cap Rate": "cap_rate", "Vacância Média": "vacancia",
}
PERCENTUAIS = ["ffo_yield", "dy", "cap_rate", "vacancia"]


class ErroFundamentus(RuntimeError):
    pass


def _pct(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.replace("%", "").str.replace(".", "", regex=False)
                         .str.replace(",", ".", regex=False), errors="coerce")


def parse(html: str) -> pd.DataFrame:
    tabelas = pd.read_html(io.StringIO(html), decimal=",", thousands=".")
    if not tabelas or "Papel" not in tabelas[0].columns:
        raise ErroFundamentus("Tabela de FIIs não encontrada (o site mudou?).")
    d = tabelas[0].rename(columns=COLUNAS)
    faltam = set(COLUNAS.values()) - set(d.columns)
    if faltam:
        raise ErroFundamentus(f"Colunas ausentes no fii_resultado.php: {sorted(faltam)}")
    for c in PERCENTUAIS:
        d[c] = _pct(d[c])
    return d[list(COLUNAS.values())]


def baixar(tentativas: int = 3) -> pd.DataFrame:
    erro = None
    for i in range(tentativas):
        try:
            r = requests.get(URL, headers=HEADERS, timeout=30)
            r.raise_for_status()
            return parse(r.content.decode("iso-8859-1"))
        except (requests.RequestException, ValueError) as e:
            erro = e
            time.sleep(1.5 * (i + 1))
    raise ErroFundamentus(f"Falha ao acessar {URL}: {erro}")
