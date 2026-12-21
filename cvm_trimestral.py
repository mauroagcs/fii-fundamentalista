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
                                               "Endereco", "Area", "Outras_Caracteristicas_Relevantes",
                                               "Percentual_Vacancia", "Percentual_Receitas_FII"]),
            "inquilino": _ler(zf, "imovel_renda_acabado_inquilino", ano,
                              ["CNPJ_Fundo_Classe", "Data_Referencia", "Versao", "Nome_Imovel", "Setor_Atuacao",
                               "Percentual_Receitas_FII"]),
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


RE_LOCAL = re.compile(r"([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ .'-]{1,40}?)\s*(?:-|/|,|\()\s*(" + "|".join(UFS) + r")\b")
RE_PART = re.compile(r"(\d{1,3}(?:[.,]\d+)?)\s*%")
RE_PART_TXT = re.compile(r"(particip|detém|detem|fração|fracao|aquisição de|adquirid|propriedade|possui)", re.I)
SETOR_LIXO = re.compile(r"^(setor\s*\w*|-+|n/?a|vago|vaga|vacante|0|nan|não se aplica|nao se aplica)$", re.I)
NAO_LOCAL = {"SEM COMPLEMENTO", "BRASIL", "CEP", "SALA", "LOJA", "BLOCO", "TORRE", "LOTE", "QUADRA", "CENTRO",
             "ZONA RURAL", "ZONA URBANA", "N/A", "NA", "NÃO POSSUI INFORMAÇÃO APRESENTADA", "S/N"}
RE_LOGRADOURO = re.compile(r"^(r\.?|rua|av\.?|avenida|al\.?|alameda|rod\.?|rodovia|estr\.?|estrada|pça\.?|praça|travessa|tv\.?|"
                           r"largo|via|bairro|parque|jardim|jd\.?|vila|km|quadra|lote|loja|sala|conjunto|cj\.?|andar|bloco)\b", re.I)


def _titulo(txt: str) -> str:
    return re.sub(r"\b(De|Da|Do|Das|Dos|E)\b", lambda m: m.group(1).lower(), txt.title())


def local_resumido(endereco) -> str | None:
    """'Rua X, 10 - Jardim, Campinas - SP, 13050-913' -> 'Campinas/SP'. Sem UF reconhecível: None."""
    if not isinstance(endereco, str):
        return None
    achados = list(RE_LOCAL.finditer(endereco.upper()))
    if not achados:
        # sem UF: fica o último trecho do endereço, se parecer nome de cidade ("..., Barueri")
        pedacos = [p.strip(" .") for p in re.split(r",| - | – ", endereco) if p.strip(" .")]
        if len(pedacos) < 2:
            return None
        ult = pedacos[-1]
        if (len(ult) < 3 or len(ult) > 40 or re.search(r"\d", ult) or ult.upper() in NAO_LOCAL
                or RE_LOGRADOURO.match(ult)):
            return None
        return _titulo(re.sub(r"^cidade de ", "", ult, flags=re.I))
    m = achados[-1]
    cidade = re.split(r"[,\-–]", endereco[m.start(1):m.end(1)])[-1].strip(" .'")
    if len(cidade) < 3 or cidade.upper() in NAO_LOCAL or re.search(r"\d", cidade):
        return m.group(2)
    return f"{_titulo(cidade)}/{m.group(2)}"


def participacao(nome, outras) -> float | None:
    """Fatia do fundo no imóvel, quando o administrador a escreve (no nome ou nas características)."""
    for txt, precisa_palavra in ((nome, False), (outras, True)):
        if not isinstance(txt, str):
            continue
        m = RE_PART.search(txt)
        if m and (not precisa_palavra or RE_PART_TXT.search(txt)):
            v = float(m.group(1).replace(",", "."))
            if 0 < v <= 100:
                return v
    return None


def detalhar(partes: dict[str, pd.DataFrame], cnpj_raiz: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Lista de imóveis (último trimestre de cada fundo) e setores dos inquilinos (% da receita do fundo)."""
    im = partes["imovel"].copy()
    im["raiz"] = im["CNPJ_Fundo_Classe"].map(cnpj_raiz)
    im = im.dropna(subset=["raiz"])
    im = im[im["Data_Referencia"] == im.groupby("raiz")["Data_Referencia"].transform("max")]
    # quando o fundo tem dois CNPJs (fundo e classe), fica o que informou mais imóveis
    n = im.groupby(["raiz", "CNPJ_Fundo_Classe"]).size().rename("_n").reset_index()
    n = n.sort_values("_n").drop_duplicates("raiz", keep="last")
    im = im.merge(n[["raiz", "CNPJ_Fundo_Classe"]], on=["raiz", "CNPJ_Fundo_Classe"])
    im["_v"] = pd.to_numeric(im["Versao"], errors="coerce")
    im = im[im["_v"] == im.groupby("raiz")["_v"].transform("max")]
    im = im.sort_values("_v").drop_duplicates(["raiz", "Nome_Imovel", "Endereco", "Classe"], keep="last")
    for c in ("Percentual_Vacancia", "Percentual_Receitas_FII", "Area"):
        im[c] = pd.to_numeric(im[c], errors="coerce")
    imoveis = pd.DataFrame({
        "raiz": im["raiz"], "data": im["Data_Referencia"],
        "nome": im["Nome_Imovel"].str.strip(),
        "local": im["Endereco"].map(local_resumido),
        "classe": im["Classe"].str.replace("Imóveis para ", "", regex=False),
        "area": im["Area"],
        "receita": im["Percentual_Receitas_FII"] * 100,
        "vacancia": im["Percentual_Vacancia"] * 100,
        "participacao": [participacao(a, b) for a, b in zip(im["Nome_Imovel"], im["Outras_Caracteristicas_Relevantes"])],
    }).sort_values(["raiz", "receita", "area"], ascending=[True, False, False])

    iq = partes["inquilino"].copy()
    iq["raiz"] = iq["CNPJ_Fundo_Classe"].map(cnpj_raiz)
    iq = iq.merge(im[["raiz", "CNPJ_Fundo_Classe", "Data_Referencia"]].drop_duplicates(), on=["raiz", "CNPJ_Fundo_Classe", "Data_Referencia"])
    iq["_v"] = pd.to_numeric(iq["Versao"], errors="coerce")
    iq = iq[iq["_v"] == iq.groupby("raiz")["_v"].transform("max")]
    iq["setor"] = (iq["Setor_Atuacao"].fillna("").str.replace(r"Setor(\d+|N)$", "", regex=True)
                   .str.strip(' "').str.replace(r"\s+", " ", regex=True))
    iq = iq[~iq["setor"].str.match(SETOR_LIXO) & iq["setor"].ne("")]
    iq["setor"] = iq["setor"].str[0].str.upper() + iq["setor"].str[1:]
    iq["pct"] = pd.to_numeric(iq["Percentual_Receitas_FII"], errors="coerce") * 100
    setores = (iq.groupby(["raiz", iq["setor"].str.lower()]).agg(setor=("setor", "first"), pct=("pct", "sum"))
               .reset_index(level=1, drop=True).reset_index())
    setores = setores[setores["pct"] > 0.05].sort_values(["raiz", "pct"], ascending=[True, False])
    return imoveis.reset_index(drop=True), setores.reset_index(drop=True)


def baixar(cnpj_raiz: pd.Series, anos: int = ANOS, hoje: date | None = None, detalhe: bool = False):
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
    a = agregar(partes, mapa, desde)
    return (a, *detalhar(partes, mapa)) if detalhe else a
