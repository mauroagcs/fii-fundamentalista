"""Histórico mensal dos FIIs a partir dos informes mensais abertos da CVM (dados.cvm.gov.br).

Cada informe traz, por fundo e mês: patrimônio, valor patrimonial da cota, dividend yield do mês,
número de cotistas, taxa de administração, mandato, segmento e composição do ativo.
O ticker sai do ISIN (BRHGLGCTF004 -> raiz HGLG).
"""
from __future__ import annotations

import io
import zipfile
from datetime import date

import pandas as pd
import requests

URL = "https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/inf_mensal_fii_{ano}.zip"
ANOS = 5

GERAL = {"CNPJ_Fundo_Classe": "cnpj", "Data_Referencia": "mes", "Versao": "versao",
         "Nome_Fundo_Classe": "nome", "Codigo_ISIN": "isin", "Mandato": "mandato",
         "Segmento_Atuacao": "segmento_cvm", "Tipo_Gestao": "gestao", "Nome_Administrador": "administrador",
         "Publico_Alvo": "publico_alvo", "Data_Funcionamento": "inicio"}
COMPLEMENTO = {"CNPJ_Fundo_Classe": "cnpj", "Data_Referencia": "mes", "Versao": "versao",
               "Total_Numero_Cotistas": "cotistas", "Numero_Cotistas_Pessoa_Fisica": "cotistas_pf",
               "Valor_Ativo": "ativo", "Patrimonio_Liquido": "pl", "Cotas_Emitidas": "cotas",
               "Valor_Patrimonial_Cotas": "vp_cota", "Percentual_Despesas_Taxa_Administracao": "taxa_adm_mes",
               "Percentual_Rentabilidade_Patrimonial_Mes": "rent_patrimonial_mes",
               "Percentual_Dividend_Yield_Mes": "dy_mes", "Percentual_Amortizacao_Cotas_Mes": "amortizacao_mes"}
ATIVO = {"CNPJ_Fundo_Classe": "cnpj", "Data_Referencia": "mes", "Versao": "versao",
         "Direitos_Bens_Imoveis": "imoveis", "CRI": "cri", "CRI_CRA": "cri_cra", "FII": "cotas_fii",
         "LCI": "lci", "Total_Investido": "total_investido", "Total_Passivo": "passivo",
         "Obrigacoes_Aquisicao_Imoveis": "obrig_aquisicao", "Rendimentos_Distribuir": "rend_distribuir", "Obrigacoes_Securitizacao_Recebiveis": "obrig_securitizacao"}
TEXTO = {"cnpj", "mes", "nome", "isin", "mandato", "segmento_cvm", "gestao", "administrador",
         "publico_alvo", "inicio"}


def _ler(zf: zipfile.ZipFile, parte: str, ano: int, colunas: dict) -> pd.DataFrame:
    nome = f"inf_mensal_fii_{parte}_{ano}.csv"
    if nome not in zf.namelist():
        return pd.DataFrame(columns=list(colunas.values()))
    d = pd.read_csv(zf.open(nome), sep=";", encoding="latin-1", dtype=str)
    d = d[[c for c in colunas if c in d.columns]].rename(columns=colunas)
    for c in d.columns:
        if c not in TEXTO:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    # Reapresentações: fica a última versão de cada fundo/mês.
    return d.sort_values("versao").drop_duplicates(["cnpj", "mes"], keep="last").drop(columns="versao")


def ler_zip(conteudo: bytes, ano: int) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(conteudo)) as zf:
        g = _ler(zf, "geral", ano, GERAL)
        c = _ler(zf, "complemento", ano, COMPLEMENTO)
        a = _ler(zf, "ativo_passivo", ano, ATIVO)
    return g.merge(c, on=["cnpj", "mes"], how="left").merge(a, on=["cnpj", "mes"], how="left")


def raiz_do_isin(isin) -> str | None:
    """BRHGLGCTF004 -> HGLG. ISINs de FII têm 'CTF' nas posições 6–8."""
    if not isinstance(isin, str) or len(isin) != 12 or isin[6:9] != "CTF":
        return None
    return isin[2:6]


def baixar(anos: int = ANOS, hoje: date | None = None) -> pd.DataFrame:
    hoje = hoje or date.today()
    partes = []
    for ano in range(hoje.year - anos + 1, hoje.year + 1):
        r = requests.get(URL.format(ano=ano), timeout=120)
        if r.status_code == 404:
            continue
        r.raise_for_status()
        partes.append(ler_zip(r.content, ano))
    if not partes:
        raise RuntimeError("Nenhum informe mensal de FII baixado da CVM.")
    d = pd.concat(partes, ignore_index=True)
    d["raiz"] = d["isin"].map(raiz_do_isin)
    return d.dropna(subset=["raiz"])
