"""Informes trimestrais de FII da CVM: lista de imóveis, vendas e compras de imóveis.

Daqui saem as medidas do checklist do Holder que o informe mensal não tem:
- diversificação: nº de imóveis para renda, fatia do maior imóvel na receita, nº de estados;
- vacância por imóvel (média ponderada pela receita);
- giro da carteira: receita com venda de imóveis e nº de imóveis vendidos nos últimos 3 anos.
"""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date

import numpy as np
import pandas as pd
import requests

URL = "https://dados.cvm.gov.br/dados/FII/DOC/INF_TRIMESTRAL/DADOS/inf_trimestral_fii_{ano}.zip"
ANOS = 4
UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()
RE_UF = re.compile(r"\b(" + "|".join(UFS) + r")\b")


def _ler(zf: zipfile.ZipFile, parte: str, ano: int, colunas: list[str]) -> pd.DataFrame:
    nome = f"inf_trimestral_fii_{parte}_{ano}.csv"
    if nome not in zf.namelist():
        return pd.DataFrame(columns=colunas)
    d = pd.read_csv(zf.open(nome), sep=";", encoding="latin-1", dtype=str)
    return d[[c for c in colunas if c in d.columns]]


def ler_zip(conteudo: bytes, ano: int) -> dict[str, pd.DataFrame]:
    with zipfile.ZipFile(io.BytesIO(conteudo)) as zf:
        return {
            "geral": _ler(zf, "geral", ano, ["CNPJ_Fundo_Classe", "Data_Referencia", "Codigo_ISIN", "Data_Funcionamento"]),
            "imovel": _ler(zf, "imovel", ano, ["CNPJ_Fundo_Classe", "Data_Referencia", "Versao", "Classe", "Nome_Imovel",
                                               "Endereco", "Percentual_Vacancia", "Percentual_Receitas_FII"]),
            "resultado": _ler(zf, "resultado_contabil_financeiro", ano,
                              ["CNPJ_Fundo_Classe", "Data_Referencia", "Versao", "Receita_Venda_Investimento_Contabil",
                               "Receita_Aluguel_Investimento_Financeiro"]),
            "alienacao": _ler(zf, "alienacao_imovel", ano, ["CNPJ_Fundo_Classe", "Data_Referencia", "Nome_Imovel"]),
        }


def agregar(partes: dict[str, pd.DataFrame], cnpj_raiz: pd.Series, desde: str) -> pd.DataFrame:
    """Uma linha por raiz de ticker com as medidas de imóveis e giro."""
    def com_raiz(d):
        d = d.copy()
        d["raiz"] = d["CNPJ_Fundo_Classe"].map(cnpj_raiz)
        return d.dropna(subset=["raiz"])

    im = com_raiz(partes["imovel"])
    im = im[im["Classe"].str.contains("renda", case=False, na=False)]
    for c in ("Percentual_Vacancia", "Percentual_Receitas_FII"):
        im[c] = pd.to_numeric(im[c], errors="coerce")
    im = im[im["Data_Referencia"] == im.groupby("raiz")["Data_Referencia"].transform("max")]
    im = im.sort_values("Versao").drop_duplicates(["raiz", "Nome_Imovel", "Endereco"], keep="last")
    im["uf"] = im["Endereco"].fillna("").str.upper().str.extract(RE_UF)[0]
    peso = im["Percentual_Receitas_FII"].fillna(0)
    im["_vac_p"] = im["Percentual_Vacancia"] * peso
    im["_peso"] = peso.where(im["Percentual_Vacancia"].notna(), 0)
    a = im.groupby("raiz").agg(n_imoveis=("Nome_Imovel", "size"), maior_receita=("Percentual_Receitas_FII", "max"),
                               n_uf=("uf", "nunique"), _vp=("_vac_p", "sum"), _p=("_peso", "sum"),
                               imoveis_em=("Data_Referencia", "max"))
    a["vacancia_cvm"] = np.where(a["_p"] > 0, a["_vp"] / a["_p"] * 100, np.nan)
    # Alguns administradores preenchem a vacância em pontos percentuais ("1" querendo dizer 1%), o que
    # no formato da CVM vira 100%. Se metade ou mais dos imóveis com vacância vem com exatamente 1, a
    # vacância do informe é descartada, e a do
    # Fundamentus também (ele copia o mesmo informe).
    nz = im[im["Percentual_Vacancia"] > 0]
    uns = nz.assign(_um=nz["Percentual_Vacancia"].eq(1)).groupby("raiz")["_um"].agg(["mean", "size"])
    suspeita = uns[(uns["size"] >= 3) & (uns["mean"] >= 0.5)].index
    a.loc[a.index.isin(suspeita), "vacancia_cvm"] = np.nan
    a["vacancia_suspeita"] = a.index.isin(suspeita)
    a["maior_receita"] = a["maior_receita"] * 100
    a = a.drop(columns=["_vp", "_p"])

    rs = com_raiz(partes["resultado"])
    rs = rs[rs["Data_Referencia"] >= desde]
    rs["venda"] = pd.to_numeric(rs["Receita_Venda_Investimento_Contabil"], errors="coerce")
    rs = rs.sort_values("Versao").drop_duplicates(["CNPJ_Fundo_Classe", "Data_Referencia"], keep="last")
    a = a.join(rs.groupby("raiz")["venda"].sum().rename("vendas_imoveis_3a"), how="outer")

    al = com_raiz(partes["alienacao"])
    al = al[al["Data_Referencia"] >= desde].drop_duplicates(["raiz", "Nome_Imovel"])
    a = a.join(al.groupby("raiz").size().rename("n_vendas_3a"), how="outer")

    g = com_raiz(partes["geral"])
    a = a.join(g.groupby("raiz")["Data_Funcionamento"].min().rename("inicio_tri"), how="outer")
    return a.reset_index()


def baixar(cnpj_raiz: pd.Series, anos: int = ANOS, hoje: date | None = None) -> pd.DataFrame:
    hoje = hoje or date.today()
    junto: dict[str, list] = {}
    for ano in range(hoje.year - anos + 1, hoje.year + 1):
        r = requests.get(URL.format(ano=ano), timeout=120)
        if r.status_code == 404:
            continue
        r.raise_for_status()
        for k, v in ler_zip(r.content, ano).items():
            junto.setdefault(k, []).append(v)
    partes = {k: pd.concat(v, ignore_index=True) for k, v in junto.items()}
    # O informe trimestral também traz o ISIN: completa o mapa CNPJ -> raiz.
    g = partes["geral"].dropna(subset=["Codigo_ISIN"])
    extra = g.drop_duplicates("CNPJ_Fundo_Classe", keep="last").set_index("CNPJ_Fundo_Classe")["Codigo_ISIN"].str[2:6]
    extra = extra[g.drop_duplicates("CNPJ_Fundo_Classe", keep="last").set_index("CNPJ_Fundo_Classe")["Codigo_ISIN"].str[6:9] == "CTF"]
    mapa = pd.concat([cnpj_raiz, extra])
    mapa = mapa[~mapa.index.duplicated()]
    desde = date(hoje.year - 3, hoje.month, 1).isoformat()
    return agregar(partes, mapa, desde)
