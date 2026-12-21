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
        # ISIN mais recente de cada CNPJ: ticker que mudou (FEXC -> BTCI) e informe preenchido com o ISIN de
        # outro fundo por alguns meses (Península com o do XPML) não juntam imóveis de fundos diferentes
        mapa = h.sort_values("mes").drop_duplicates("cnpj", keep="last").set_index("cnpj")["raiz"]
        tri, imoveis, setores = cvm_trimestral.baixar(mapa, detalhe=True)
        db.salvar_trimestral(tri)
        db.salvar_imoveis(imoveis, setores)
        print(f"{tri['n_imoveis'].notna().sum()} FIIs com lista de imóveis (informe trimestral).")


if __name__ == "__main__":
    main()
