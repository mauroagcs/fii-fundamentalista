import math
import unittest

import pandas as pd

import cvm_fii
import fundamentus_fii
import regras


def historico(raiz="ABCD", meses=36, dy=0.008, vp0=100.0, vp_fim=100.0, cnpj="1"):
    datas = pd.date_range("2023-01-01", periods=meses, freq="MS").strftime("%Y-%m-%d")
    return pd.DataFrame({
        "cnpj": cnpj, "mes": datas, "raiz": raiz, "nome": "FII TESTE", "mandato": "Renda",
        "segmento_cvm": "Logística", "gestao": "Ativa", "administrador": "ADM", "inicio": "2010-01-01",
        "pl": 1e9, "vp_cota": [vp0 + (vp_fim - vp0) * i / (meses - 1) for i in range(meses)],
        "cotistas": 50_000, "cotistas_pf": 49_000, "ativo": 1e9, "imoveis": 9e8, "cri": 0.0,
        "cri_cra": float("nan"), "lci": 0.0, "cotas_fii": 0.0, "obrig_aquisicao": 0.0,
        "obrig_securitizacao": float("nan"), "taxa_adm_mes": 0.0006, "dy_mes": dy,
        "amortizacao_mes": 0.0, "rent_patrimonial_mes": 0.0})


class TestRegras(unittest.TestCase):
    def test_raiz_do_isin(self):
        self.assertEqual(cvm_fii.raiz_do_isin("BRHGLGCTF004"), "HGLG")
        self.assertIsNone(cvm_fii.raiz_do_isin("BRPETRACNPR6"))
        self.assertIsNone(cvm_fii.raiz_do_isin("0"))

    def test_metricas_basicas(self):
        m = regras.metricas(historico(vp_fim=110))
        self.assertEqual(m["meses_pagos_12"], 12)
        self.assertAlmostEqual(m["taxa_adm_ano"], 0.72, places=2)
        self.assertGreater(m["var_vp_3a"], 0)
        self.assertEqual(m["cv_rendimento"], 0)
        self.assertAlmostEqual(m["pct_papel"], 0)  # NaN em CRI_CRA não contamina a soma

    def test_fundo_e_classe_viram_uma_serie(self):
        """Depois da CVM 175, o mesmo FII aparece com dois CNPJs: fica uma linha por mês."""
        a = historico(meses=24, cnpj="fundo")
        b = historico(meses=24, cnpj="classe").assign(pl=2e9, mandato=None)
        s = regras._serie_principal(pd.concat([a, b]))
        self.assertEqual(len(s), 24)
        self.assertTrue((s["cnpj"] == "classe").all())
        self.assertEqual(s["mandato"].iloc[-1], "Renda")

    def test_dispersao_ignora_erro_pontual(self):
        h = historico()
        h.loc[h.index[-3], "dy_mes"] = -0.05  # administrador informou errado um mês
        self.assertLess(regras.metricas(h)["cv_rendimento"], 0.1)

    def test_tipo_do_fundo(self):
        self.assertEqual(regras.tipo_do_fundo("Renda", "Logística", 0, 0), "Tijolo")
        self.assertEqual(regras.tipo_do_fundo("Híbrido", "Híbrido", 10, 70), "Papel")
        self.assertEqual(regras.tipo_do_fundo("Títulos e Valores Mobiliários", "Outros", 90, 0), "FoF")
        self.assertEqual(regras.tipo_do_fundo("Renda", "Shoppings", float("nan"), float("nan")), "Tijolo")
        # mandato "Híbrido" com carteira quase toda em imóveis é tijolo
        self.assertEqual(regras.tipo_do_fundo("Híbrido", "Logística", 2, 5, 85), "Tijolo")
        self.assertEqual(regras.tipo_do_fundo("Híbrido", "Híbrido", 10, 30, 40), "Híbrido")

    def test_filtro(self):
        mercado = pd.DataFrame([{"ticker": "ABCD11", "segmento": "Logística", "cotacao": 100.0, "dy": 9.0,
                                 "pvp": 0.9, "valor_mercado": 1e9, "liquidez": 5e6, "qtd_imoveis": 10,
                                 "vacancia": 5.0, "ffo_yield": 9.0, "preco_m2": 1.0, "aluguel_m2": 1.0, "cap_rate": 9.0}])
        t = regras.anexar_filtro(regras.montar_tabela(mercado, historico()))
        self.assertTrue(t["filtro_ok"].iloc[0], t[["filtro_falhas", "filtro_sem_dado"]].iloc[0].tolist())
        ruim = regras.anexar_filtro(regras.montar_tabela(mercado.assign(vacancia=30.0), historico()))
        self.assertIn("Tijolo: vacância ≤ 15%", ruim["filtro_falhas"].iloc[0])

    def test_parse_fundamentus(self):
        html = ("<table><thead><tr>" + "".join(f"<th>{c}</th>" for c in fundamentus_fii.COLUNAS) +
                "</tr></thead><tbody><tr><td>HGLG11</td><td>Logística</td><td>142,80</td><td>8,50%</td>"
                "<td>9,41%</td><td>0,87</td><td>5.000.000.000</td><td>10.000.000</td><td>20</td>"
                "<td>4.000,00</td><td>300,00</td><td>9,00%</td><td>2,50%</td></tr></tbody></table>")
        d = fundamentus_fii.parse(html)
        self.assertAlmostEqual(d["dy"].iloc[0], 9.41)
        self.assertAlmostEqual(d["cotacao"].iloc[0], 142.80)
        self.assertEqual(d["valor_mercado"].iloc[0], 5e9)
        self.assertFalse(math.isnan(d["vacancia"].iloc[0]))


if __name__ == "__main__":
    unittest.main()
