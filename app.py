"""FII Fundamentalista — screener e ficha de fundos imobiliários. Rode: streamlit run app.py"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

import atualizar
import dados_app
import db
import tier

st.set_page_config(page_title="FII Fundamentalista", page_icon="🏢", layout="wide")

COLUNAS = {
    "ticker": "FII", "h_tier": "Tier", "mono_tag": "Mono", "classe": "Segmento", "gestora": "Gestora", "cotacao": "Cotação",
    "dy": "DY 12m (%)", "pvp": "P/VP", "alavancagem": "Alavancagem (%)", "vacancia": "Vacância (%)",
    "n_imoveis": "Imóveis", "idade_anos": "Anos", "liquidez": "Liquidez (R$)", "valor_mercado": "Valor de mercado (R$)",
}
SOBRE = """
**Tier Holder** é o checklist do método das prateleiras do Holder virado fórmula. Um bom FII de tijolo tem:
pouca alavancagem (ideal zero, até 20% aceitável), mais de 5 anos de histórico, baixo giro da carteira,
gestora ilibada e especializada, imóveis com baixa vacância, diversificação, porte para ter liquidez e
propósito claro (sem misturar imóveis com CRI e cotas de outros FIIs).

- **Tier 1** gabaritou o checklist · **Tier 2** falhou em 1–2 itens · **Tier 3** em 3–4 ·
  **Tier 4** em mais, ou tem um risco grave (alavancagem acima de 20%, ou 30% em shoppings, fundo fechado, sem liquidez,
  liquidação, monoinquilino com contrato perto do fim).
- Monoimóvel (ou fundo de até 3 imóveis) vai para o Tier 4: "tem que querer muito", só dentro de uma minicarteira.
- Em shoppings o rigor é menor: alavancagem de 20–30% conta como uma falha, e ter cotas de outros FIIs de shopping não é mistura.
- Taxa de administração não entra: o mercado já precifica.
- Peso na carteira, dentro de cada segmento: **X** no Tier 1, **X/2** no Tier 2, **X/3** no Tier 3 e
  algo como **1,5%** no Tier 4. Mais fundos bons por segmento reduzem o risco específico.
- Fundos de papel (CRI) e FoF ficam sem tier: o método para recebíveis ainda não foi coberto.

Comparado com as listas do Holder de logística, lajes e shoppings, a fórmula acerta o tier exato de 52 de 65 fundos,
e nenhum fica a mais de um tier de distância.
"""


@st.cache_data(ttl=600)
def carregar() -> pd.DataFrame:
    return dados_app.tabela()


def br(v, casas=2, suf="") -> str:
    if v is None or pd.isna(v):
        return "—"
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".") + suf


def barra_lateral() -> None:
    with st.sidebar:
        st.caption(f"Fundamentus: {db.meta_get('mercado_em') or 'nunca'}  \nCVM: {db.meta_get('historico_em') or 'nunca'}")
        if st.button("🔄 Atualizar dados"):
            with st.spinner("Baixando Fundamentus e CVM…"):
                atualizar.main()
            carregar.clear()
            st.rerun()
        with st.expander("ℹ️ Como funciona o Tier"):
            st.markdown(SOBRE)


def screener(t: pd.DataFrame) -> None:
    st.header("🏢 Screener de FIIs")
    c1, c2, c3, c4, c5 = st.columns(5)
    classes = c1.multiselect("Segmento", sorted(t["classe"].dropna().unique()),
                             help="Como o Holder agrupa a carteira: lajes (com renda urbana), logística, "
                                  "shoppings e papel.")
    tier_max = c2.selectbox("Tier até", [1, 2, 3, 4, "Todos"], index=1,
                            help="Tier 1 = prateleira de cima. 'Todos' inclui papel e FoF, que não têm tier.")
    liq = c3.number_input("Liquidez mínima (R$ mil/dia)", 0, 100_000, 500, step=250)
    pvp_max = c4.number_input("P/VP máximo", 0.0, 5.0, 1.5, step=0.05)
    mono = c5.selectbox("Monoimóveis", ["Com e sem", "Sem monoimóveis", "Só monoimóveis"],
                        help="Monoimóvel: um imóvel só, um imóvel com 45% ou mais da receita, ou até 3 imóveis.")
    f = t[(t["liquidez"].fillna(0) >= liq * 1000) & (t["pvp"].fillna(99) <= pvp_max)]
    if classes:
        f = f[f["classe"].isin(classes)]
    if mono != "Com e sem":
        f = f[f["mono"].notna() == (mono == "Só monoimóveis")]
    f = f.assign(mono_tag=f["mono"].notna().map({True: "🏢", False: ""}))
    if tier_max != "Todos":
        f = f[f["h_tier"].fillna(9) <= tier_max]
    st.caption(f"{len(f)} de {len(t)} FIIs. Ordem: tier e, dentro dele, valor de mercado.")
    v = f.sort_values(["h_tier", "valor_mercado"], ascending=[True, False])[list(COLUNAS)].rename(columns=COLUNAS)
    st.dataframe(v, hide_index=True, width="stretch", column_config={
        "Tier": st.column_config.NumberColumn(format="%d"),
        "Liquidez (R$)": st.column_config.NumberColumn(format="compact"),
        "Valor de mercado (R$)": st.column_config.NumberColumn(format="compact"),
        "Alavancagem (%)": st.column_config.NumberColumn(format="%.0f"),
        "Vacância (%)": st.column_config.NumberColumn(format="%.1f"),
        "Imóveis": st.column_config.NumberColumn(format="%d"),
        "Anos": st.column_config.NumberColumn(format="%.0f")})


def ficha(t: pd.DataFrame) -> None:
    st.header("📄 Ficha do FII")
    tk = st.selectbox("FII", t["ticker"].sort_values(), index=None, placeholder="Escolha um FII")
    if not tk:
        return
    r = t.set_index("ticker").loc[tk]
    st.subheader(f"{tk} — {r.get('nome') or ''}")
    st.caption(f"{r.get('tipo')} · {r.get('classe')} · gestora {r.get('gestora') or '?'} · "
               f"administrador {r.get('administrador') or '?'}")
    a, b, c, d, e = st.columns(5)
    a.metric("Cotação", "R$ " + br(r["cotacao"]))
    b.metric("DY 12m", br(r["dy"], 1, "%"))
    c.metric("P/VP", br(r["pvp"]))
    d.metric("Vacância", br(r.get("vacancia"), 1, "%"))
    e.metric("Cotistas", br(r.get("cotistas"), 0))

    st.markdown(f"### 🎚️ {tier.texto(r.get('h_tier') if pd.notna(r.get('h_tier')) else None)}")
    if r.get("h_alerta"):
        st.warning(r["h_alerta"])
    if r.get("mono"):
        st.warning(f"🏢 {r['mono']}. Se o inquilino sair ou o imóvel perder valor, o fundo inteiro sente. "
                   "Só como parte de uma minicarteira de monoimóveis.")
    if pd.isna(r.get("h_tier")):
        st.caption("Fundos de papel e FoF ainda não têm tier.")
    elif r["h_falhas"]:
        for x in r["h_falhas"]:
            st.markdown(f"- ❌ {x}")
    else:
        st.markdown("- ✅ Passa em todos os itens do checklist")
    a, b, c, d, e = st.columns(5)
    a.metric("Alavancagem", br(r.get("alavancagem"), 0, "%"))
    b.metric("Histórico", br(r.get("idade_anos"), 0, " anos"))
    c.metric("Imóveis vendidos (3 anos)", br(r.get("n_vendas_3a") if pd.notna(r.get("n_vendas_3a")) else 0, 0))
    d.metric("Imóveis", br(r.get("n_imoveis"), 0))
    e.metric("Maior imóvel (% receita)", br(r.get("maior_receita"), 0, "%"))

    h = dados_app.historico_do(tk)
    if not h.empty:
        h = h.assign(mes=pd.to_datetime(h["mes"]), dy_mes=h["dy_mes"] * 100)
        g1, g2 = st.columns(2)
        g1.plotly_chart(px.line(h, x="mes", y="vp_cota", title="Valor patrimonial por cota (R$)"), width="stretch")
        g2.plotly_chart(px.bar(h, x="mes", y="dy_mes", title="Dividend yield do mês (%, informado à CVM)"),
                        width="stretch")
    with st.expander("Composição do ativo (último informe CVM)"):
        st.write({"Imóveis (%)": r.get("pct_imoveis"), "CRI/CRA/LCI (%)": r.get("pct_papel"),
                  "Cotas de outros FIIs (%)": r.get("pct_cotas_fii"), "Estados com imóveis": r.get("n_uf")})


def main() -> None:
    barra_lateral()
    t = carregar()
    if t.empty:
        st.info("Banco vazio: clique em **🔄 Atualizar dados** na barra lateral.")
        return
    pagina = st.sidebar.radio("Tela", ["Screener", "Ficha do FII"])
    if pagina == "Screener":
        screener(t)
    else:
        ficha(t)


main()
