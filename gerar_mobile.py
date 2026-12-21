"""Gera a prévia mobile (PWA de arquivo único) com os dados atuais.

Uso: python gerar_mobile.py            -> dados/app_mobile.html
     python gerar_mobile.py --site docs -> docs/index.html (GitHub Pages)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import dados_app
import db

RAIZ = Path(__file__).parent
CAMPOS = ["ticker", "nome", "tipo", "classe", "segmento_txt", "segmento_declarado", "gestora", "cotacao", "dy", "pvp", "liquidez",
          "valor_mercado", "vacancia", "n_imoveis", "maior_receita", "n_uf", "cotistas", "var_vp_3a",
          "alavancagem", "idade_anos", "n_vendas_3a", "giro_3a", "pct_imoveis", "pct_papel", "pct_cotas_fii",
          "administrador", "h_tier", "h_falhas", "h_alerta", "mono"]


def _limpo(v):
    if isinstance(v, float) and math.isnan(v):
        return None
    if hasattr(v, "item"):
        return v.item()
    return v


MAX_IMOVEIS = 40  # por fundo: os de maior receita (fundos residenciais chegam a centenas de unidades)


def _r(v, c=1):
    v = _limpo(v)
    return None if v is None else round(float(v), c)


def montar_imoveis(raizes: set[str]) -> dict[str, dict]:
    """Por raiz: im = [[nome, local, % receita, vacância %, participação %, área m², classe]], st = [[setor, %]]."""
    im, st = db.ler_imoveis()
    out: dict[str, dict] = {}
    if im.empty:
        return out
    im = im[im["raiz"].isin(raizes)].copy()
    tri = db.ler_trimestral()
    if not tri.empty:  # vacância informada em pontos percentuais: descartada (ver cvm_trimestral.agregar)
        suspeitas = set(tri.loc[tri["vacancia_suspeita"].astype(bool), "raiz"])
        im.loc[im["raiz"].isin(suspeitas), "vacancia"] = None
    im.loc[im["receita"] < 0, "receita"] = None
    for raiz, g in im.groupby("raiz", sort=False):
        g = g.sort_values(["receita", "area"], ascending=False, na_position="last")
        cl = g["classe"].fillna("")
        out[raiz] = {
            "im": [[r.nome, _limpo(r.local), _r(r.receita), _r(r.vacancia), _r(r.participacao, 2), _r(r.area, 0),
                    "" if c == "renda acabados" else c] for r, c in zip(g.head(MAX_IMOVEIS).itertuples(), cl.head(MAX_IMOVEIS))],
            "n": len(g), "em": g["data"].iloc[0],
        }
    if not st.empty:
        for raiz, g in st[st["raiz"].isin(out.keys())].groupby("raiz"):
            out[raiz]["st"] = [[r.setor, _r(r.pct)] for r in g.itertuples()]
    return out


def dados() -> dict:
    t = dados_app.tabela()
    fiis = [{k: _limpo(r.get(k)) for k in CAMPOS} for r in t.to_dict("records")]
    imoveis = montar_imoveis({f["ticker"][:4] for f in fiis})
    for f in fiis:
        f["h_falhas"] = list(f["h_falhas"] or [])
        if f["ticker"][:4] in imoveis:
            f["imv"] = imoveis[f["ticker"][:4]]
    return {"fiis": fiis, "atualizado": db.meta_get("mercado_em"), "cvm": db.meta_get("historico_em")}


def main() -> None:
    destino = RAIZ / "dados" / "app_mobile.html"
    if "--site" in sys.argv:
        destino = RAIZ / sys.argv[sys.argv.index("--site") + 1] / "index.html"
    destino.parent.mkdir(exist_ok=True)
    D = dados()
    html = (RAIZ / "mobile" / "template.html").read_text(encoding="utf-8")
    html = html.replace("/*__DADOS__*/null", json.dumps(D, ensure_ascii=False, separators=(",", ":")))
    destino.write_text(html, encoding="utf-8")
    print(f"{len(D['fiis'])} FIIs -> {destino} ({len(html) // 1024} KB)")


if __name__ == "__main__":
    main()
