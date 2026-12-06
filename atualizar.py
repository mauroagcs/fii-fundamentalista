"""Atualiza o banco sem interface: tabela do Fundamentus + informes mensais da CVM.

Uso: python atualizar.py [--sem-cvm]
"""
from __future__ import annotations

import sys

import cvm_fii
import cvm_trimestral
import db
import fundamentus_fii

MIN_FIIS = 200  # guarda: se o site devolver pouca coisa, não sobrescreve o banco


def main() -> None:
    m = fundamentus_fii.baixar()
    if len(m) < MIN_FIIS:
        sys.exit(f"Só {len(m)} FIIs no Fundamentus: banco mantido.")
    db.salvar_mercado(m)
    print(f"{len(m)} FIIs do Fundamentus.")
    if "--sem-cvm" not in sys.argv:
        h = cvm_fii.baixar()
        db.salvar_historico(h)
        print(f"{h['raiz'].nunique()} FIIs com histórico na CVM ({len(h)} informes).")
        mapa = h.drop_duplicates("cnpj").set_index("cnpj")["raiz"]
        tri = cvm_trimestral.baixar(mapa)
        db.salvar_trimestral(tri)
        print(f"{tri['n_imoveis'].notna().sum()} FIIs com lista de imóveis (informe trimestral).")


if __name__ == "__main__":
    main()
