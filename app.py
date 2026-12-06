"""FII Fundamentalista — screener e ficha de fundos imobiliários. Rode: streamlit run app.py"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

import atualizar
import dados_app
import db

st.set_page_config(page_title="FII Fundamentalista", page_icon="🏢", layout="wide")

COLUNAS = {
    "ticker": "FII", "tipo": "Tipo", "segmento": "Segmento", "cotacao": "Cotação", "dy": "DY 12m (%)",
    "pvp": "P/VP", "liquidez": "Liquidez (R$)", "valor_mercado": "Valor de mercado (R$)",
    "vacancia": "Vacância (%)", "qtd_imoveis": "Imóveis", "cotistas": "Cotistas",
    "meses_pagos_12": "Meses pagos (12m)", "var_vp_3a": "VP/cota 3a (%)", "taxa_adm_ano": "Taxa adm. (% a.a.)",
    "filtro_pontos": "Filtro FII",
}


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


def screener(t: pd.DataFrame) -> None:
    st.header("🏢 Screener de FIIs")
    c0, c1, c2, c3, c4 = st.columns(5)
    tipos = c0.multiselect("Tipo", sorted(t["tipo"].dropna().unique()),
                           help="No que o fundo investe: imóveis (Tijolo), crédito (Papel), cotas de FIIs (FoF)…")
    segs = c1.multiselect("Segmento", sorted(t["segmento"].dropna().unique()),
                          help="Setor do imóvel: logística, shoppings, lajes corporativas…")
    so_filtro = c2.toggle("Só quem passa no Filtro FII", value=True)
    liq = c3.number_input("Liquidez mínima (R$ mil/dia)", 0, 100_000, 1000, step=500)
    pvp_max = c4.number_input("P/VP máximo", 0.0, 5.0, 1.2, step=0.05)
    f = t[(t["liquidez"].fillna(0) >= liq * 1000) & (t["pvp"].fillna(99) <= pvp_max)]
    if tipos:
        f = f[f["tipo"].isin(tipos)]
    if segs:
        f = f[f["segmento"].isin(segs)]
    if so_filtro:
        f = f[f["filtro_ok"]]
    st.caption(f"{len(f)} de {len(t)} FIIs. Filtro FII é um **esboço**: os critérios serão recalibrados "
               "com a metodologia do Holder.")
    v = f[list(COLUNAS)].rename(columns=COLUNAS).sort_values("DY 12m (%)", ascending=False)
    v["Filtro FII"] = f["filtro_pontos"].astype("Int64").astype(str) + "/" + f["filtro_total"].astype(str)
    st.dataframe(v, hide_index=True, width="stretch", column_config={
        "Liquidez (R$)": st.column_config.NumberColumn(format="compact"),
        "Valor de mercado (R$)": st.column_config.NumberColumn(format="compact"),
        "Cotistas": st.column_config.NumberColumn(format="compact"),
        "VP/cota 3a (%)": st.column_config.NumberColumn(format="%.1f"),
        "Taxa adm. (% a.a.)": st.column_config.NumberColumn(format="%.2f")})


def ficha(t: pd.DataFrame) -> None:
    st.header("📄 Ficha do FII")
    tk = st.selectbox("FII", t["ticker"].sort_values(), index=None, placeholder="Escolha um FII")
    if not tk:
        return
    r = t.set_index("ticker").loc[tk]
    st.subheader(f"{tk} — {r.get('nome') or ''}")
    st.caption(f"{r.get('tipo')} · {r.get('segmento')} · gestão {r.get('gestao') or '?'} · "
               f"administrador {r.get('administrador') or '?'}")
    a, b, c, d, e = st.columns(5)
    a.metric("Cotação", "R$ " + br(r["cotacao"]))
    b.metric("DY 12m", br(r["dy"], 1, "%"))
    c.metric("P/VP", br(r["pvp"]))
    d.metric("Vacância", br(r["vacancia"], 1, "%") if r.get("tipo") == "Tijolo" else "—")
    e.metric("Cotistas", br(r.get("cotistas"), 0))

    st.markdown(f"**Filtro FII (esboço): {r['filtro_pontos']}/{r['filtro_total']}**")
    for x in r["filtro_falhas"]:
        st.markdown(f"- ❌ {x}")
    for x in r["filtro_sem_dado"]:
        st.markdown(f"- ❔ {x} (sem dado)")

    h = dados_app.historico_do(tk)
    if not h.empty:
        h = h.assign(mes=pd.to_datetime(h["mes"]), dy_mes=h["dy_mes"] * 100)
        g1, g2 = st.columns(2)
        g1.plotly_chart(px.line(h, x="mes", y="vp_cota", title="Valor patrimonial por cota (R$)"),
                        width="stretch")
        g2.plotly_chart(px.bar(h, x="mes", y="dy_mes", title="Dividend yield do mês (%, informado à CVM)"),
                        width="stretch")
        st.plotly_chart(px.line(h, x="mes", y="cotistas", title="Cotistas"), width="stretch")
    with st.expander("Composição do ativo (último informe CVM)"):
        st.write({"Imóveis (%)": r.get("pct_imoveis"), "CRI/CRA/LCI (%)": r.get("pct_papel"),
                  "Cotas de outros FIIs (%)": r.get("pct_cotas_fii"),
                  "Obrigações por aquisição/securitização (% do ativo)": r.get("alavancagem")})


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
