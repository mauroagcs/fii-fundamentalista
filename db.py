"""Persistência local em SQLite (dados/fii.db)."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).parent / "dados" / "fii.db"


def conectar() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.execute("CREATE TABLE IF NOT EXISTS meta (chave TEXT PRIMARY KEY, valor TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS favoritas (ticker TEXT PRIMARY KEY, nota TEXT NOT NULL DEFAULT '', "
                "adicionada_em TEXT)")
    return con


def agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def meta_get(chave: str) -> str | None:
    with closing(conectar()) as con:
        r = con.execute("SELECT valor FROM meta WHERE chave=?", (chave,)).fetchone()
    return r[0] if r else None


def meta_set(chave: str, valor: str) -> None:
    with closing(conectar()) as con, con:
        con.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (chave, valor))


def _salvar(nome: str, df: pd.DataFrame) -> None:
    with closing(conectar()) as con, con:
        df.to_sql(nome, con, if_exists="replace", index=False)
    meta_set(f"{nome}_em", agora())


def _ler(nome: str) -> pd.DataFrame:
    with closing(conectar()) as con:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name=?", (nome,)).fetchone():
            return pd.DataFrame()
        return pd.read_sql(f"SELECT * FROM {nome}", con)


def salvar_mercado(df: pd.DataFrame) -> None:
    _salvar("mercado", df)


def ler_mercado() -> pd.DataFrame:
    return _ler("mercado")


def salvar_historico(df: pd.DataFrame) -> None:
    _salvar("historico", df)


def ler_historico() -> pd.DataFrame:
    return _ler("historico")


def salvar_trimestral(df: pd.DataFrame) -> None:
    _salvar("trimestral", df)


def ler_trimestral() -> pd.DataFrame:
    return _ler("trimestral")


def salvar_imoveis(imoveis: pd.DataFrame, setores: pd.DataFrame) -> None:
    _salvar("imoveis", imoveis)
    _salvar("inquilinos_setor", setores)


def ler_imoveis() -> tuple[pd.DataFrame, pd.DataFrame]:
    return _ler("imoveis"), _ler("inquilinos_setor")


def ler_favoritas() -> pd.DataFrame:
    with closing(conectar()) as con:
        return pd.read_sql("SELECT ticker, nota, adicionada_em FROM favoritas", con)


def favoritar(ticker: str, nota: str = "") -> None:
    with closing(conectar()) as con, con:
        con.execute("INSERT OR IGNORE INTO favoritas VALUES (?,?,?)", (ticker, nota, agora()))


def desfavoritar(ticker: str) -> None:
    with closing(conectar()) as con, con:
        con.execute("DELETE FROM favoritas WHERE ticker=?", (ticker,))
