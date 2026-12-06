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


def dados() -> dict:
    t = dados_app.tabela()
    fiis = [{k: _limpo(r.get(k)) for k in CAMPOS} for r in t.to_dict("records")]
    for f in fiis:
        f["h_falhas"] = list(f["h_falhas"] or [])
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
