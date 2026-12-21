# FII Fundamentalista

Screener e ficha de **fundos imobiliários** no mesmo modelo do app de ações
([analise-fundamentalista](https://github.com/mauroagcs/analise-fundamentalista)):
app desktop em Streamlit e prévia mobile (PWA) publicada no GitHub Pages a partir de `docs/`.

## Fontes de dados

| Fonte | O que traz |
|---|---|
| Fundamentus (`fii_resultado.php`) | cotação, DY 12m, P/VP, FFO yield, valor de mercado, liquidez, nº de imóveis, preço e aluguel por m², cap rate, vacância |
| CVM — informes mensais de FII (dados abertos, 5 anos) | patrimônio, VP por cota, DY do mês, cotistas, passivo (alavancagem), mandato, segmento, administrador, composição do ativo |
| CVM — informes trimestrais de FII (4 anos) | lista de imóveis (vacância e fatia da receita de cada um, estado), vendas de imóveis, setores dos inquilinos (% da receita) |

**Imóveis na ficha (celular)**: nome, cidade/UF (tirada do endereço livre, nem sempre acha), área, % da receita,
vacância e, quando o administrador escreve no nome ou nas características, a fatia do fundo no imóvel ("Shopping X - 30%").
A CVM não publica nome nem número de inquilinos: só o setor de atuação, com o peso na receita.
O mapa CNPJ → ticker usa o ISIN mais recente de cada CNPJ (fundos que trocaram de ticker e informes com ISIN errado).

O ticker é ligado à CVM pela raiz do ISIN (`BRHGLGCTF004` → `HGLG`). Depois da Resolução CVM 175
o mesmo FII aparece como "Fundo" e como "Classe" (CNPJs diferentes): o app junta os dois numa
série só, mês a mês, ficando o informe de maior patrimônio.

## Tipo do fundo

- **FoF**: ≥ 50% do ativo em cotas de outros FIIs;
- **Papel**: ≥ 60% em CRI/CRA/LCI, ou mandato/segmento "Títulos e Valores Mobiliários";
- **Desenvolvimento**: mandato "Desenvolvimento para Venda";
- **Tijolo**: ≥ 60% do ativo em imóveis (vale a carteira real: muitos fundos de imóveis se declaram
  "Híbrido" à CVM só porque podem comprar CRI);
- **Híbrido**: mandato ou segmento híbrido sem carteira dominante;
- senão, **Tijolo**.

**Segmento** (logística, shoppings, lajes corporativas…) é outro filtro: é o setor do imóvel,
declarado pelo administrador. Em fundos de papel e FoF ele não descreve nada (MXRF11 se declara
"Logística"), então nesses vira "Papel (CRI/CRA)" ou "Fundo de fundos". Alguns fundos de imóveis
se declaram "Multicategoria" mesmo sendo de um setor só (HGLG11, BTLG11).

## Tier Holder (🎚️)

Checklist do método das "prateleiras" do Holder (vídeos de como montar a carteira de FIIs e dos
rankings de logística, lajes e shoppings) virado fórmula, em `tier.py`. Vale para fundos de tijolo; papel
e FoF ficam sem tier até o método de recebíveis ser coberto.

| Item | Passa | Falha |
|---|---|---|
| Alavancagem (passivo − rendimentos a distribuir, % do ativo) | ≤ 10% (ou ≤ 20% em fundo ≥ R$ 3 bi com ≥ 20 imóveis) | 10–20%: meia falha · > 20%: Tier 4 (em shoppings, 20–30% é uma falha) |
| Histórico | ≥ 5 anos | |
| Giro da carteira (vendas de imóveis em 3 anos) | ≤ 5% do ativo | > 5%; vale 2 se vendeu ≥ 5 imóveis, ou ≥ 10 imóveis/participações em qualquer % (giro como estratégia) |
| Gestora | lista de referência em `GESTORAS_REFERENCIA` | fora da lista ou com conflito apontado nos vídeos (BTG, XP, Vinci; exceção: VISC11) |
| Vacância (por imóvel, ponderada pela receita) | ≤ 10% | > 20% vale 2 · vacância ≥ 80% em fundo com DY ≥ 5% é ignorada (o administrador informou a ocupação) |
| Diversificação | ≥ 5 imóveis e o maior ≤ 35% da receita | monoimóvel (ou maior ≥ 45%) ou até 3 imóveis: Tier 4 ("tem que querer muito") |
| Porte | valor de mercado ≥ R$ 400 mi | |
| Propósito claro | CRI + cotas de FIIs ≤ 20% do ativo (em shoppings só CRI: cotas de outros FIIs de shopping são participação em shopping) | |

**Tier 1** gabarita · **Tier 2** até 2 pontos de falha · **Tier 3** até 4 · **Tier 4** mais que isso
ou risco grave: alavancagem > 20%, menos de 200 cotistas, liquidez < R$ 50 mil/dia, fundo de
desenvolvimento, liquidação, ou um risco específico citado nos vídeos (`EVENTOS`: BRCR, GTWR, TRBL,
CXCO, BBRC). `EVENTOS` também guarda avisos (incorporação do LVBI pelo HGLG etc.) e deve ser revisto.

Peso sugerido pelo Holder dentro de cada segmento: X no Tier 1, X/2 no Tier 2, X/3 no Tier 3 e
algo como 1,5% no Tier 4.

**Calibração** contra as listas dele (hold eterno = 1, sim/respeitável = 2, dá para ter/decente = 3,
risco no limite/tem que querer muito e "não teria" = 4): tier exato em 52 de 65 fundos; nenhum a
mais de um tier. Nos shoppings só HGBS (Tier 2 pela dívida recente de 21%, que ele mesmo critica) e
AJFI (Tier 3; ele o põe no radar) diferem. As outras diferenças são subjetivas: PVBI (Tier 2 pela vacância de 14%), JSRE (Tier 1; ele desconta a
mistura com CRI no passado), XPLG, RBRP e TJKB (Tier 2; ele vê conflito e tese de turnaround) e
alguns "não teria" que a fórmula põe no Tier 3 (BTLG, ALZR, VILG, RECT, FIIP) e o FIIB, monoimóvel que ele aceita. No vídeo de método ele
mesmo diz que o BTLG caberia no Tier 3.

**Segmento (Holder)**: lajes e renda urbana, logística, shoppings, papel, fundo de fundos, multiestratégia,
residencial, desenvolvimento, agro, hotel e outros. Fundos que se declaram "Multicategoria" ou "Outros" vão
para o segmento indicado pelo nome (BPML11 "BTGP Shoppings" → Shoppings, PLAG11 "Pátria Agro" → Agro).
O Tier vale para todos os fundos de tijolo; em agro e hotel o checklist ainda não foi calibrado com o Holder,
e desenvolvimento fica sempre no Tier 4.
Vem do segmento declarado à CVM, corrigido à mão para os fundos "Multicategoria" dos vídeos
(HGLG, KNRI, BTLG e GGRC em logística; HGRU e ALZR em lajes e renda urbana).

**Dados com defeito tratados**: vacância informada em pontos percentuais ("1" querendo dizer 1%)
é descartada (ex.: XPML11); DY mensal da CVM tem meses negativos ou dobrados, por isso não entra
no tier.

## Uso

```bash
pip install -r requirements.txt
python atualizar.py               # baixa Fundamentus + CVM para dados/fii.db
streamlit run app.py              # app desktop
python gerar_mobile.py --site docs  # regera a prévia mobile
./publicar_site.sh                # atualiza, regera e publica no GitHub Pages
python -m unittest discover -s tests
```
