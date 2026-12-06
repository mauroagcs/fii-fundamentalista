import unittest

import pandas as pd

import tier

BOM = {"ticker": "BOAS11", "tipo": "Tijolo", "alavancagem": 2.0, "idade_anos": 12, "giro_3a": 1.0,
       "n_vendas_3a": 1, "gestora": "Kinea", "vacancia": 3.0, "vacancia_cvm": float("nan"), "n_imoveis": 15,
       "maior_receita": 12.0, "valor_mercado": 2e9, "pct_papel": 2.0, "pct_cotas_fii": 3.0,
       "cotistas": 100_000, "liquidez": 5e6}


def tier_de(**muda):
    return tier.avaliar({**BOM, **muda})


class TestTier(unittest.TestCase):
    def test_gabarito_e_tier_1(self):
        r = tier_de()
        self.assertEqual(r["h_tier"], 1)
        self.assertEqual(r["h_falhas"], [])

    def test_falhas_descem_de_prateleira(self):
        self.assertEqual(tier_de(gestora=None)["h_tier"], 2)
        self.assertEqual(tier_de(gestora=None, idade_anos=3)["h_tier"], 2)
        self.assertEqual(tier_de(gestora=None, idade_anos=3, valor_mercado=2e8)["h_tier"], 3)
        self.assertEqual(tier_de(gestora=None, idade_anos=3, valor_mercado=2e8, vacancia=30, giro_3a=9,
                                 n_vendas_3a=6)["h_tier"], 4)

    def test_alavancagem(self):
        self.assertEqual(tier_de(alavancagem=15)["h_tier"], 2)  # fundo médio: meia falha
        grande = dict(alavancagem=15, valor_mercado=5e9, n_imoveis=30)
        self.assertEqual(tier_de(**grande)["h_tier"], 1)  # grande e pulverizado tolera 10–20%
        self.assertEqual(tier_de(alavancagem=23)["h_tier"], 4)  # acima de 20%: risco no limite
        self.assertIn("não logo de cara", " ".join(tier_de(alavancagem=35)["h_falhas"]))

    def test_monoimovel_e_quase_mono_vao_para_tier_4(self):
        self.assertEqual(tier_de(n_imoveis=1, maior_receita=100)["h_tier"], 4)  # "tem que querer muito"
        self.assertEqual(tier_de(n_imoveis=3, maior_receita=30)["h_tier"], 4)
        self.assertEqual(tier_de(n_imoveis=4, maior_receita=30)["h_tier"], 2)

    def test_shoppings_menos_rigor(self):
        sh = dict(classe="Shoppings")
        self.assertEqual(tier_de(alavancagem=22, **sh)["h_tier"], 2)  # no limite, mas não grave
        self.assertEqual(tier_de(alavancagem=33, **sh)["h_tier"], 4)
        self.assertEqual(tier_de(pct_cotas_fii=25, **sh)["h_tier"], 1)  # cotas de FIIs de shopping não é mistura
        self.assertEqual(tier_de(pct_cotas_fii=25)["h_tier"], 2)
        self.assertEqual(tier.avaliar({**BOM, **sh, "ticker": "VISC11", "gestora": "Vinci"})["h_tier"], 1)

    def test_muitas_vendas_e_giro_mesmo_com_pouco_ativo(self):
        self.assertEqual(tier_de(giro_3a=1.5, n_vendas_3a=10)["h_pontos"], 2)

    def test_giro_como_estrategia_pesa_dobrado(self):
        um = tier_de(giro_3a=8, n_vendas_3a=2)["h_falhas"]
        dna = tier.avaliar({**BOM, "giro_3a": 8, "n_vendas_3a": 8})
        self.assertEqual(len(um), 1)
        self.assertEqual(dna["h_pontos"], 2)

    def test_riscos_graves(self):
        self.assertEqual(tier_de(cotistas=80)["h_tier"], 4)
        self.assertEqual(tier_de(liquidez=10e3)["h_tier"], 4)
        self.assertEqual(tier_de(tipo="Desenvolvimento")["h_tier"], 4)
        self.assertEqual(tier.avaliar({**BOM, "ticker": "PATL11"})["h_tier"], 4)
        self.assertIsNotNone(tier.avaliar({**BOM, "ticker": "LVBI11"})["h_alerta"])

    def test_papel_e_fof_sem_tier(self):
        self.assertIsNone(tier_de(tipo="Papel")["h_tier"])
        self.assertIsNone(tier_de(tipo="FoF")["h_tier"])

    def test_vacancia_por_imovel_tem_preferencia(self):
        self.assertEqual(tier_de(vacancia=30, vacancia_cvm=4)["h_tier"], 1)

    def test_gestora_e_classe(self):
        self.assertEqual(tier.gestora("KNRI11", "KINEA RENDA IMOBILIARIA FII"), "Kinea")
        self.assertEqual(tier.gestora("HGLG11", "PÁTRIA LOG"), "Pátria")
        self.assertEqual(tier.gestora("XYZW11", "VINCI LOGISTICA FII"), "Vinci")
        self.assertIsNone(tier.gestora("XYZW11", "FUNDO QUALQUER"))
        self.assertEqual(tier.classe("HGLG11", "Tijolo", "Multicategoria"), "Logística")
        self.assertEqual(tier.classe("ABCD11", "Tijolo", "Escritórios"), "Lajes e renda urbana")
        self.assertEqual(tier.classe("MXRF11", "Papel", "Logística"), "Papel (CRI/CRA)")
        self.assertEqual(tier.classe("BPML11", "Tijolo", "Multicategoria", "BTGP SHOPPINGS FII"), "Shoppings")
        self.assertEqual(tier.classe("PLAG11", "Tijolo", "Outros", "PATRIA AGRO FII RL"), "Agro")
        self.assertEqual(tier.classe("ABCD11", "Tijolo", "Residencial"), "Residencial")
        self.assertEqual(tier.classe("ABCD11", "Desenvolvimento", "Residencial"), "Desenvolvimento")
        self.assertEqual(tier.classe("ABCD11", "Híbrido", "Multicategoria", "X FII"), "Multiestratégia")
        self.assertEqual(tier.classe("ABCD11", "Tijolo", "Outros", None), "Outros")

    def test_anexar_sem_trimestral(self):
        t = pd.DataFrame([{**BOM, "raiz": "BOAS", "nome": "KINEA X", "segmento_declarado": "Logística",
                           "inicio_min": "2010-01-01", "ativo_cvm": 1e9}]).drop(columns=["giro_3a", "idade_anos"])
        r = tier.anexar(t, pd.DataFrame()).iloc[0]
        self.assertGreater(r["idade_anos"], 10)
        self.assertEqual(r["classe"], "Logística")
        self.assertIn(r["h_tier"], (1, 2))



class TestMono(unittest.TestCase):
    def test_alerta_de_monoimovel(self):
        self.assertIn("Monoimóvel", tier.concentracao(1, 100))
        self.assertIn("88%", tier.concentracao(2, 88))
        self.assertIn("só 3", tier.concentracao(3, 30))
        self.assertIsNone(tier.concentracao(10, 20))
        self.assertIsNone(tier.concentracao(float("nan"), float("nan")))



class TestOQueE(unittest.TestCase):
    def test_rotulo_do_segmento_outros(self):
        self.assertEqual(tier.o_que_e("XX11", "X", "Desenvolvimento", "Residencial"), "Desenvolvimento residencial")
        self.assertEqual(tier.o_que_e("XX11", "PATRIA AGRO FII", "Tijolo", "Outros"), "Agro")
        self.assertEqual(tier.o_que_e("XX11", "ZAGROS MULTIESTRATÉGIA FII", "Híbrido", "Multicategoria"), "Multiestratégia")
        self.assertEqual(tier.o_que_e("XX11", "BTG HOTEIS FII", "Tijolo", "Hotel"), "Hotel")
        self.assertEqual(tier.o_que_e("XX11", None, "Tijolo", "Outros"), "Outros")

if __name__ == "__main__":
    unittest.main()
