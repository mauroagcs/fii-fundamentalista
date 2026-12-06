# FII Fundamentalista

Screener e ficha de **fundos imobiliários** no mesmo modelo do app de ações
([analise-fundamentalista](https://github.com/mauroagcs/analise-fundamentalista)):
app desktop em Streamlit e prévia mobile (PWA) publicada no GitHub Pages a partir de `docs/`.

> **Esboço.** Os critérios do Filtro FII são provisórios e serão recalibrados com a
> metodologia do Holder para FIIs.

## Fontes de dados

| Fonte | O que traz |
|---|---|
| Fundamentus (`fii_resultado.php`) | cotação, DY 12m, P/VP, FFO yield, valor de mercado, liquidez, nº de imóveis, preço e aluguel por m², cap rate, vacância |
| CVM — informes mensais de FII (dados abertos, 5 anos) | patrimônio, VP por cota, DY do mês, cotistas, taxa de administração, mandato, segmento, gestão, administrador, composição do ativo |

O ticker é ligado à CVM pela raiz do ISIN (`BRHGLGCTF004` → `HGLG`). Depois da Resolução CVM 175
o mesmo FII aparece como "Fundo" e como "Classe" (CNPJs diferentes): o app junta os dois numa
série só, mês a mês, ficando o informe de maior patrimônio.

## Tipo do fundo

- **FoF**: ≥ 50% do ativo em cotas de outros FIIs;
- **Papel**: ≥ 60% em CRI/CRA/LCI, ou mandato/segmento "Títulos e Valores Mobiliários";
- **Desenvolvimento**: mandato "Desenvolvimento para Venda";
- **Híbrido**: mandato ou segmento híbrido;
- **Tijolo**: o resto.

## Filtro FII (provisório)

| Critério | Corte |
|---|---|
| Liquidez diária | ≥ R$ 1 mi |
| Valor de mercado | ≥ R$ 500 mi |
| Cotistas | ≥ 10 mil |
| Pagou rendimento | 11 dos últimos 12 meses |
| Rendimento estável | dispersão (P75−P25)/mediana dos últimos 24 meses ≤ 0,5 |
| VP por cota | não caiu mais de 10% em 3 anos |
| Taxa de administração | ≤ 1,2% a.a. |
| DY | ≤ 16% (DY alto demais costuma indicar risco) |
| Vacância (só tijolo) | ≤ 15% |
| Imóveis (só tijolo) | ≥ 3 |

O DY mensal da CVM é informado pelo administrador e tem erros pontuais (meses negativos ou
dobrados): por isso a estabilidade usa uma medida robusta, e o DY exibido é o do Fundamentus.

## Uso

```bash
pip install -r requirements.txt
python atualizar.py               # baixa Fundamentus + CVM para dados/fii.db
streamlit run app.py              # app desktop
python gerar_mobile.py --site docs  # regera a prévia mobile
./publicar_site.sh                # atualiza, regera e publica no GitHub Pages
python -m unittest discover -s tests
```
