"""Monta a tabela completa usada pelo app e pela prévia mobile."""
from __future__ import annotations

import pandas as pd

import db
import regras
import tier


def tabela() -> pd.DataFrame:
    m = db.ler_mercado()
    if m.empty:
        return m
    t = regras.montar_tabela(m, db.ler_historico())
    return tier.anexar(t, db.ler_trimestral())


def historico_do(ticker: str) -> pd.DataFrame:
    h = db.ler_historico()
    if h.empty:
        return h
    return regras._serie_principal(h[h["raiz"] == regras.raiz_cvm(ticker)])
