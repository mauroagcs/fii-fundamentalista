"""Métricas por FII (a partir do histórico mensal da CVM) e o Filtro FII.

ESBOÇO: os critérios e cortes abaixo são provisórios e serão recalibrados com a
metodologia do Holder para FIIs.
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
        "alavancagem": pct(_nz(u.get("obrig_aquisicao")) + _nz(u.get("obrig_securitizacao"))),
        "taxa_adm_ano": ult12["taxa_adm_mes"].sum(min_count=1) * 100,
        "dy_12m_cvm": ult12["dy_mes"].sum(min_count=1) * 100,
        "meses_pagos_12": int((ult12["dy_mes"].fillna(0) > 0).sum()),
        "meses_pagos_24": int((ult24["dy_mes"].fillna(0) > 0).sum()),
        "cv_rendimento": _cv(ult24["dy_mes"]),
        "var_vp_3a": (vp.iloc[-1] / vp_36 - 1) * 100 if len(vp) and vp_36 and vp_36 > 0 else np.nan,
        "amortizou_12m": bool((ult12["amortizacao_mes"].fillna(0) > 0).any()),
        "meses_hist": meses_hist,
    }


def _cv(s: pd.Series) -> float:
    """Dispersão robusta do rendimento mensal: (P75 − P25) / mediana. O DY mensal da CVM é informado
    pelo administrador e tem erros pontuais (meses negativos ou dobrados), por isso não usa desvio-padrão."""
    s = s.dropna().clip(lower=0)
    if len(s) < 6 or s.median() <= 0:
        return np.nan
    return float((s.quantile(0.75) - s.quantile(0.25)) / s.median())


def montar_tabela(mercado: pd.DataFrame, historico: pd.DataFrame) -> pd.DataFrame:
    """Junta a tabela do Fundamentus com as métricas da CVM (pela raiz do ticker)."""
    m = mercado.copy()
    m["raiz"] = m["ticker"].str[:4]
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


# ---------------------------------------------------------------- Filtro FII (provisório)
CRITERIOS = [
    # (rótulo, função(linha) -> bool | None)
    ("Liquidez ≥ R$ 1 mi/dia", lambda r: _ge(r.get("liquidez"), 1e6)),
    ("Valor de mercado ≥ R$ 500 mi", lambda r: _ge(r.get("valor_mercado"), 5e8)),
    ("≥ 10 mil cotistas", lambda r: _ge(r.get("cotistas"), 1e4)),
    ("Pagou rendimento em 11 dos últimos 12 meses", lambda r: _ge(r.get("meses_pagos_12"), 11)),
    ("Rendimento estável (dispersão 24m ≤ 0,5)", lambda r: _le(r.get("cv_rendimento"), 0.5)),
    ("VP/cota não caiu mais de 10% em 3 anos", lambda r: _ge(r.get("var_vp_3a"), -10)),
    ("Taxa de administração ≤ 1,2% a.a.", lambda r: _le(r.get("taxa_adm_ano"), 1.2)),
    ("DY ≤ 16% (DY alto demais costuma ser risco)", lambda r: _le(r.get("dy"), 16)),
    ("Tijolo: vacância ≤ 15%", lambda r: True if r.get("tipo") != "Tijolo" else _le(r.get("vacancia"), 15)),
    ("Tijolo: ≥ 3 imóveis", lambda r: True if r.get("tipo") != "Tijolo" else _ge(r.get("qtd_imoveis"), 3)),
]


def _ok(v) -> bool:
    return v is not None and not (isinstance(v, float) and np.isnan(v))


def _ge(v, lim):
    return bool(v >= lim) if _ok(v) else None


def _le(v, lim):
    return bool(v <= lim) if _ok(v) else None


def avaliar(r: dict) -> dict:
    res = [(rot, f(r)) for rot, f in CRITERIOS]
    passou = sum(1 for _, v in res if v is True)
    sem_dado = [rot for rot, v in res if v is None]
    falhou = [rot for rot, v in res if v is False]
    return {"filtro_pontos": passou, "filtro_total": len(res), "filtro_ok": not falhou and not sem_dado,
            "filtro_falhas": falhou, "filtro_sem_dado": sem_dado}


def anexar_filtro(t: pd.DataFrame) -> pd.DataFrame:
    av = pd.DataFrame([avaliar(r) for r in t.to_dict("records")], index=t.index)
    return pd.concat([t, av], axis=1)
