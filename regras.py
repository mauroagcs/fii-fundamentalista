"""Métricas por FII a partir do histórico mensal da CVM e classificação do tipo do fundo.

A classificação em prateleiras (Tier Holder) fica em tier.py.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- classificação
def tipo_do_fundo(mandato, segmento_cvm, pct_cotas_fii, pct_papel, pct_imoveis=None) -> str:
    """Tijolo, Papel, FoF, Híbrido ou Desenvolvimento. Vale primeiro a carteira real (último informe):
    o mandato declarado à CVM costuma ser "Híbrido" até em fundos 100% de imóveis."""
    num = lambda v: isinstance(v, (int, float)) and not np.isnan(v)  # noqa: E731
    if num(pct_cotas_fii) and pct_cotas_fii >= 50:
        return "FoF"
    if num(pct_papel) and pct_papel >= 60:
        return "Papel"
    if num(pct_imoveis) and pct_imoveis >= 60 and mandato != "Desenvolvimento para Venda":
        return "Tijolo"
    m = mandato if isinstance(mandato, str) else ""
    s = segmento_cvm if isinstance(segmento_cvm, str) else ""
    if m.startswith("Títulos") or s.startswith("Títulos"):
        return "Papel"
    if m == "Desenvolvimento para Venda":
        return "Desenvolvimento"
    if m == "Híbrido" or s == "Híbrido":
        return "Híbrido"
    return "Tijolo"


# ---------------------------------------------------------------- métricas do histórico
TEXTOS = ["nome", "mandato", "segmento_cvm", "gestao", "administrador", "inicio"]


def _serie_principal(h: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por mês. Depois da Resolução CVM 175 o mesmo FII aparece como 'Fundo' e como 'Classe'
    (CNPJs diferentes, mesma raiz de ISIN): em cada mês fica o informe de maior patrimônio, e os campos
    de texto vazios herdam o último valor conhecido de qualquer um dos CNPJs."""
    s = (h.sort_values(["mes", "pl"], na_position="first").groupby("mes").tail(1)
         .sort_values("mes").reset_index(drop=True))
    for c in TEXTOS:
        if c in s.columns:
            s[c] = s[c].replace("", np.nan).ffill()
            if s[c].isna().all() and h[c].notna().any():
                s[c] = h[c].dropna().iloc[-1]
    return s


def _nz(v) -> float:
    return 0.0 if v is None or (isinstance(v, float) and np.isnan(v)) else float(v)


def metricas(h: pd.DataFrame) -> dict:
    """h: informes mensais de um FII (uma raiz)."""
    inicio_min = pd.to_datetime(h["inicio"], errors="coerce").min() if "inicio" in h else pd.NaT
    h = _serie_principal(h)
    u = h.iloc[-1]
    ult12, ult24 = h.tail(12), h.tail(24)
    ativo = u.get("ativo") or np.nan
    pct = lambda v: _nz(v) / ativo * 100 if ativo and ativo > 0 else np.nan  # noqa: E731
    papel = sum(_nz(u.get(c)) for c in ("cri", "cri_cra", "lci"))
    vp = h.set_index("mes")["vp_cota"].dropna()
    vp = vp[vp > 0]
    vp_36 = vp.iloc[-37] if len(vp) >= 37 else (vp.iloc[0] if len(vp) else np.nan)
    meses_hist = len(h)
    return {
        "nome": u.get("nome"), "cnpj": u.get("cnpj"), "mandato": u.get("mandato"),
        "segmento_cvm": u.get("segmento_cvm"), "gestao": u.get("gestao"),
        "administrador": u.get("administrador"), "inicio": u.get("inicio"),
        "ult_informe": u.get("mes"), "pl": u.get("pl"), "vp_cota": u.get("vp_cota"),
        "cotistas": u.get("cotistas"),
        "pct_cotistas_pf": _nz(u.get("cotistas_pf")) / u["cotistas"] * 100 if _nz(u.get("cotistas")) else np.nan,
        "pct_imoveis": pct(u.get("imoveis")), "pct_papel": pct(papel), "pct_cotas_fii": pct(u.get("cotas_fii")),
        # Alavancagem como o Holder mede: obrigações do fundo sobre o ativo. Usa o passivo total menos os
        # rendimentos a distribuir (que não são dívida); os campos de securitização e aquisição muitas
        # vezes vêm em branco, o total não.
        "alavancagem": pct(max(_nz(u.get("passivo")) - _nz(u.get("rend_distribuir")),
                               _nz(u.get("obrig_aquisicao")) + _nz(u.get("obrig_securitizacao")))),
        "taxa_adm_ano": ult12["taxa_adm_mes"].sum(min_count=1) * 100,
        "dy_12m_cvm": ult12["dy_mes"].sum(min_count=1) * 100,
        "meses_pagos_12": int((ult12["dy_mes"].fillna(0) > 0).sum()),
        "meses_pagos_24": int((ult24["dy_mes"].fillna(0) > 0).sum()),
        "cv_rendimento": _cv(ult24["dy_mes"]),
        "var_vp_3a": (vp.iloc[-1] / vp_36 - 1) * 100 if len(vp) and vp_36 and vp_36 > 0 else np.nan,
        "amortizou_12m": bool((ult12["amortizacao_mes"].fillna(0) > 0).any()),
        "meses_hist": meses_hist,
        "inicio_min": inicio_min.date().isoformat() if pd.notna(inicio_min) else None,
        "ativo_cvm": u.get("ativo"),
    }


def _cv(s: pd.Series) -> float:
    """Dispersão robusta do rendimento mensal: (P75 − P25) / mediana. O DY mensal da CVM é informado
    pelo administrador e tem erros pontuais (meses negativos ou dobrados), por isso não usa desvio-padrão."""
    s = s.dropna().clip(lower=0)
    if len(s) < 6 or s.median() <= 0:
        return np.nan
    return float((s.quantile(0.75) - s.quantile(0.25)) / s.median())


# Tickers trocados: o ISIN na CVM continua com a raiz antiga. O ticker antigo some da tabela.
RAIZ_CVM = {"PMLL": "MALL"}  # Genial Malls virou Pátria Malls


def raiz_cvm(ticker: str) -> str:
    return RAIZ_CVM.get(ticker[:4], ticker[:4])


def montar_tabela(mercado: pd.DataFrame, historico: pd.DataFrame) -> pd.DataFrame:
    """Junta a tabela do Fundamentus com as métricas da CVM (pela raiz do ticker)."""
    m = mercado.copy()
    m = m[~m["ticker"].str[:4].isin(RAIZ_CVM.values())]
    m["raiz"] = m["ticker"].map(raiz_cvm)
    if historico.empty:
        return m
    mets = pd.DataFrame([{"raiz": r, **metricas(g)} for r, g in historico.groupby("raiz")])
    t = m.merge(mets, on="raiz", how="left")
    t["tipo"] = [tipo_do_fundo(a, b, c, d, e) for a, b, c, d, e in
                 zip(t["mandato"], t["segmento_cvm"], t["pct_cotas_fii"], t["pct_papel"], t["pct_imoveis"])]
    # O segmento é declarado pelo administrador e só descreve imóveis: num fundo de papel ou FoF ele
    # confunde (MXRF11 se declara "Logística"). Nesses casos o segmento passa a ser o próprio tipo.
    t["segmento_declarado"] = t["segmento"]
    t.loc[t["tipo"] == "Papel", "segmento"] = "Papel (CRI/CRA)"
    t.loc[t["tipo"] == "FoF", "segmento"] = "Fundo de fundos"
    return t
