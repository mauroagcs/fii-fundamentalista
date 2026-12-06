"""Tier Holder para FIIs: o checklist do método das "prateleiras" virado fórmula.

Método (vídeos do Holder sobre carteira de FIIs, logística, lajes e shoppings): um bom FII de tijolo tem
1. pouca alavancagem (ideal zero; até 20% do ativo é aceitável; 30% ou mais "é um não logo de cara");
2. histórico de mais de 5 anos;
3. baixo giro da carteira (não fica vendendo imóvel para distribuir ganho de capital);
4. gestora ilibada, especializada, com histórico;
5. bons imóveis, com baixa vacância e fáceis de realugar;
e, nos rankings, ele também pesa: diversificação (monoimóvel e monoinquilino são risco), porte e
liquidez (abaixo de R$ 300–500 mi a liquidez fica difícil), propósito claro (não misturar imóveis
com CRI e cotas de outros FIIs) e fundo aberto à pessoa física.
Cada item que falha desce o fundo de prateleira: gabaritou = Tier 1, 1–2 falhas = Tier 2,
3–4 falhas = Tier 3, mais que isso ou um risco grave = Tier 4. Taxa de administração não entra
(ele diz que o mercado já precifica). Fundos de papel (CRI) e FoF ficam sem tier: o método
dele para recebíveis não foi coberto nesses vídeos.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- dados manuais (revisar de tempos em tempos)
# Gestora a partir do nome do fundo (CVM) ou do ticker. Fusões recentes: CSHG, VBI e RBR viraram Pátria.
GESTORA_POR_NOME = [
    ("KINEA", "Kinea"), ("PÁTRIA", "Pátria"), ("PATRIA", "Pátria"), ("VBI", "Pátria"), ("CSHG", "Pátria"),
    ("BRESCO", "Bresco"), ("RIO BRAVO", "Rio Bravo"), ("JS REAL", "Safra"), ("SAFRA", "Safra"),
    ("ZAGROS", "Zagros (ex-GGR)"), ("HEDGE", "Hedge"), ("CAPITANIA", "Capitânia"), ("CAPITÂNIA", "Capitânia"),
    ("HSI", "HSI"), ("MAUÁ", "Mauá"), ("GUARDIAN", "Guardian"), ("TELLUS", "Tellus"), ("BRC ", "BR Capital"),
    ("TJK", "BR Capital"), ("BTGP", "BTG Pactual"), ("BTG", "BTG Pactual"), ("BRPR", "BTG Pactual"),
    ("BC FUND", "BTG Pactual"), ("XP ", "XP"), ("BB ", "BB Asset"), ("LEGATUS", "Legatus"), ("VINCI", "Vinci"), ("ALIANZA", "Alianza"), ("TRX", "TRX"),
]
GESTORA_POR_TICKER = {"HGLG": "Pátria", "HGRE": "Pátria", "HGRU": "Pátria", "HGPO": "Pátria", "RBRP": "Pátria",
                      "RBRL": "Pátria", "TOPP": "Pátria", "GGRC": "Zagros (ex-GGR)", "TRBL": "Tellus",
                      "FATN": "BR Capital", "TJKB": "BR Capital", "BRCR": "BTG Pactual", "BROF": "BTG Pactual",
                      "BTWR": "BTG Pactual", "TRXF": "TRX", "ALZR": "Alianza", "XPLG": "XP", "XPML": "XP"}
# Passam no item "gestora": casas especializadas em imóveis, com vários fundos e histórico limpo.
# Ficam de fora as que o Holder aponta conflito de interesse (BTG: caso BRCR; XP: gestão, distribuição e
# estruturação na mesma casa) ou de quem "não é fã" (Vinci), e as que não estão na lista.
GESTORAS_REFERENCIA = {"Kinea", "Pátria", "Bresco", "Rio Bravo", "Safra", "Zagros (ex-GGR)", "Hedge",
                       "Capitânia", "HSI", "Mauá", "Guardian", "Tellus", "BR Capital"}
# Exceções que ele faz fundo a fundo: o VISC11 é o único da Vinci de que ele gosta ("fundo índice" de
# shoppings, que vai de carona nos administradores).
GESTORA_OK_TICKER = {"VISC"}

# Segmento como o Holder agrupa a carteira: renda urbana entra junto com lajes.
CLASSE_POR_SEGMENTO = {"Logística": "Logística", "Escritórios": "Lajes e renda urbana",
                       "Lajes Corporativas": "Lajes e renda urbana", "Varejo": "Lajes e renda urbana",
                       "Hospital": "Lajes e renda urbana", "Shoppings": "Shoppings",
                       "Residencial": "Residencial", "Hotel": "Hotel"}
# Rótulo de o_que_e() -> categoria, para os fundos que não caíram em nenhuma das de cima.
CLASSE_POR_ROTULO = {"Shopping": "Shoppings", "Logística": "Logística", "Lajes": "Lajes e renda urbana",
                     "Renda urbana": "Lajes e renda urbana", "Educacional": "Lajes e renda urbana",
                     "Residencial": "Residencial", "Hotel": "Hotel", "Agro": "Agro",
                     "Desenvolvimento": "Desenvolvimento", "Desenvolvimento residencial": "Desenvolvimento",
                     "Multiestratégia": "Multiestratégia", "Híbrido": "Multiestratégia", "Recebíveis": "Multiestratégia"}
CLASSE_POR_TICKER = {  # fundos "Multicategoria"/"Outros" que os vídeos classificam
    "HGLG": "Logística", "BTLG": "Logística", "KNRI": "Logística", "GGRC": "Logística", "ALZR": "Lajes e renda urbana",
    "HGRU": "Lajes e renda urbana", "TRXF": "Lajes e renda urbana", "JSRE": "Lajes e renda urbana",
    "BRCR": "Lajes e renda urbana", "FATN": "Lajes e renda urbana", "TJKB": "Lajes e renda urbana",
    "RBRP": "Lajes e renda urbana", "KORE": "Lajes e renda urbana", "VINO": "Lajes e renda urbana",
    "RECT": "Lajes e renda urbana", "TEPP": "Lajes e renda urbana", "CXCO": "Lajes e renda urbana",
    "BBRC": "Lajes e renda urbana", "HBCR": "Lajes e renda urbana", "TOPP": "Lajes e renda urbana",
    "BROF": "Lajes e renda urbana", "SPTW": "Lajes e renda urbana", "ERPA": "Lajes e renda urbana",
    "EDGA": "Lajes e renda urbana", "BVAR": "Lajes e renda urbana", "PATL": "Logística", "RBRL": "Logística",
}
# Eventos que mudam a tese (data da informação entre parênteses). "liquidacao" põe o fundo no Tier 4.
EVENTOS = {
    "PATL": ("liquidacao", "Imóveis vendidos ao HGLG; fundo será liquidado (2026)"),
    "RBRL": ("liquidacao", "Imóveis vendidos ao HGLG e pagos em cotas do HGLG; virou um fundo de cotas (2026)"),
    "SARE": ("liquidacao", "Vendendo os imóveis, pagando dívidas e amortizando cotas (2026)"),
    "LVBI": ("aviso", "Incorporação pelo HGLG aprovada em assembleia, falta a CVM: as cotas viram HGLG (2026)"),
    "TOPP": ("aviso", "Compra do HGPO com pagamento pendente; possível incorporação pelo PVBI (2026)"),
    # Riscos que os números não mostram, apontados nos vídeos: põem o fundo no Tier 4.
    "BRCR": ("risco", "Histórico de gestão que destruiu valor (trocas de portfólio, compra alavancada); 'eterno não' (2026)"),
    "GTWR": ("risco", "Monoinquilino: Banco do Brasil, contrato vence em nov/2028 (2026)"),
    "TRBL": ("risco", "Saída dos Correios deixou ~30% de vacância com alavancagem de 18% (2026)"),
    "CXCO": ("risco", "Imóveis vindos da Caixa, com ônus na escritura e opção de recompra pelo banco (2026)"),
    "BBRC": ("risco", "Imóveis vindos do Banco do Brasil, com opção de recompra pelo banco (2026)"),
}

DIVIDA_OK, DIVIDA_LIMITE, DIVIDA_FORA = 10.0, 20.0, 30.0
HISTORICO_ANOS = 5
GIRO_MAX = 5.0          # vendas de imóveis em 3 anos, % do ativo
VACANCIA_MAX = 10.0
MIN_IMOVEIS, MAIOR_IMOVEL_MAX, MONOIMOVEL = 5, 35.0, 45.0
QUASE_MONO = 3
VENDAS_DNA = 5          # nº de imóveis vendidos em 3 anos que caracteriza giro como estratégia
VENDAS_MUITAS = 10      # vendeu 10+ participações em 3 anos: giro é DNA mesmo com % pequena do ativo (XPML)
VACANCIA_OCUPACAO = 80.0  # vacância acima disso num fundo que paga renda normal é a ocupação informada no lugar
PORTE_MIN = 400e6
GRANDE, GRANDE_IMOVEIS = 3e9, 20   # fundo grande e pulverizado tolera alavancagem de 10–20%
COTISTAS_MIN, LIQUIDEZ_MIN = 200, 50e3
MISTURA_MAX = 20.0      # CRI + cotas de FII num fundo de tijolo, % do ativo
TIPOS_COM_TIER = {"Tijolo", "Híbrido", "Desenvolvimento"}


def gestora(ticker: str, nome) -> str | None:
    raiz = ticker[:4]
    if raiz in GESTORA_POR_TICKER:
        return GESTORA_POR_TICKER[raiz]
    n = f" {nome or ''} ".upper()
    for chave, g in GESTORA_POR_NOME:
        if chave in n:
            return g
    return None


def classe(ticker: str, tipo, segmento_declarado, nome=None) -> str:
    if tipo == "Papel":
        return "Papel (CRI/CRA)"
    if tipo == "FoF":
        return "Fundo de fundos"
    if tipo == "Desenvolvimento":
        return "Desenvolvimento"
    c = CLASSE_POR_TICKER.get(ticker[:4]) or CLASSE_POR_SEGMENTO.get(segmento_declarado)
    return c or CLASSE_POR_ROTULO.get(o_que_e(ticker, nome, tipo, segmento_declarado), "Outros")


# O que é cada fundo do segmento "Outros", pelo nome e pelo segmento declarado (primeira regra que bate).
OUTROS_POR_NOME = [
    (("FIAGRO", " AGRO ", "TERRAS", "FAZENDA", "LAVOURA", "TERRAX", "RURAL"), "Agro"),
    (("ENERGIA",), "Energia"), (("HOTE",), "Hotel"), (("EDUCA", "ANHANGUERA"), "Educacional"),
    (("CEMIT",), "Cemitérios"), (("SHOPPING", "MALL", "SHOP "), "Shopping"), (("LOGIST", "LOGÍST", " LOG "), "Logística"),
    (("LAJES", "OFFICE", "CORPORATIV", "FARIA LIM", "TORRE"), "Lajes"),
    (("RENDA URB", "IMÓVEIS URBANOS"), "Renda urbana"),
    (("RESIDEN", "LIVING", "HOUSI", "LOFT", "YUCA", "LUGGO", "FOR YOU", "UNIDADES AUTONOMAS"), "Residencial"),
    (("RECEB", "CREDITO", "CRÉDITO"), "Recebíveis"),
]
OUTROS_POR_TICKER = {"RURA": "Agro"}
OUTROS_POR_SEGMENTO = {"Residencial": "Residencial", "Hotel": "Hotel", "Multicategoria": "Multiestratégia",
                       "Híbrido": "Híbrido", "Títulos e Val. Mob.": "Títulos e valores mobiliários"}


def o_que_e(ticker: str, nome, tipo, segmento_declarado) -> str:
    """Rótulo exibido no lugar de "Outros": desenvolvimento, residencial, agro, hotel..."""
    if tipo == "Desenvolvimento":
        return "Desenvolvimento residencial" if segmento_declarado == "Residencial" else "Desenvolvimento"
    if ticker[:4] in OUTROS_POR_TICKER:
        return OUTROS_POR_TICKER[ticker[:4]]
    n = f" {nome} ".upper() if isinstance(nome, str) else ""
    for chaves, rotulo in OUTROS_POR_NOME:
        if any(c in n for c in chaves):
            return rotulo
    return OUTROS_POR_SEGMENTO.get(segmento_declarado, "Outros")


def _num(v) -> float:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return np.nan
    return v


def concentracao(n_im, maior) -> str | None:
    """Alerta de monoimóvel: um imóvel só, um imóvel que rende quase metade da receita, ou 2–3 imóveis."""
    n_im, maior = _num(n_im), _num(maior)
    if np.isnan(n_im) or n_im < 1:
        return None
    if n_im <= 1:
        return "Monoimóvel: toda a renda vem de um único imóvel"
    if not np.isnan(maior) and maior >= MONOIMOVEL:
        return f"Quase monoimóvel: um imóvel rende {maior:.0f}% da receita"
    if n_im <= QUASE_MONO:
        return f"Quase monoimóvel: só {n_im:.0f} imóveis"
    return None


def avaliar(r: dict) -> dict:
    """Checklist de um fundo. Devolve itens (rótulo, peso da falha, texto) e o tier."""
    tk = r["ticker"]
    if r.get("tipo") not in TIPOS_COM_TIER:
        return {"h_tier": None, "h_falhas": [], "h_pontos": None, "h_alerta": None}
    falhas: list[tuple[str, float]] = []
    grave: list[str] = []
    teto = 1

    # 1. alavancagem (dívida = recebíveis securitizados + imóveis comprados a prazo)
    div = _num(r.get("alavancagem"))
    shopping = r.get("classe") == "Shoppings"
    if np.isnan(div):
        falhas.append(("Alavancagem sem dado", 0.5))
    elif div >= DIVIDA_FORA:
        grave.append(f"Alavancagem de {div:.0f}% do ativo (≥ 30% é um não logo de cara)")
    elif div > DIVIDA_LIMITE and shopping:
        # em shoppings ele pede menos rigor ("não se apegue muito a essa alavancagem"): HSML com 22% é
        # "o limite" e ainda fica em decente; HGBS com dívida recente segue hold eterno
        falhas.append((f"Alavancagem de {div:.0f}% do ativo (no limite)", 1))
    elif div > DIVIDA_LIMITE:
        grave.append(f"Alavancagem de {div:.0f}% do ativo (acima de 20%: risco no limite)")
    elif div > DIVIDA_OK:
        grande = _num(r.get("valor_mercado")) >= GRANDE and _num(r.get("n_imoveis")) >= GRANDE_IMOVEIS
        if not grande:  # num fundo pequeno e concentrado a mesma dívida pesa mais
            falhas.append((f"Alavancagem de {div:.0f}% do ativo (aceitável, mas o ideal é perto de zero)", 0.5))

    # 2. histórico
    anos = _num(r.get("idade_anos"))
    if np.isnan(anos) or anos < HISTORICO_ANOS:
        falhas.append(("Histórico menor que 5 anos" if not np.isnan(anos) else "Histórico sem dado", 1))

    # 3. giro
    giro, n_vendas = _num(r.get("giro_3a")), _num(r.get("n_vendas_3a"))
    if not np.isnan(n_vendas) and n_vendas >= VENDAS_MUITAS and not (giro > GIRO_MAX):
        falhas.append((f"Giro como estratégia: vendeu {n_vendas:.0f} imóveis ou participações em 3 anos", 2))
    elif not np.isnan(giro) and giro > GIRO_MAX:
        if not np.isnan(n_vendas) and n_vendas >= VENDAS_DNA:
            falhas.append((f"Giro como estratégia: vendeu {n_vendas:.0f} imóveis ({giro:.0f}% do ativo) em 3 anos", 2))
        else:
            falhas.append((f"Giro alto: vendeu imóveis equivalentes a {giro:.0f}% do ativo em 3 anos", 1))

    # 4. gestora
    g = r.get("gestora")
    g = g if isinstance(g, str) else None
    if g not in GESTORAS_REFERENCIA and tk[:4] not in GESTORA_OK_TICKER:
        falhas.append((f"Gestora fora da lista de referência ({g or 'não identificada'})", 1))

    # 5. bons imóveis: vacância
    vac = _num(r.get("vacancia_cvm"))  # por imóvel, do último informe trimestral
    if np.isnan(vac) and not r.get("vacancia_suspeita"):
        vac = _num(r.get("vacancia"))
    if not np.isnan(vac) and vac > VACANCIA_MAX:
        falhas.append((f"Vacância de {vac:.0f}%", 1 if vac <= 20 else 2))

    # 6. diversificação
    n_im, maior = _num(r.get("n_imoveis")), _num(r.get("maior_receita"))
    if maior == 0:
        maior = np.nan  # alguns administradores não preenchem a fatia de cada imóvel
    if not np.isnan(n_im):
        if n_im <= 1 or (not np.isnan(maior) and maior >= MONOIMOVEL):
            # "tem que querer muito": só como parte de uma minicarteira de monoimóveis
            falhas.append(("Monoimóvel ou um imóvel concentra a receita", 1))
            teto = 4
        elif n_im < MIN_IMOVEIS or (not np.isnan(maior) and maior > MAIOR_IMOVEL_MAX):
            falhas.append((f"Pouco diversificado ({n_im:.0f} imóveis"
                           + (f", o maior rende {maior:.0f}% da receita)" if not np.isnan(maior) else ")"), 1))
            if n_im <= QUASE_MONO:  # "fundo antigo estagnado com dois ou três imóveis": não tem propósito
                teto = 4

    # 7. porte e liquidez
    vm = _num(r.get("valor_mercado"))
    if not np.isnan(vm) and vm < PORTE_MIN:
        falhas.append((f"Fundo pequeno (R$ {vm / 1e6:.0f} mi): liquidez pode ser difícil", 1))

    # 8. propósito claro. Em shoppings, ter cotas de outros FIIs de shopping é o jeito comum de deter
    # participação (HGBS tem ~20% em WPLZ, PQDP, FLRP, ABCP...): ali só CRI conta como mistura.
    mistura = np.nansum([_num(r.get("pct_papel")), np.nan if shopping else _num(r.get("pct_cotas_fii"))])
    if mistura > MISTURA_MAX:
        falhas.append((f"Mistura imóveis com {mistura:.0f}% em CRI e cotas de FIIs", 1))

    # riscos graves
    cot, liq = _num(r.get("cotistas")), _num(r.get("liquidez"))
    if not np.isnan(cot) and cot < COTISTAS_MIN:
        grave.append(f"Só {cot:.0f} cotistas: na prática um fundo fechado")
    elif not np.isnan(liq) and liq < LIQUIDEZ_MIN:
        grave.append(f"Liquidez de R$ {liq / 1e3:.0f} mil/dia: passa dias sem negócio")
    if r.get("tipo") == "Desenvolvimento":
        grave.append("Fundo de desenvolvimento (constrói para vender)")
    ev = EVENTOS.get(tk[:4])
    if ev and ev[0] in ("liquidacao", "risco"):
        grave.append(ev[1])

    pontos = sum(p for _, p in falhas)
    tier = 1 if pontos == 0 else 2 if pontos <= 2 else 3 if pontos <= 4 else 4
    tier = max(tier, teto)
    if grave:
        tier = 4
    return {"h_tier": tier, "h_pontos": pontos, "h_falhas": [t for t, _ in falhas] + grave,
            "h_alerta": ev[1] if ev and ev[0] == "aviso" else None}


def anexar(t: pd.DataFrame, trimestral: pd.DataFrame) -> pd.DataFrame:
    t = t.copy()
    if not trimestral.empty:
        t = t.merge(trimestral, on="raiz", how="left")
    else:
        for c in ("n_imoveis", "maior_receita", "n_uf", "vacancia_cvm", "vendas_imoveis_3a", "n_vendas_3a", "inicio_tri"):
            t[c] = np.nan
    inicio = pd.concat([pd.to_datetime(t.get("inicio_min"), errors="coerce"),
                        pd.to_datetime(t["inicio_tri"], errors="coerce")], axis=1).min(axis=1)
    if "vacancia_suspeita" in t:  # vacância informada em formato errado: não exibe nem usa
        t.loc[t["vacancia_suspeita"].fillna(False).astype(bool), "vacancia"] = np.nan
    # vacância perto de 100% num fundo que distribui renda normal: o administrador informou a ocupação
    dy = pd.to_numeric(t.get("dy"), errors="coerce")
    for c in ("vacancia", "vacancia_cvm"):
        ocup = (pd.to_numeric(t[c], errors="coerce") >= VACANCIA_OCUPACAO) & (dy >= 5)
        t.loc[ocup, c] = np.nan
    t["idade_anos"] = (pd.Timestamp.today() - inicio).dt.days / 365.25
    t["giro_3a"] = t["vendas_imoveis_3a"] / t["ativo_cvm"] * 100
    t["gestora"] = [gestora(a, b) for a, b in zip(t["ticker"], t["nome"])]
    t["classe"] = [classe(a, b, c, d) for a, b, c, d in zip(t["ticker"], t["tipo"], t["segmento_declarado"], t["nome"])]
    t["segmento_txt"] = [o_que_e(a, b, c, d) if cl in ("Outros", "Desenvolvimento") else cl for a, b, c, d, cl in
                          zip(t["ticker"], t["nome"], t["tipo"], t["segmento_declarado"], t["classe"])]
    t["mono"] = [concentracao(a, b if _num(b) != 0 else np.nan) for a, b in zip(t["n_imoveis"], t["maior_receita"])]
    av = pd.DataFrame([avaliar(r) for r in t.to_dict("records")], index=t.index)
    return pd.concat([t, av], axis=1)


def texto(tier) -> str:
    return {1: "Tier 1 · prateleira de cima", 2: "Tier 2", 3: "Tier 3", 4: "Tier 4 · risco alto"}.get(tier, "sem tier")
