#!/usr/bin/env python3
"""
China Shock 2.0. Gera dados/china-shock-uk.json (no grupo Análise de Cenário; está nas FONTES do
app.js e no PUBLICAR do lps-ftm). Só biblioteca padrão. Rodado à mão.
Pedido dele em 14/12/2026: três seções (Reino Unido, União Europeia e China),
só com gráficos, sem texto.

DE ONDE VEM CADA COISA

  - Balanço de pagamentos do Reino Unido com a China: ONS, Pink Book (capítulo
    9, conta corrente por país), créditos, débitos e saldo de bens, serviços,
    renda primária e secundária, 1999 em diante, £ milhões, passados a US$
    pela média anual da libra (FMI, ER). A China do Pink Book não inclui Hong
    Kong. A conta financeira bilateral não é publicada (nem pela ONS nem pelo
    FMI, que só tem posições bilaterais: CDIS e CPIS); o IED com a China, que a
    ONS publica desde 2015 com anos sigilosos, saiu a pedido em 14/12/2026.
    PIB nominal: ONS, YBHA (% do PIB com libra sobre libra).
  - Balanço de pagamentos do Reino Unido (com o mundo): FMI, Balance of
    Payments (BPM6), trimestral em US$ desde 1970, acumulado em 4 trimestres.
    O script confere as identidades do BP e compara a conta corrente com a da
    ONS (HBOP) passada a US$. % do PIB: YBHA trimestral x média da libra no
    trimestre.
  - Carros mais vendidos: listas fixas (constante CARROS, ver as fontes lá).
  - Contribuição dos setores para o crescimento do valor adicionado (VA):
      * 1991 em diante: ONS, GDP low level aggregates (VA por seção da CNAE do
        Reino Unido, SIC 2007). Contribuição do setor i no ano t =
        participação nominal de i em t-1 x crescimento real (CVM) de i em t.
        Com o encadeamento anual da ONS, a soma bate com o crescimento do VA
        total (KLA8); o script confere.
      * 1961 a 1990: Sefton e Weale (1995), tabela de produto por setor a
        preços de 1985 (ESCoE), aditiva: contribuição = variação do setor ÷
        total do ano anterior. A soma dos setores bate com o total (custo de
        fatores) com arredondamento; o script confere.
      * Contribuição acumulada desde o ano-base B: soma de c(i,t) x
        Y(t-1)/Y(B), em pontos percentuais do VA de B; a soma dos setores é o
        crescimento real acumulado do VA.
      * Setores agrupados em 12 grupos que existem nas duas fontes (SETORES).
  - Balança comercial da China por parceiro: dados da alfândega (exportação
    FOB, importação CIF, US$). O SAFE não abre por país. Total: OCDE (MEI) via
    FRED, que bate com a alfândega (o "mundo" do IMTS do FMI não serve: erra
    2015-2016 e 2026). UE, Reino Unido e EUA: FMI (IMTS). Os meses que ainda
    faltam nessas duas fontes vêm do boletim mensal da alfândega (GACC,
    tabela 2), conferido contra elas nos meses em comum; no ano corrente vale
    a alfândega (o IMTS da UE de 2026 erra uns 2,5% em três meses). Resto do mundo =
    total - UE - Reino Unido - EUA. A UE é a de 27 países em toda a série.
    PIB da China em US$: FMI, WEO (a edição sai na tela do script).
  - Comércio de veículos da China: boletim mensal da alfândega (GACC), tabelas
    13 e 14, quantidade acumulada no ano (constantes AUTOS_*, ver lá), somada em
    12 meses. Veículos em 10 mil unidades como a GACC publica (erro de
    arredondamento de até 15 mil na soma); carros de passeio (乘用车) em unidades,
    desde 2020. Antes de 2014 os boletins mensais não estão no site da GACC.
  - Subvalorização do yuan pelo modelo de conta corrente do FMI, no método de
    Brad Setser (CFR): -7 x (conta corrente em 4 trimestres, % do PIB, - 0,6).
    Conta corrente e bens: SAFE via FMI (BOP); PIB: NBS via FMI (QNEA), em US$
    pela média do yuan no trimestre (FMI, ER). A linha ajustada é do FtM: desde
    o 1º tri/2022 troca o saldo de bens do BP pelo da alfândega (OCDE via FRED e
    GACC). Setser ajusta também ouro, renda de investimentos e turismo com
    estimativas dele, que não publica em série; por isso a linha dele fica abaixo.
  - Veículos e partes (HS 87) entre China e Reino Unido: HMRC (OTS, API), em
    libras convertidas pela média mensal do FRED (EXUSUK), de 2010 em diante; os
    dados da China (Comtrade, constante HS87_UK) entram pontilhados onde existem.
  - Carros da China na UE (27): Eurostat Comext, NC 8703 em unidades, por motor
    (CARROS_NC), soma de 3 meses x 4, como no gráfico de Setser.
  - Saldo de máquinas e equipamentos de transporte (CUCI 7): Eurostat (UE com
    países de fora do bloco e com a China sem Hong Kong) e ONS (país por produto,
    arquivo atual e histórico), em % do PIB de 4 trimestres (Eurostat e ONS YBHA).
  - PIB da China pela ótica da demanda (拉动, p.p.) e meta do governo: NBS,
    anuário 2025 (tabelas 3-4 e 3-14, só em imagem: constante PIB_DEMANDA_CN),
    comunicado de 2025 e análise do último trimestre (acumulado no ano), lidos
    da página; metas dos relatórios de trabalho do governo (METAS_CN).
  - Investimento direto da China no exterior: boletim anual do MOFCOM, NBS e
    SAFE (constantes IDE_*, ver as edições lá). Destinos UE, Reino Unido e
    EUA desde 2009; países e setores em 2024. O boletim só abre por setor a
    UE e os EUA, não o Reino Unido. A ONS publica o IDE chinês no Reino Unido
    por setor, mas com quase todas as células sigilosas e pela contraparte
    imediata (£2,5 bi de estoque em 2024, contra US$ 30,6 bi do MOFCOM, que
    olha o destino declarado); por isso não entra.
  - BP e PII da China: SAFE, planilhas trimestrais em US$ (BP desde 1998, PII
    desde 2011). O script confere as identidades (CC + capital + financeira +
    reservas + erros = 0, componentes = totais, ativos - passivos = PII).
    Sinais do SAFE já são os do FtM (financeira positiva = entrada de capital).
    Câmbio no gráfico do BP: média trimestral do EXCHUS (FRED).
  - Comércio da China por parceiro (rankings): boletim da alfândega, tabela 2,
    acumulado no ano; saldo do ano anterior inteiro e variação do acumulado
    do último mês publicado em inglês contra o mesmo período do ano anterior.
    Confere continentes = total e a variação do total contra a publicada.
  - Câmbio pela PPC relativa: câmbio da base x IPC da China (FMI, CPI) ÷ IPC
    dos EUA (CPIAUCNS), com três bases tidas como de equilíbrio (PPC_BASES).
    O IPC da China do FMI é conferido contra o da OCDE (FRED) nos meses em comum.
  - Câmbio real efetivo do yuan: BIS (RBCNBIS, FRED).
  - Importação dos EUA da China, do Sudeste Asiático e do México: Census via FRED.
  - Indústria e consumo: Banco Mundial (WDI), valor adicionado da indústria de
    transformação e consumo das famílias em US$ correntes; consumo em % do PIB.
  - Reino Unido, carros (SH 8703, unidades) e baterias de lítio (SH 850760,
    valor) por origem: HMRC (OTS); fluxo 1 = UE, 3 = fora da UE, China = 720.
  - UE: comércio com a China (Eurostat, CUCI, sem Hong Kong), baterias de lítio
    (NC 85076000) e químicos (capítulos 29 e 30) no Comext, e emprego na
    indústria de transformação (contas nacionais, com ajuste sazonal; a França
    não publica esse corte).
"""
import datetime
import html
import io
import json
import math
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cenario_fomc as cf  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAIDA = os.path.join(RAIZ, "dados", "china-shock-uk.json")

AZUL, VERMELHO, VERDE = "#4F81BD", "#C0504D", "#9BBB59"
AZUL_ESCURO, AZUL_CLARO, VINHO = "#1F497D", "#8EB4E3", "#632523"
AMARELO, CINZA, LARANJA = "#FFFF00", "#8a8a86", "#F79646"
ROXO, AQUA = "#8064A2", "#4BACC6"     # só no BP: as cores dos gráficos de BP do usuário
BRANCO = cf.BRANCO
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}

ONS = "https://www.ons.gov.uk"
PAG_PINK = ONS + "/economy/nationalaccounts/balanceofpayments/datasets/9geographicalbreakdownofthecurrentaccountthepinkbook2016"
PAG_LLA = ONS + "/economy/grossdomesticproductgdp/datasets/ukgdpolowlevelaggregates"
YBHA = ONS + "/economy/grossdomesticproductgdp/timeseries/ybha/ukea/data"
HBOP = ONS + "/economy/nationalaccounts/balanceofpayments/timeseries/hbop/pnbp/data"
FMI_BOP = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/BOP/+/GBR.*.*.*.Q?attributes=dsd&measures=all"
FMI_ER = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/ER/+/GBR.USD_XDC.PA_RT.A+Q?attributes=dsd&measures=all"
SW = "https://escoe-website.s3.amazonaws.com/wp-content/uploads/2018/10/20180355/SeftonWealeTables.xlsx"
IMTS = ("https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/IMTS/+/CHN.XG_FOB_USD+MG_CIF_USD.G998+GBR+USA.M"
        "?dimensionAtObservation=TIME_PERIOD&attributes=dsd&measures=all")
WEO = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.RES/WEO/+/CHN.NGDPD.A?attributes=dsd&measures=all"
GACC = "http://english.customs.gov.cn/statics/report/monthly.html"
FMI_BOP_CHN = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/BOP/+/CHN.NETCD_T.CAB+G.USD.Q?attributes=dsd&measures=all"
FMI_PIB_CHN = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/QNEA/+/CHN.B1GQ.V.NSA.XDC.Q?attributes=dsd&measures=all"
FMI_ER_CHN = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/ER/+/CHN.XDC_USD.PA_RT.Q?attributes=dsd&measures=all"
# Eurostat: carros importados da China pela UE (Comext, NC 8 dígitos, unidades), comércio da UE por CUCI e PIB da UE
COMEXT = ("https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409?format=JSON&lang=en"
          "&freq=M&reporter=EU27_2020&partner=CN&flow=1&indicators=SUPPLEMENTARY_QUANTITY")
ESTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
ESTAT_CUCI7 = (ESTAT + "ext_st_eu27_2020sitc?format=JSON&lang=en&geo=EU27_2020&sitc06=SITC7&indic_et=TRD_VAL"
               "&stk_flow=BAL_RT&partner=EXT_EU27_2020&partner=CN_X_HK")
ESTAT_PIB = ESTAT + "namq_10_gdp?format=JSON&lang=en&geo=EU27_2020&na_item=B1GQ&unit=CP_MEUR&s_adj=NSA"
# ONS: comércio do Reino Unido por país e produto (CUCI), mensal; o arquivo histórico cobre 1997 a 2017
PAG_CBC = ONS + "/economy/nationalaccounts/balanceofpayments/datasets/uktradecountrybycommodity%s"
# Modelo de conta corrente do FMI sem ajuste cíclico, como Brad Setser (CFR, "The
# Renminbi Appears to Be Undervalued by 30 Percent", 09/01/2026, e posts seguintes):
# desvio do câmbio real = -7 x (saldo em conta corrente em 4 trimestres, % do PIB,
# menos a norma). 7 = 1 ponto do PIB de saldo para cada 7% de câmbio (elasticidade
# de 0,14 do FMI); norma da China = 0,6% do PIB (FMI, External Sector Report 2026,
# tabela 2.6).
SETSER_ELAST, SETSER_NORMA = 7.0, 0.6
SETSER_AJUSTE_DESDE = "2022-03"     # 1º tri/2022: mudança de método dos bens no BP do SAFE

# Os 10 carros mais vendidos (emplacamentos de carros novos) em cada ano:
# modelo, país da marca, grupo que controla a marca naquele ano (país da sede).
# 1996: SMMT, via AROnline (Britain's best-selling cars 1965-1999) e Best
# Selling Cars Blog; 2006: SMMT, via Best Selling Cars Blog; 2016: SMMT, via
# best-selling-cars.com; 2026: SMMT, jan-nov/2026 (nota de imprensa de
# 04/12/2026, "Record EV share in November"). Constante de 14/12/2026: trocar
# 2026 pelo ano fechado quando a SMMT publicar dezembro (jan/2027).
CARROS = {
    "1996": [("Ford Fiesta", "EUA", "Ford (EUA)"), ("Ford Escort", "EUA", "Ford (EUA)"),
             ("Ford Mondeo", "EUA", "Ford (EUA)"), ("Vauxhall Vectra", "Reino Unido", "GM (EUA)"),
             ("Vauxhall Astra", "Reino Unido", "GM (EUA)"), ("Vauxhall Corsa", "Reino Unido", "GM (EUA)"),
             ("Rover 400", "Reino Unido", "BMW (Alemanha)"), ("Peugeot 306", "França", "PSA (França)"),
             ("Renault Clio", "França", "Renault (França)"), ("Rover 200", "Reino Unido", "BMW (Alemanha)")],
    "2006": [("Ford Focus", "EUA", "Ford (EUA)"), ("Vauxhall Astra", "Reino Unido", "GM (EUA)"),
             ("Ford Fiesta", "EUA", "Ford (EUA)"), ("Vauxhall Corsa", "Reino Unido", "GM (EUA)"),
             ("Renault Mégane", "França", "Renault (França)"), ("Volkswagen Golf", "Alemanha", "Volkswagen (Alemanha)"),
             ("Renault Clio", "França", "Renault (França)"), ("BMW Série 3", "Alemanha", "BMW (Alemanha)"),
             ("Ford Mondeo", "EUA", "Ford (EUA)"), ("Vauxhall Zafira", "Reino Unido", "GM (EUA)")],
    "2016": [("Ford Fiesta", "EUA", "Ford (EUA)"), ("Vauxhall Corsa", "Reino Unido", "GM (EUA)"),
             ("Ford Focus", "EUA", "Ford (EUA)"), ("Volkswagen Golf", "Alemanha", "Volkswagen (Alemanha)"),
             ("Nissan Qashqai", "Japão", "Nissan (Japão)"), ("Vauxhall Astra", "Reino Unido", "GM (EUA)"),
             ("Volkswagen Polo", "Alemanha", "Volkswagen (Alemanha)"), ("Mini", "Reino Unido", "BMW (Alemanha)"),
             ("Mercedes-Benz Classe C", "Alemanha", "Daimler (Alemanha)"), ("Audi A3", "Alemanha", "Volkswagen (Alemanha)")],
    "2026": [("Ford Puma", "EUA", "Ford (EUA)"), ("Jaecoo 7", "China", "Chery (China)"),
             ("Kia Sportage", "Coreia do Sul", "Hyundai (Coreia do Sul)"), ("Nissan Qashqai", "Japão", "Nissan (Japão)"),
             ("MG HS", "Reino Unido", "SAIC (China)"), ("Vauxhall Corsa", "Reino Unido", "Stellantis (Países Baixos)"),
             ("Volkswagen Golf", "Alemanha", "Volkswagen (Alemanha)"), ("Mini Cooper", "Reino Unido", "BMW (Alemanha)"),
             ("Tesla Model 3", "EUA", "Tesla (EUA)"), ("Volvo XC40", "Suécia", "Geely (China)")],
}
ROT_CARROS = {"1996": "1996", "2006": "2006", "2016": "2016", "2026": "2026 (jan-nov)"}

# grupos de setores: (nome, seções da ONS (SIC 2007), colunas do Sefton e Weale)
SETORES = [
    ("Agropecuária", "A", "B"),
    ("Mineração, petróleo e gás", "B", "CD"),
    ("Indústria de transformação", "C", "E"),
    ("Eletricidade, gás e água", "DE", "G"),
    ("Construção", "F", "F"),
    ("Comércio, hotéis e restaurantes", "GI", "I"),
    ("Transporte e comunicações", "HJ", "H"),
    ("Finanças e serviços às empresas", "KMN", "J"),
    ("Aluguel e imóveis", "L", "K"),
    ("Administração pública e defesa", "O", "L"),
    ("Educação e saúde", "PQ", "M"),
    ("Outros serviços", "RST", "N"),
]
BASES = (1960, 1980, 2000, 2022)
# cor fixa por setor (a mesma em todas as janelas); só 6 aparecem por janela, e a administração pública
# só entra na de 2022, onde a indústria (verde) não entra
COR_SETOR = {"Transporte e comunicações": "#4F81BD", "Finanças e serviços às empresas": "#C0504D",
             "Indústria de transformação": "#9BBB59", "Aluguel e imóveis": "#1F497D", "Educação e saúde": "#8EB4E3",
             "Comércio, hotéis e restaurantes": "#632523", "Mineração, petróleo e gás": "#FFFF00",
             "Administração pública e defesa": "#9BBB59"}

# Investimento direto da China no exterior (IDE), em 万美元 (US$ 10 mil), do
# Statistical Bulletin of China's Outward Foreign Direct Investment (MOFCOM,
# NBS e SAFE). 2009-2015: edição 2017 (tabelas 1, 2 e as da UE); 2016-2024:
# edição 2024 (set/2025; anexos 1, 2, 7, 8, 19 e 20). Os anos 2016 e 2017, nas
# duas edições, batem (diferença máxima de 12 na UE). Constante de 14/12/2026:
# não se atualiza sozinha; acrescentar 2025 quando sair a edição 2025.
# O boletim conta a UE com o Reino Unido até 2019 ("欧盟2020年及此后数据不包括对英国
# 投资数据"): aqui UE = total do boletim - Reino Unido até 2019, a mesma UE sem o
# Reino Unido em toda a série (antes de 2013, sem a Croácia, que ficou de fora
# dos boletins dessa época). País = primeiro destino declarado, não o final:
# boa parte passa por Hong Kong, Ilhas Virgens Britânicas e Cayman.
IDE_ANOS = list(range(2009, 2025))
IDE_FLUXO = {   # fluxo no ano; "ue_bol" = total da UE no boletim (com o RU até 2019)
    "ue_bol": [296643, 596309, 756083, 611990, 452350, 978716, 547978, 999426, 1026748, 886638, 1069917, 1009883,
               785505, 690058, 648264, 588147],
    "uk": [19217, 33033, 141970, 277473, 141958, 149890, 184816, 148039, 206630, 102664, 110345, 92222, 190355,
           282306, 166505, 146684],
    "eua": [90874, 130829, 181142, 404785, 387343, 759613, 802867, 1698081, 642549, 747717, 380668, 601867, 558435,
            729208, 691293, 663173],
}
IDE_ESTOQUE = {  # estoque no fim do ano
    "ue_bol": [627783, 1250502, 2029079, 3153824, 4009661, 5421040, 6446013, 6983669, 8601480, 9073907, 9391247,
               8301565, 9589837, 10119249, 10242239, 11685403],
    "uk": [102828, 135835, 253058, 893427, 1179790, 1280465, 1663246, 1761210, 2031817, 1988323, 1714390, 1764592,
           1900531, 1934889, 2925890, 3057522],
    "eua": [333842, 487399, 899303, 1707977, 2189956, 3801097, 4080195, 6057998, 6738100, 7550729, 7779750, 8004771,
            7717236, 7917190, 8369426, 8995917],
}
IDE_TOTAL_2024 = 313993000   # estoque total no fim de 2024 (texto da edição 2024: 31399,3 亿美元)
# países da UE em 2024 (anexos 7 e 8 da edição 2024): (fluxo, estoque)
IDE_UE_2024 = {
    "Holanda": (-195683, 3842228), "Luxemburgo": (259426, 2515362), "Alemanha": (124090, 1801368),
    "Suécia": (114947, 1751383), "França": (18215, 361493), "Irlanda": (103654, 315537),
    "Itália": (20370, 267627), "Espanha": (26308, 174255), "Hungria": (56425, 152314), "Polônia": (33657, 102308),
    "Áustria": (13729, 81259), "Tchéquia": (-2342, 76094), "Eslovênia": (-447, 52057), "Bélgica": (2093, 39416),
    "Dinamarca": (823, 31944), "Romênia": (6780, 28459), "Finlândia": (1348, 21171), "Croácia": (-633, 18056),
    "Chipre": (883, 15506), "Bulgária": (969, 12870), "Grécia": (836, 9450), "Portugal": (3556, 8208),
    "Malta": (-518, 2936), "Lituânia": (-528, 2135), "Letônia": (-48, 1242), "Eslováquia": (213, 564),
    "Estônia": (21, 161),
}
# setores (anexos 19, UE, e 20, EUA, da edição 2024): setor: ((fluxo UE, estoque UE), (fluxo EUA, estoque EUA))
IDE_SETORES_2024 = {
    "Indústria de transformação": ((283262, 3977422), (344965, 2688970)),
    "Finanças": ((423125, 2259345), (103446, 2161928)),
    "Mineração": ((-49529, 1824754), (31271, 878911)),
    "Informação e software": ((-158884, 1191137), (12826, 174420)),
    "Aluguel e serviços às empresas": ((39412, 1101756), (16264, 545817)),
    "Comércio": ((-36006, 507968), (145555, 923899)),
    "Pesquisa e serviços técnicos": ((-810, 218016), (101372, 557598)),
    "Serviços pessoais e reparos": ((9489, 173518), None),
    "Transporte e armazenagem": ((8059, 119882), (23220, 138552)),
    "Eletricidade, gás e água": ((4141, 94401), (-1468, 51536)),
    "Hotéis e restaurantes": ((44087, 62992), (-148, 50462)),
    "Construção": ((18597, 53507), (3576, 149345)),
    "Agropecuária e pesca": ((3495, 42161), (-1184, 65529)),
    "Imobiliário": ((1638, 39284), (-10685, 460476)),
    "Cultura e lazer": ((-1076, 4758), (-111679, 68351)),
    "Educação": (None, (-97, 29252)),
    "Outros": ((-852, 14502), (5941, 50870)),
}


# Comércio de veículos da China: quantidade acumulada no ano (jan até o mês), dos
# boletins mensais da alfândega (GACC), tabelas 13 (exportação) e 14 (importação).
# AUTOS_VEIC: linha "汽车（包括底盘）" / "Motor vehicles (including chassis)", em
# 10 mil unidades (万辆, como a GACC publica). AUTOS_CARROS: "乘用车" /
# "Passenger cars", em unidades, linha que só existe desde 2020. 2014 a 2017 e
# set-out/2024: site chinês (www.customs.gov.cn, 统计月报); o resto: site em
# inglês (english.customs.gov.cn, statics/report/monthly20AA.html), os dois lidos
# em 14/12/2026, até out/2026. None = mês não publicado (jan/2020 saiu junto com
# fevereiro; jan-mai/2014 não estão no site). AUTOS_VEIC_PCT_ACUM_2015: variação
# do acumulado no ano de 2015 sobre 2014 (%), da mesma tabela, para refazer os
# meses de 2014 que faltam. AUTOS_PCT_JAN2021: variação de jan/2021 sobre
# jan/2020 (%, veículos e carros de passeio, site em inglês), para refazer jan/2020.
# Atualizar: acrescentar o mês novo das tabelas 13 e 14.
AUTOS_VEIC = {
    "x": {
        2014: [None, None, None, None, None, 43, 52, 58, 67, 74, 83, 90],
        2015: [7, 13, 19, 25, 32, 38, 45, 50, 57, 62, 67, 72],
        2016: [4, 9, 14, 21, 28, 34, 41, 49, 57, 64, 71, 79],
        2017: [7, 12, 19, 26, 35, 44, 53, 63, 72, 82, 93, 104],
        2018: [8, 16, 23, 34, 44, 55, 65, 76, 87, 97, 105, 115],
        2019: [9, 15, 25, 34, 44, 56, 68, 79, 90, 100, 111, 122],
        2020: [None, 15, 23, 32, 38, 44, 52, 61, 71, 83, 96, 108],
        2021: [14, 28, 43, 59, 75, 94, 111, 132, 149, 171, 193, 212],
        2022: [26, 48, 68, 85, 107, 132, 160, 191, 226, 261, 298, 332],
        2023: [36, 68, 107, 149, 193, 234, 278, 322, 371, 424, 476, 522],
        2024: [44, 83, 132, 188, 245, 293, 348, 409, 470, 528, 583, 641],
        2025: [55, 97, 154, 216, 285, 347, 417, 493, 568, 651, 733, 832],
        2026: [80, 153, 231, 325, 424, 531, 640, 745, 863, 974],
    },
    "m": {
        2014: [None, None, None, None, None, 69, 83, None, 106, 118, 129, 142],
        2015: [10, 16, 26, 35, 43, 53, 63, 71, 82, 90, 99, 110],
        2016: [6, 12, 21, 29, 38, 47, 57, 67, 76, 85, 95, 107],
        2017: [8, 16, 26, 36, 47, 59, 69, 80, 91, 101, 113, 124],
        2018: [9, 18, 28, 37, 46, 51, 67, 78, 87, 96, 106, 113],
        2019: [8, 15, 23, 34, 44, 53, 61, 70, 78, 84, 96, 105],
        2020: [None, 14, 20, 24, 28, 36, 43, 51, 62, 71, 82, 93],
        2021: [9, 16, 24, 33, 43, 54, 62, 68, 75, 80, 88, 94],
        2022: [8, 15, 22, 32, 39, 45, 52, 59, 67, 75, 81, 88],
        2023: [6, 11, 16, 23, 28, 35, 41, 49, 56, 64, 72, 80],
        2024: [6, 10, 16, 21, 27, 33, 40, 48, 53, 58, 64, 71],
        2025: [2, 6, 9, 14, 18, 22, 27, 32, 36, 40, 45, 48],
        2026: [4, 7, 10, 12, 16, 20, 24, 27, 29, 31],
    },
}
AUTOS_CARROS = {
    "x": {
        2020: [None, 115855, 172995, 239113, 280113, 324283, 383790, 449326, 523531, 612330, 711903, 805352],
        2021: [109986, 217767, 330262, 444587, 567645, 708846, 839094, 1005480, 1141134, 1318339, 1492389, 1640579],
        2022: [213892, 396062, 547346, 670635, 843659, 1035118, 1247320, 1493082, 1784424, 2082794, 2391320, 2671818],
        2023: [296512, 568115, 890767, 1251162, 1616168, 1957844, 2321105, 2697257, 3129436, 3596895, 4045165, 4433157],
        2024: [372461, 712959, 1129045, 1609411, 2099981, 2512303, 2991554, 3517299, 4029384, 4532828, 5002871, 5495515],
        2025: [474008, 830181, 1303041, 1828042, 2419270, 2945806, 3545021, 4212509, 4865957, 5586007, 6288650, 7140200],
        2026: [679940, 1307091, 1958869, 2764154, 3621489, 4557137, 5515819, 6430238, 7469850, 8442465],
    },
    "m": {
        2020: [None, 133426, 194679, 232134, 270093, 351614, 418395, 501273, 602706, 695759, 801304, 912249],
        2021: [86056, 158097, 231371, 327953, 422513, 528334, 607191, 666667, 744790, 788419, 868449, 927362],
        2022: [80588, 151555, 222543, 313667, 383684, 440732, 509691, 584621, 660937, 733894, 801272, 863857],
        2023: [59821, 103912, 159162, 219982, 276983, 337830, 402680, 475872, 543383, 621455, 702397, 781684],
        2024: [54919, 100850, 152261, 202737, 264967, 325170, 394366, 469256, 523954, 566812, 626502, 693480],
        2025: [19638, 54858, 92977, 132727, 178885, 220858, 269815, 314441, 355057, 398068, 440358, 469659],
        2026: [37977, 69293, 96566, 123177, 160800, 198695, 241532, 263575, 284259, 306414],
    },
}
AUTOS_PCT_JAN2021 = {"x": (39.4, 40.1), "m": (18.8, 19.5)}
AUTOS_VEIC_PCT_ACUM_2015 = {
    "x": [-17.3, 3.6, -5.7, -8.8, -11.6, -11.3, -13.6, -14.1, -15.3, -16.9, -17.4, -19.4],
    "m": [-9.5, -18.8, -16.4, -19.4, -23.9, -23.7, -23.9, -25.6, -23.2, -23.7, -23.6, -22.9],
}

# Veículos e partes (HS 87) entre China e Reino Unido, pelos dados da China: UN Comtrade (reporter 156, parceiro 826,
# mensal, US$ milhões; X = exportação da China para o Reino Unido, M = importação da China vinda dele), baixado em
# 14/12/2026 pela prévia pública da API (um mês por chamada). A China não tem dados mensais na Comtrade de out/2012 a
# dez/2015 nem depois de dez/2024 (None). A plataforma de consulta da alfândega (stats.customs.gov.cn) tem 2015 em
# diante, mas pede verificação manual (quebra-cabeça) a cada consulta; o gráfico usa a série do Reino Unido (HMRC)
# para o período inteiro e estes dados como conferência.
HS87_UK = {
    "x": {
        2010: [None, None, None, None, None, None, None, None, None, 59.3, 64.7, 65.8],
        2011: [67.0, 40.7, 62.9, 70.0, 73.7, 69.3, 91.3, 88.2, 84.6, 76.3, 89.8, 71.2],
        2012: [72.6, 47.2, 77.4, 78.4, 86.3, 76.7, 80.1, 85.1, 78.6, None, None, None],
        2016: [85.4, 75.4, 84.9, 96.2, 109.1, 91.2, 102.7, 115.4, 98.3, 85.8, 87.4, 105.4],
        2017: [96.8, 63.3, 87.2, 93.8, 103.3, 99.0, 99.6, 107.7, 95.7, 100.1, 102.2, 116.2],
        2018: [99.2, 110.1, 83.7, 106.1, 110.1, 113.0, 121.0, 123.1, 146.4, 139.5, 107.9, 132.6],
        2019: [125.9, 80.4, 98.5, 116.1, 119.6, 107.4, 130.9, 141.4, 150.4, 138.6, 115.2, 162.2],
        2020: [149.0, 50.6, 94.2, 105.5, 98.9, 111.8, 137.7, 159.1, 209.5, 175.3, 182.0, 205.7],
        2021: [258.4, 288.9, 182.1, 300.2, 288.5, 284.5, 350.8, 461.7, 361.3, 453.0, 400.1, 227.5],
        2022: [495.3, 415.9, 268.3, 169.1, 419.5, 224.8, 368.8, 852.0, 506.6, 857.2, 839.5, 402.1],
        2023: [785.6, 567.4, 613.2, 592.9, 863.4, 417.3, 676.0, 550.3, 705.9, 636.5, 667.2, 602.7],
        2024: [731.4, 553.3, 614.5, 797.6, 686.7, 428.9, 471.2, 463.4, 465.4, 595.5, 411.7, 515.3],
    },
    "m": {
        2010: [None, None, None, None, None, None, None, None, None, 202.5, 271.7, 335.6],
        2011: [231.2, 154.5, 267.6, 256.2, 315.8, 262.9, 269.8, 425.9, 177.1, 301.1, 518.8, 543.1],
        2012: [440.2, 451.1, 559.6, 438.8, 411.9, 488.6, 359.0, 564.5, 265.5, None, None, None],
        2016: [555.7, 435.7, 726.2, 497.8, 596.8, 604.8, 707.1, 584.2, 503.9, 354.6, 469.4, 446.9],
        2017: [552.1, 497.8, 640.7, 612.6, 581.3, 635.3, 686.5, 556.8, 745.8, 437.1, 682.1, 770.7],
        2018: [905.5, 574.0, 572.2, 581.6, 509.9, 186.7, 660.2, 873.9, 502.6, 276.5, 588.3, 335.2],
        2019: [394.4, 297.6, 258.7, 279.5, 207.3, 246.5, 383.7, 456.5, 328.9, 306.6, 576.1, 325.7],
        2020: [353.5, 359.7, 210.6, 94.8, 161.1, 110.6, 82.0, 403.5, 669.2, 484.4, 396.3, 454.7],
        2021: [599.1, 305.4, 582.8, 400.1, 419.1, 507.9, 403.4, 320.7, 400.3, 141.7, 645.1, 390.5],
        2022: [536.0, 358.5, 437.7, 587.8, 383.5, 336.2, 223.2, 448.7, 401.5, 339.9, 198.4, 292.0],
        2023: [566.1, 368.4, 612.3, 209.1, 281.6, 364.2, 411.8, 328.6, 388.4, 472.9, 332.1, 371.1],
        2024: [491.4, 209.6, 654.6, 153.3, 387.6, 390.3, 546.9, 412.1, 323.1, 425.5, 437.9, 274.9],
    },
}
HMRC_OTS = ("https://api.uktradeinfo.com/OTS?$apply=filter(CountryId%20eq%20720%20and%20MonthId%20ge%20201001%20and%20"
            "Commodity/Hs2Code%20eq%20'87')/groupby((MonthId,FlowTypeId),aggregate(Value%20with%20sum%20as%20V))")


def conferir(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def baixar(url, json_=False):
    for i in range(6):
        try:
            req = urllib.request.Request(url, headers=dict(UA, Accept="application/json") if json_ else UA)
            with urllib.request.urlopen(req, timeout=180) as r:
                b = r.read()
            if b[:200].lower().find(b"error code: 1015") >= 0:          # limite de acessos da ONS (Cloudflare)
                raise IOError("ONS: limite de acessos")
            return json.loads(b) if json_ else b
        except Exception as e:                                        # noqa: BLE001
            ultimo = e
            time.sleep(10 * (i + 1))
    raise RuntimeError("não deu para baixar %s: %s" % (url, ultimo))


def ons_xlsx(pagina):
    """O .xlsx "current" da página do conjunto de dados da ONS."""
    t = baixar(pagina).decode("utf-8", "replace")
    # o Pink Book lista um "current" que dá 404: vale a edição mais nova (thepinkbookAAAA)
    edicoes = sorted(set(re.findall(r'/file\?uri=[^"]*/thepinkbook(\d{4})/[^"]*\.xlsx', t)))
    links = ([x for x in re.findall(r'/file\?uri=[^"]*\.xlsx', t) if "/thepinkbook%s/" % edicoes[-1] in x] if edicoes
             else re.findall(r'/file\?uri=[^"]*/current/[^"]*\.xlsx', t))
    conferir(links, "ONS: sem .xlsx em %s" % pagina)
    print("  ONS: %s" % links[0].rsplit("/", 2)[-2:])
    time.sleep(3)
    b = baixar(ONS + html.unescape(links[0]))
    time.sleep(3)
    return b


def xlsx(conteudo, aba):
    """{linha: {coluna: valor}} de uma aba de .xlsx (aceita célula de texto em linha)."""
    z = zipfile.ZipFile(io.BytesIO(conteudo))
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    try:
        textos = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
    except KeyError:
        textos = []
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    alvo = next(rels[a.get(rns + "id")] for a in ET.fromstring(z.read("xl/workbook.xml")).iter(ns + "sheet")
                if a.get("name") == aba).lstrip("/")
    alvo = alvo if alvo.startswith("xl/") else "xl/" + alvo
    out = {}
    for c in ET.fromstring(z.read(alvo)).iter(ns + "c"):
        v, t = c.find(ns + "v"), c.get("t")
        if t == "inlineStr":
            val = "".join(x.text or "" for x in c.iter(ns + "t"))
        elif v is None or v.text is None:
            continue
        else:
            val = textos[int(v.text)] if t == "s" else v.text
        ref = c.get("r")
        col = re.match(r"[A-Z]+", ref).group(0)
        out.setdefault(int(ref[len(col):]), {})[col] = val
    return out


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def barras(nome, cor, dados, casas=1, **extra):
    return cf.serie(nome, cor, dados, casas, tipo="barra", **extra)


def linha(nome, cor, dados, casas=1, **extra):
    extra.setdefault("largura", 5)
    extra.setdefault("rotulo", True)
    return cf.serie(nome, cor, dados, casas, **extra)


def achatar(g):
    if len(g.get("variantes", [])) == 1:
        v = g.pop("variantes")[0]
        v.pop("rot", None)
        g.update(v)
    return g


def pct(v):
    return cf.br(v, 1) + "%"


def usd(v, casas=0, esc="bi"):
    """"US$ 1.113 bi", "-US$ 223 bi": milhar com ponto e o sinal antes do US$."""
    n = "{:,.{c}f}".format(abs(v), c=casas).replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return ("-" if round(v, casas) < 0 else "") + "US$ " + n + " " + esc


# Barras anuais vão em eixo de categorias (um ano por coluna): no eixo de datas,
# a primeira e a última coluna saíam cortadas ao meio (pedido de 14/12/2026).
def cat_serie(nome, cor, d, anos, casas=1, **extra):
    """Série no eixo de categorias: d = {ano: valor}, anos = a lista das categorias."""
    return dict(nome=nome, cor=cor, dados=[[str(i), round(d[a], casas) + 0.0] for i, a in enumerate(anos) if a in d],
                **extra)


def cat_barras(nome, cor, d, anos, casas=1, **extra):
    return cat_serie(nome, cor, d, anos, casas, tipo="barra", **extra)


def cat_linha(nome, cor, d, anos, casas=1, **extra):
    extra.setdefault("largura", 5)
    extra.setdefault("rotulo", True)
    return cat_serie(nome, cor, d, anos, casas, **extra)


def soma4(d):
    """Acumulado em 4 trimestres ("aaaa-mm", mês final do trimestre); só com os 4 seguidos."""
    ks = sorted(d)
    mes = lambda k: int(k[:4]) * 12 + int(k[5:7])                     # noqa: E731
    return {ks[i]: sum(d[k] for k in ks[i - 3:i + 1]) for i in range(3, len(ks)) if mes(ks[i]) - mes(ks[i - 3]) == 9}


def rot_tri(k):
    return "%dº tri/%s" % (int(k[5:7]) // 3, k[:4])


def sdmx(url):
    """[({dimensão: código}, {período: valor})] de uma consulta SDMX 3.0 do FMI."""
    d = baixar(url, json_=True)
    st = d["data"]["structures"][0]
    dims = st["dimensions"]["series"]
    per = [o["value"] for o in st["dimensions"]["observation"][0]["values"]]
    out = []
    for k, s in d["data"]["dataSets"][0]["series"].items():
        cod = {x["id"]: x["values"][int(i)]["id"] for x, i in zip(dims, k.split(":"))}
        out.append((cod, {per[int(j)]: float(o[0]) for j, o in s.get("observations", {}).items()
                          if o[0] not in (None, "", "NaN")}))
    return out


def trim(p):
    """"1970-Q1" -> "1970-03"."""
    a, q = p.split("-Q")
    return "%s-%02d" % (a, 3 * int(q))


# ---------------------------------------------------------------- BP com a China

def pib_uk():
    """PIB nominal em £ milhões: ({ano: x}, {"aaaa-mm": x do trimestre})."""
    d = baixar(YBHA, json_=True)
    out = {int(x["year"]): float(x["value"]) for x in d["years"]}
    q = {"%s-%02d" % (x["year"], 3 * int(x["quarter"][1])): float(x["value"]) for x in d["quarters"]}
    print("PIB do Reino Unido (YBHA): %d a %d; trimestral até %s" % (min(out), max(out), max(q)))
    return out, q


def cambio():
    """Dólares por libra, média do período (FMI, ER): ({ano: x}, {"aaaa-mm": x do trimestre})."""
    a, q = {}, {}
    for cod, obs in sdmx(FMI_ER):
        anual = list(cod.values())[-1] == "A"
        for p, v in obs.items():
            if anual:
                a[int(p)] = v
            else:
                q[trim(p)] = v
    conferir(a and q, "FMI (ER): falta a libra anual ou trimestral")
    conferir(all(0.9 < v < 3.0 for d in (a, q) for v in d.values()), "FMI (ER): libra fora de US$ 0,9 a 3,0")
    pior = max(abs(sum(q["%d-%02d" % (x, m)] for m in (3, 6, 9, 12)) / 4 / a[x] - 1)
               for x in a if all("%d-%02d" % (x, m) in q for m in (3, 6, 9, 12)))
    conferir(pior < 0.01, "FMI (ER): média dos trimestres longe da anual (%.2f%%)" % (100 * pior))
    print("Libra (FMI, ER): anual %d a %d, trimestral até %s; %d: US$ %.4f" % (min(a), max(a), max(q), max(a), a[max(a)]))
    return a, q


def bp_uk():
    """BP do Reino Unido com o mundo, trimestral, US$ milhões, com os sinais do FtM
    (conta financeira positiva = entrada de capital; cc + capital + financeira + reservas + erros = 0)."""
    t = {}
    for cod, obs in sdmx(FMI_BOP):
        if cod.get("UNIT") != "USD":
            continue
        ch = cod["BOP_ACCOUNTING_ENTRY"] + "|" + cod["INDICATOR"]
        for p, v in obs.items():
            t.setdefault(ch, {})[trim(p)] = v / 1e6
    g = lambda c: t.get(c, {})                                        # noqa: E731
    v = lambda c, m: g(c).get(m, 0.0)                                 # noqa: E731
    trims = sorted(g("NETCD_T|CAB"))
    pior = 0
    for m in trims:
        e1 = v("NETCD_T|CAB", m) - sum(v("NETCD_T|" + c, m) for c in ("G", "S", "IN1", "IN2"))
        e2 = v("NETCD_T|CAB", m) + v("NETCD_T|KAB", m) - v("NNAFANIL_T|FAB", m) + v("NETCD_T|EO", m)
        e3 = v("NNAFANIL_T|FAB", m) - sum(v(c, m) for c in ("NNAFANIL_T|D_F", "NNAFANIL_T|P_F", "NNAFANIL_T|F_F7",
                                                            "NNAFANIL_T|O_F", "A_T|R_F"))
        e4 = v("NNAFANIL_T|D_F", m) - v("A_NFA_T|D_F", m) + v("L_NIL_T|D_F", m)
        e5 = v("NNAFANIL_T|P_F", m) - v("A_NFA_T|P_F", m) + v("L_NIL_T|P_F", m)
        pior = max(pior, abs(e1), abs(e2), abs(e3), abs(e4), abs(e5))
    conferir(pior <= 5, "BP do Reino Unido (FMI) não fecha: US$ %.1f mi" % pior)
    sel = lambda c, sinal=1: {m: sinal * v(c, m) for m in trims}     # noqa: E731
    out = dict(cc=sel("NETCD_T|CAB"), bens=sel("NETCD_T|G"), serv=sel("NETCD_T|S"), r1=sel("NETCD_T|IN1"),
               r2=sel("NETCD_T|IN2"), ck=sel("NETCD_T|KAB"), eo=sel("NETCD_T|EO"), res=sel("A_T|R_F", -1),
               id_ext=sel("A_NFA_T|D_F", -1), id_pais=sel("L_NIL_T|D_F"), cart_ext=sel("A_NFA_T|P_F", -1),
               cart_pais=sel("L_NIL_T|P_F"),
               outros={m: -(v("NNAFANIL_T|O_F", m) + v("NNAFANIL_T|F_F7", m)) for m in trims},
               cf={m: -(v("NNAFANIL_T|FAB", m) - v("A_T|R_F", m)) for m in trims})
    for m in trims:
        conferir(abs(sum(out[c][m] for c in ("cc", "ck", "cf", "res", "eo"))) <= 5, "BP com os sinais do FtM não fecha em %s" % m)
        conferir(abs(sum(out[c][m] for c in ("id_ext", "id_pais", "cart_ext", "cart_pais", "outros")) - out["cf"][m]) <= 5,
                 "conta financeira por componente não fecha em %s" % m)
    print("BP do Reino Unido (FMI): %s a %s; identidades fecham (maior resto US$ %.2f mi)" % (trims[0], trims[-1], pior))
    return out


def graficos_bp_uk(pib_q, fx_q):
    bp = bp_uk()
    q = {c: soma4(d) for c, d in bp.items()}
    p4 = soma4({m: pib_q[m] * fx_q[m] for m in pib_q if m in fx_q})
    # conferência: conta corrente do FMI x ONS (HBOP, £, dessazonalizada) passada a US$, em 4
    # trimestres (o FMI vem sem ajuste sazonal). Desde 2000 batem (até 0,16% do PIB); antes, o
    # FMI guarda uma edição antiga da ONS e a diferença chega a 0,7% do PIB (1983)
    ons = {"%s-%02d" % (x["year"], 3 * int(x["quarter"][1])): float(x["value"]) for x in baixar(HBOP, json_=True)["quarters"]}
    o4 = soma4({m: ons[m] * fx_q[m] for m in ons if m in fx_q})
    dif = lambda m: abs(100 * (q["cc"][m] - o4[m]) / p4[m])          # noqa: E731
    novo = max((dif(m), m) for m in q["cc"] if m in o4 and m in p4 and m >= "2000-12")
    velho = max((dif(m), m) for m in q["cc"] if m in o4 and m in p4 and m < "2000-12")
    print("  conta corrente FMI x ONS em 4 tri: desde 2000 até %.2f%% do PIB (%s); antes até %.2f%% (%s)"
          % (novo[0], novo[1], velho[0], velho[1]))
    conferir(novo[0] < 0.25, "conta corrente do FMI longe da ONS desde 2000")
    ini = min(q["cc"])

    def em(d, pib_):
        return {m: (100 * x / p4[m] if pib_ else x / 1000) for m, x in d.items() if m in p4 and m >= ini}
    u = max(k for k in q["cc"] if k in p4)
    ccp, ccb = 100 * q["cc"][u] / p4[u], q["cc"][u] / 1000
    print("  BP do Reino Unido em 4 tri até %s: CC US$ %.0f bi (%.1f%% do PIB), financeira %.1f%%, erros %.1f%%"
          % (u, ccb, ccp, 100 * q["cf"][u] / p4[u], 100 * q["eo"][u] / p4[u]))
    V = (("em US$ bilhões", "usd-bi", False, 1), ("em % do PIB", "pct1", True, 1))
    fonte = "FMI (Balance of Payments e ER), ONS (PIB, YBHA) e FtM"
    # cores dos gráficos de BP do usuário: financeira em verde, reservas só com a borda laranja
    contas = [("cc", "Conta corrente", AZUL), ("ck", "Conta capital", AMARELO), ("cf", "Conta financeira", VERDE),
              ("res", "Reservas internacionais", LARANJA), ("eo", "Erros e omissões", VERMELHO)]
    g_bp = dict(id="uk-bp", titulo="Balanço de pagamentos do Reino Unido",
                subtitulo="Acumulado em 4 trimestres, desde %d; %s: conta corrente de %s (%s do PIB)"
                          % (int(ini[:4]), rot_tri(u), usd(ccb), pct(ccp)),
                barra=3, buracoMax=3, fonte=fonte,
                variantes=[dict(rot=r, unidade=un, series=[barras(n, c, em(q[k], p), cs, rotulo=k in ("cc", "cf", "eo"),
                                                                  contorno=k == "res") for k, n, c in contas])
                           for r, un, p, cs in V])
    comp = [("bens", "Balança comercial (bens)", AZUL), ("serv", "Serviços", VERMELHO),
            ("r1", "Renda primária", VERDE), ("r2", "Renda secundária", AZUL_ESCURO)]
    g_cc = dict(id="uk-cc-componentes", titulo="Conta corrente do Reino Unido por componente",
                subtitulo="Acumulado em 4 trimestres, desde %d; %s: bens %s do PIB, serviços %s"
                          % (int(ini[:4]), rot_tri(u), pct(100 * q["bens"][u] / p4[u]), pct(100 * q["serv"][u] / p4[u])),
                barra=3, buracoMax=3, fonte=fonte,
                variantes=[dict(rot=r, unidade=un, series=[barras(n, c, em(q[k], p), cs) for k, n, c in comp]
                                + [linha("Saldo em conta corrente", BRANCO, em(q["cc"], p), cs)]) for r, un, p, cs in V])
    fa = [("id_ext", "IED no exterior", AZUL), ("id_pais", "IED no país", VERMELHO),
          ("cart_ext", "Carteira no exterior", VERDE), ("cart_pais", "Carteira no país", AZUL_ESCURO),
          ("outros", "Outros investimentos e derivativos", AQUA)]
    g_fa = dict(id="uk-conta-financeira", titulo="Conta financeira do Reino Unido por componente",
                subtitulo="Acumulado em 4 trimestres, desde %d, sem as reservas; positivo = entrada de capital; "
                          "%s: saldo de %s" % (int(ini[:4]), rot_tri(u), usd(q["cf"][u] / 1000)),
                barra=3, buracoMax=3, fonte=fonte,
                variantes=[dict(rot=r, unidade=un, series=[barras(n, c, em(q[k], p), cs) for k, n, c in fa]
                                + [linha("Saldo da conta financeira", BRANCO, em(q["cf"], p), cs)]) for r, un, p, cs in V])
    return [g_bp, g_cc, g_fa]


def pink_china():
    """{aba: {"cred"|"deb"|"saldo": {ano: £ milhões}}} da China no capítulo 9 do Pink Book."""
    b = ons_xlsx(PAG_PINK)
    out = {}
    for aba in ("9.2", "9.4", "9.5", "9.6", "9.7"):
        d = xlsx(b, aba)
        cab = next(r for r in sorted(d) if d[r].get("A") == "Country")
        anos = {c: int(v) for c, v in d[cab].items() if re.fullmatch(r"\d{4}", str(v))}
        linhas = [r for r in sorted(d) if r > cab and str(d[r].get("A", "")).strip() == "Asia, China"]
        conferir(len(linhas) == 3, "Pink Book %s: esperava 3 linhas da China, achei %d" % (aba, len(linhas)))
        out[aba] = {k: {a: num(d[r].get(c)) for c, a in anos.items()} for k, r in zip(("cred", "deb", "saldo"), linhas)}
        for a in anos.values():
            x = out[aba]
            conferir(abs(x["cred"][a] - x["deb"][a] - x["saldo"][a]) <= 2,
                     "Pink Book %s %d: crédito - débito != saldo" % (aba, a))
    anos = sorted(out["9.2"]["saldo"])
    for a in anos:
        soma = sum(out[s]["saldo"][a] for s in ("9.4", "9.5", "9.6", "9.7"))
        conferir(abs(soma - out["9.2"]["saldo"][a]) <= 3, "Pink Book %d: componentes != conta corrente" % a)
    print("Pink Book (China): %d a %d; conta corrente %d: £ %.0f mi" % (anos[0], anos[-1], anos[-1], out["9.2"]["saldo"][anos[-1]]))
    return out


def graficos_bp(pink, pib, fx):
    anos = sorted(a for a in pink["9.2"]["saldo"] if a in pib and a in fx)
    conferir(anos[-1] == max(pink["9.2"]["saldo"]), "falta PIB ou libra do último ano do Pink Book")

    def em(d, pib_=False):
        # US$ bilhões pela média anual da libra; % do PIB com libra sobre libra
        return {a: (100 * d[a] / pib[a] if pib_ else d[a] * fx[a] / 1000) for a in anos}
    u = anos[-1]
    cc = pink["9.2"]["saldo"]
    cats = [str(a) for a in anos]
    V = (("em US$ bilhões", "usd-bi", False, 1), ("em % do PIB", "pct1", True, 1))
    fonte = "ONS (Pink Book, cap. 9; PIB, YBHA), FMI (ER) e FtM"
    comp = [("Balança comercial (bens)", AZUL, "9.4"), ("Serviços", VERMELHO, "9.5"),
            ("Renda primária", VERDE, "9.6"), ("Renda secundária", AZUL_ESCURO, "9.7")]
    variantes = []
    for rot, un, p, casas in V:
        variantes.append(dict(rot=rot, unidade=un,
                              series=[cat_barras(n, c, em(pink[s]["saldo"], p), anos, casas) for n, c, s in comp]
                              + [cat_linha("Saldo em conta corrente", BRANCO, em(cc, p), anos, casas)]))
    ccu = cc[u] * fx[u] / 1000
    print("  conta corrente com a China %d: US$ %.1f bi, %.2f%% do PIB" % (u, ccu, 100 * cc[u] / pib[u]))
    g_cc = dict(id="uk-china-cc", titulo="Conta corrente do Reino Unido com a China por componente",
                subtitulo="Anual, desde %d; %d: %s (%s do PIB)" % (anos[0], u, usd(ccu, 1), pct(100 * cc[u] / pib[u])),
                categorias=cats, barra=0.8, fonte=fonte, variantes=variantes)
    # fluxos: créditos para cima, débitos para baixo
    renda = lambda lado: {a: pink["9.6"][lado][a] + pink["9.7"][lado][a] for a in anos}     # noqa: E731
    neg = lambda d: {a: -v for a, v in d.items()}                                               # noqa: E731
    fl = [("Exportação de bens", AZUL, pink["9.4"]["cred"]), ("Exportação de serviços", VERMELHO, pink["9.5"]["cred"]),
          ("Renda recebida", VERDE, renda("cred")),
          ("Importação de bens", AZUL_ESCURO, neg(pink["9.4"]["deb"])), ("Importação de serviços", AZUL_CLARO, neg(pink["9.5"]["deb"])),
          ("Renda paga", VINHO, neg(renda("deb")))]
    for a in anos:
        conferir(abs(sum(d[a] for _, _, d in fl) - cc[a]) <= 4, "fluxos com a China %d não fecham o saldo" % a)
    variantes = []
    for rot, un, p, casas in V:
        variantes.append(dict(rot=rot, unidade=un, series=[cat_barras(n, c, em(d, p), anos, casas) for n, c, d in fl]
                              + [cat_linha("Saldo em conta corrente", BRANCO, em(cc, p), anos, casas)]))
    x, m = pink["9.2"]["cred"][u] * fx[u] / 1000, pink["9.2"]["deb"][u] * fx[u] / 1000
    print("  créditos %d: US$ %.1f bi; débitos US$ %.1f bi" % (u, x, m))
    g_fl = dict(id="uk-china-fluxos", titulo="Conta corrente do Reino Unido com a China: créditos e débitos",
                subtitulo="Anual, desde %d; %d: US$ %s bi a receber e US$ %s bi a pagar"
                          % (anos[0], u, cf.br(x, 1), cf.br(m, 1)),
                categorias=cats, barra=0.8, fonte=fonte, variantes=variantes)
    return [g_cc, g_fl]


# ---------------------------------------------------------------- carros

def grafico_carros():
    variantes = []
    for ano, lista in CARROS.items():
        conferir(len(lista) == 10, "CARROS %s: precisa de 10" % ano)
        linhas = []
        for i, (modelo, pais, grupo) in enumerate(lista, 1):
            ch = lambda t: dict(t=t, cor=VERMELHO, forte=True) if "China" in t else t        # noqa: E731
            linhas.append([str(i), ch(modelo) if "China" in grupo else modelo, ch(pais), ch(grupo)])
        variantes.append(dict(rot=ROT_CARROS[ano], linhas=linhas))
    n = sum("China" in gr for _, _, gr in CARROS["2026"])
    print("  carros: %d de 10 em 2026 com controlador chinês" % n)
    # o cartão de tabela não escreve a fonte (só a apresentação): vai também na nota, embaixo
    fonte = "SMMT (via AROnline, Best Selling Cars Blog e best-selling-cars.com) e FtM"
    return dict(id="uk-carros", tipo="tabela", titulo="Os 10 carros mais vendidos no Reino Unido",
                subtitulo="Carros novos emplacados; em vermelho, marcas de grupos chineses",
                fonte=fonte, nota="Fonte: %s." % fonte,
                colunas=[{"rot": "Posição"}, {"rot": "Modelo"}, {"rot": "País da marca"},
                         {"rot": "Grupo controlador (sede)"}],
                variantes=variantes)


# ---------------------------------------------------------------- VA por setor

def va_ons():
    """{ano: {seção: (nominal, CVM)}} e o total, do GDP low level aggregates."""
    b = ons_xlsx(PAG_LLA)
    tabs = {}
    for aba in ("1", "2a"):
        d = xlsx(b, aba)
        cab = next(r for r in sorted(d) if any(str(v).startswith("Total GVA") for v in d[r].values()))
        col = {}
        for c, v in d[cab].items():
            s = str(v).split("\n")[0].strip()
            if re.fullmatch(r"[A-T]", s):
                col[s] = c
            elif str(v).startswith("Total GVA"):
                col["TOT"] = c
        conferir(len(col) == 21, "LLA aba %s: achei %d colunas de seção" % (aba, len(col)))
        t = {}
        for r in d:
            a = str(d[r].get("A", "")).strip()
            if re.fullmatch(r"\d{4}", a):
                t[int(a)] = {s: num(d[r].get(c)) for s, c in col.items()}
        tabs[aba] = t
    return tabs["1"], tabs["2a"]


def va_sw():
    """{ano: {coluna: £ milhões de 1985}} do Sefton e Weale (bloco a preços de 1985)."""
    d = xlsx(baixar(SW), "Ind output KP")
    ini = next(r for r in sorted(d) if "1985" in str(d[r].get("P", "")))
    t = {}
    for r in sorted(d):
        a = str(d[r].get("A", "")).strip()
        if r >= ini and re.fullmatch(r"\d{4}", a):
            t[int(a)] = {c: num(d[r].get(c)) or 0.0 for c in "BCDEFGHIJKLMNO"}
    conferir(min(t) <= 1960 and max(t) == 1990, "Sefton e Weale: anos %s a %s" % (min(t), max(t)))
    return t


def contribuicoes():
    """{ano t: {grupo: contribuição (p.p.) para o crescimento do VA em t}} e {ano: crescimento do VA (%)}."""
    nom, cvm = va_ons()
    sw = va_sw()
    c, cresc = {}, {}
    for t in range(1961, 1991):
        tot0 = sw[t - 1]["O"]
        c[t] = {n: 100 * sum(sw[t][x] - sw[t - 1][x] for x in cols) / tot0 for n, _, cols in SETORES}
        cresc[t] = 100 * (sw[t]["O"] / tot0 - 1)
        conferir(abs(sum(c[t].values()) - cresc[t]) <= 0.1, "Sefton e Weale %d: setores != total" % t)
    pior = 0
    for t in range(1991, max(cvm) + 1):
        tot = nom[t - 1]["TOT"]
        c[t] = {n: 100 * sum(nom[t - 1][s] / tot * (cvm[t][s] / cvm[t - 1][s] - 1) for s in secs) for n, secs, _ in SETORES}
        cresc[t] = 100 * (cvm[t]["TOT"] / cvm[t - 1]["TOT"] - 1)
        pior = max(pior, abs(sum(c[t].values()) - cresc[t]))
    conferir(pior <= 0.05, "ONS: soma das contribuições != crescimento do VA (%.3f p.p.)" % pior)
    print("VA: Sefton e Weale 1961-1990, ONS 1991-%d (maior diferença da soma: %.3f p.p.)" % (max(c), pior))
    return c, cresc


def graficos_va():
    c, cresc = contribuicoes()
    fim = max(c)
    ranking, linhas = [], []
    for b in BASES:
        nivel, acum, tot = 1.0, {n: 0.0 for n, _, _ in SETORES}, {b: 0.0}
        serie = {n: {b: 0.0} for n in acum}
        for t in range(b + 1, fim + 1):
            for n in acum:
                acum[n] += c[t][n] * nivel
                serie[n][t] = acum[n]
            nivel *= 1 + cresc[t] / 100
            tot[t] = 100 * (nivel - 1)
        conferir(abs(sum(acum.values()) - tot[fim]) <= 0.2, "contribuições acumuladas desde %d != total" % b)
        # "pp" (duas casas) é a unidade que o app.js do ftm.app.br já conhece: unidade nova
        # cai em "%" lá até o app.js ser sincronizado (foi o "%" no lugar de £ em 14/12/2026)
        casas = 2 if b >= 2010 else 1
        ordem = sorted(acum, key=lambda n: -acum[n])
        print("  desde %d: VA %+.1f%%; maior %s %+.1f p.p." % (b, tot[fim], ordem[0], acum[ordem[0]]))
        un = "pp" if casas == 2 else "pp1"
        ranking.append(dict(rot="desde %d" % b, unidade=un,
                            itens=[["Valor adicionado total", round(tot[fim], casas) + 0.0, BRANCO, True]]
                            + [[n, round(acum[n], casas) + 0.0, AZUL if acum[n] >= 0 else VERMELHO] for n in ordem]))
        top = sorted(acum, key=lambda n: -abs(acum[n]))[:6]
        demais = {k: sum(serie[n][k] for n in acum if n not in top) for k in tot}
        conferir(all(n in COR_SETOR for n in top), "setor sem cor fixa: %s" % [n for n in top if n not in COR_SETOR])
        conferir(len({COR_SETOR[n] for n in top}) == len(top), "desde %d: dois setores com a mesma cor" % b)
        anos = list(range(b, fim + 1))
        # janela longa: rótulo de 5 em 5 anos no eixo (o ano inteiro fica na caixa do mouse)
        curtas = [str(a) if len(anos) <= 30 or a % 5 == 0 else "" for a in anos]
        linhas.append(dict(rot="desde %d" % b, unidade=un, categorias=curtas, categoriasLongas=[str(a) for a in anos],
                           series=[cat_barras(n, COR_SETOR[n], serie[n], anos, casas)
                                   for n in sorted(top, key=lambda n: -acum[n])]
                           + [cat_barras("Demais setores", CINZA, demais, anos, casas, contorno=True),
                              cat_linha("Valor adicionado total", BRANCO, tot, anos, casas)]))
    g_rank = dict(id="uk-va-setores", tipo="ranking", sinal=True,
                  titulo="Contribuição de cada setor para o crescimento real do valor adicionado do Reino Unido",
                  subtitulo="Acumulado até %d, em pontos percentuais do valor adicionado do ano-base" % fim,
                  fonte="ONS (GDP low level aggregates), Sefton e Weale (1995, via ESCoE) e FtM", variantes=ranking)
    g_lin = dict(id="uk-va-setores-tempo", titulo="Crescimento real acumulado do valor adicionado do Reino Unido por setor",
                 subtitulo="Contribuição acumulada de cada setor, em pontos percentuais do valor adicionado do ano-base",
                 barra=0.8,
                 fonte="ONS (GDP low level aggregates), Sefton e Weale (1995, via ESCoE) e FtM", variantes=linhas)
    return [g_rank, g_lin]


# ---------------------------------------------------------------- PIB da China pela ótica da demanda

# Anuário Estatístico da China 2025 (NBS), tabelas 3-4 (índice do PIB, ano anterior = 100) e 3-14 (拉动:
# contribuição dos três componentes da demanda, em p.p., a preços constantes). As tabelas só saem como
# imagem (html/C03-04.jpg e C03-14.jpg): valores transcritos e conferidos (as três parcelas somam o PIB,
# com diferença de no máximo 0,1 p.p. de arredondamento). Ano: (PIB, consumo final, formação de capital,
# exportação líquida).
ANUARIO_CN = "https://www.stats.gov.cn/sj/ndsj/2025/indexch.htm"
PIB_DEMANDA_CN = {
    2000: (8.6, 6.8, 1.8, 0.0), 2001: (8.3, 4.2, 5.2, -1.1), 2002: (9.2, 5.4, 3.6, 0.2), 2003: (10.1, 3.8, 6.8, -0.5),
    2004: (10.1, 4.4, 6.2, -0.5), 2005: (11.5, 6.6, 3.7, 1.1), 2006: (12.7, 5.6, 5.3, 1.8), 2007: (14.2, 6.9, 6.2, 1.1),
    2008: (9.7, 4.3, 5.1, 0.3), 2009: (9.4, 5.4, 7.9, -4.0), 2010: (10.6, 5.1, 6.6, -1.1), 2011: (9.5, 6.3, 3.8, -0.6),
    2012: (7.9, 4.3, 3.3, 0.2), 2013: (7.8, 3.9, 4.1, -0.3), 2014: (7.5, 4.2, 3.3, -0.1), 2015: (7.0, 4.8, 1.6, 0.6),
    2016: (6.8, 4.6, 3.0, -0.8), 2017: (6.9, 3.9, 2.7, 0.3), 2018: (6.8, 4.5, 2.9, -0.6), 2019: (6.1, 3.6, 1.8, 0.7),
    2020: (2.3, -0.1, 1.8, 0.7), 2021: (8.6, 5.2, 1.7, 1.7), 2022: (3.1, 1.5, 1.2, 0.4), 2023: (5.4, 4.6, 1.4, -0.6),
    2024: (5.0, 2.2, 1.3, 1.5)}
# Anos depois do anuário: o comunicado estatístico do ano (2025) e a análise do NBS do último trimestre
# divulgado (acumulado no ano), lidos da página e conferidos
NBS_ANO = {2025: "https://www.stats.gov.cn/sj/zxfb/202602/t20260228_1962662.html"}
NBS_ACUM = (2026, "jan-set", "前三季度", "https://www.stats.gov.cn/sj/sjjd/202610/t20261019_1965647.html")
# Meta de crescimento do relatório de trabalho do governo (两会, março): (piso, teto); 2020 sem meta
# (pandemia); 2017 "cerca de 6,5%, ou mais se possível"; 2021 "acima de 6%"
METAS_CN = {2000: (7, 7), 2001: (7, 7), 2002: (7, 7), 2003: (7, 7), 2004: (7, 7), 2005: (8, 8), 2006: (8, 8),
            2007: (8, 8), 2008: (8, 8), 2009: (8, 8), 2010: (8, 8), 2011: (8, 8), 2012: (7.5, 7.5), 2013: (7.5, 7.5),
            2014: (7.5, 7.5), 2015: (7, 7), 2016: (6.5, 7), 2017: (6.5, 6.5), 2018: (6.5, 6.5), 2019: (6, 6.5),
            2021: (6, 6), 2022: (5.5, 5.5), 2023: (5, 5), 2024: (5, 5), 2025: (5, 5), 2026: (4.5, 5)}


def texto_nbs(url):
    t = baixar(url).decode("utf-8", "replace")
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    return re.sub(r"\s+", "", t)


def nbs_demanda(t):
    """(consumo, capital, exportação líquida) em p.p. das frases "...拉动...增长X个百分点" do NBS."""
    v = []
    for comp in ("最终消费支出", "资本形成总额", "货物和服务净出口"):
        achados = set(re.findall(comp + r"拉动(?:国内生产总值|GDP)增长(-?\d+\.\d)个百分点", t))
        conferir(len(achados) == 1, "NBS: %s com %d valores de 拉动 (%s)" % (comp, len(achados), sorted(achados)))
        v.append(float(achados.pop()))
    return v


def grafico_pib_china():
    d = dict(PIB_DEMANDA_CN)
    for ano, url in NBS_ANO.items():
        t = texto_nbs(url)
        m = re.search(r"全年国内生产总值(?:\[\d+\])?\d+亿元，比上年增长(\d+\.\d)%", t)
        conferir(m, "NBS %d: não achei o crescimento do PIB" % ano)
        d[ano] = (float(m.group(1)),) + tuple(nbs_demanda(t))
    ano_a, rot_a, chave, url = NBS_ACUM
    t = texto_nbs(url)
    m = re.search(chave + r"[^。]{0,40}?国内生产总值[^。]{0,40}?同比增长(\d+\.\d)%", t)
    conferir(m, "NBS %d (%s): não achei o crescimento do PIB" % (ano_a, rot_a))
    d[ano_a] = (float(m.group(1)),) + tuple(nbs_demanda(t))
    pior = max(abs(p - c - k - x) for p, c, k, x in d.values())
    conferir(pior <= 0.15, "PIB da China: componentes longe do total (%.2f p.p.)" % pior)
    anos = sorted(d)
    conferir(anos == list(range(2000, ano_a + 1)), "PIB da China: anos faltando")
    u = d[ano_a]
    print("PIB da China (NBS): %d a %d; maior resto das parcelas %.2f p.p.; %d (%s): PIB %.1f%%, consumo %.1f, "
          "capital %.1f, exportação líquida %.1f p.p.; meta %s" % (anos[0], ano_a, pior, ano_a, rot_a, *u, METAS_CN[ano_a]))
    cats = [str(a) if a != ano_a else "%d (%s)" % (a, rot_a) for a in anos]
    comp = [("Consumo final", AZUL, 1), ("Formação bruta de capital", VERMELHO, 2),
            ("Exportação líquida", VERDE, 3)]
    teto = {a: m[1] for a, m in METAS_CN.items() if a in d}
    piso = {a: m[0] for a, m in METAS_CN.items() if a in d and m[0] != m[1]}
    lo, hi = METAS_CN[ano_a]
    return dict(id="china-pib-demanda", unidade="pp1", barra=0.8, categorias=[str(a) for a in anos], categoriasLongas=cats,
                titulo="Crescimento real do PIB da China, contribuição dos componentes da demanda e meta do governo",
                subtitulo="PIB em %%, componentes em p.p.; %d: %s sobre %s de %d; meta de %d: %s%% a %s%%"
                          % (ano_a, rot_a, rot_a, ano_a - 1, ano_a, cf.br(lo, 1 if lo % 1 else 0), cf.br(hi, 1 if hi % 1 else 0)),
                fonte="NBS (Anuário Estatístico da China 2025, tabelas 3-4 e 3-14; comunicado estatístico de 2025; "
                      "análise do %s de %d), relatórios de trabalho do governo e FtM; sem meta em 2020" % (rot_a, ano_a),
                series=[cat_barras(n, c, {a: d[a][i] for a in anos}, anos) for n, c, i in comp]
                + [cat_linha("PIB", BRANCO, {a: d[a][0] for a in anos}, anos, unidade="pct1"),
                   cat_serie("Meta do governo", AMARELO, teto, anos, tipo="pontos", forma="losango", unidade="pct1"),
                   cat_serie("Piso da meta, quando em faixa", AMARELO, piso, anos, tipo="pontos", forma="triangulo",
                             unidade="pct1")])


# ---------------------------------------------------------------- balança da China

def imts():
    """{(fluxo, parceiro): {"aaaa-mm": US$ bi}} do IMTS (dados da alfândega da China)."""
    d = baixar(IMTS, json_=True)
    st = d["data"]["structures"][0]
    dims = [[v["id"] for v in x["values"]] for x in st["dimensions"]["series"]]
    nomes = [x["id"] for x in st["dimensions"]["series"]]
    pi, pc = nomes.index("INDICATOR"), nomes.index("COUNTERPART_COUNTRY")
    tempo = [v["value"] for v in st["dimensions"]["observation"][0]["values"]]
    out = {}
    for k, s in d["data"]["dataSets"][0]["series"].items():
        i = [int(x) for x in k.split(":")]
        fl = "x" if dims[pi][i[pi]] == "XG_FOB_USD" else "m"
        par = {"G998": "ue", "GBR": "uk", "USA": "eua"}[dims[pc][i[pc]]]
        out[(fl, par)] = {tempo[int(j)].replace("-M", "-"): float(v[0]) / 1e9 for j, v in s["observations"].items()
                          if v[0] not in (None, "", "NaN")}
    return out


def gacc_mes(url):
    """((ano, mês), {linha: (exportação, importação) do mês em US$ bi}) da tabela 2 do boletim da alfândega."""
    t = pagina(url).decode("utf-8", "replace")
    tit = re.search(r"Origin/Destination,\s*(\d+)\.(\d{4})", t)
    conferir(tit, "GACC: título da tabela 2 em %s" % url)
    out = {}
    for tr in re.findall(r"<tr.*?</tr>", t, re.S | re.I):
        cel = [html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
               for c in re.findall(r"<td.*?</td>", tr, re.S | re.I)]
        if len(cel) < 7:
            continue
        nome = cel[0].rstrip(":：").strip().upper()
        if nome not in ("TOTAL", "EU", "UNITED KINGDOM", "UNITED STATES"):
            continue
        v = [num(x.replace(",", "")) if x not in ("-", "") else 0.0 for x in cel[1:]]
        ix, im = (2, 4) if len(v) >= 9 else (1, 2)              # janeiro só tem uma coluna por fluxo
        conferir(v[ix] is not None and v[im] is not None, "GACC %s: número ilegível" % nome)
        out[{"TOTAL": "tot", "EU": "ue", "UNITED KINGDOM": "uk", "UNITED STATES": "eua"}[nome]] = (v[ix] / 1e6, v[im] / 1e6)
    conferir(len(out) == 4, "GACC: faltam linhas em %s" % url)
    return (int(tit.group(2)), int(tit.group(1))), out


def gacc():
    t = pagina(GACC).decode("utf-8", "replace")
    lin = re.search(r"Imports and Exports by Country.*?</tr>", t, re.S)
    conferir(lin, "GACC: linha da tabela 2 no índice")
    out = {}
    for u, _ in re.findall(r'href="?(http[^" >]+)"?\s*>\s*(\w+)\.', lin.group(0)):
        (a, m), d = gacc_mes(u)
        out["%d-%02d" % (a, m)] = d
    return out


def weo():
    d = baixar(WEO, json_=True)
    st = d["data"]["structures"][0]
    tempo = [v["value"] for v in st["dimensions"]["observation"][0]["values"]]
    s = next(iter(d["data"]["dataSets"][0]["series"].values()))
    out = {int(tempo[int(j)]): float(v[0]) / 1e9 for j, v in s["observations"].items() if v[0] not in (None, "")}
    ed = s.get("attributes", [None] * 4)[-1]
    print("PIB da China (FMI, WEO): até %d; atualização do país %s" % (max(out), ed))
    return out, ed


def grafico_china():
    fx, fm = cf.fred("XTEXVA01CNM667N"), cf.fred("XTIMVA01CNM667N")
    s = {("x", "tot"): {k: v / 1e9 for k, v in fx.items()}, ("m", "tot"): {k: v / 1e9 for k, v in fm.items()}}
    s.update(imts())
    g = gacc()
    # meses em comum: a alfândega bate com FRED (total) e IMTS (parceiros)? O IMTS
    # da UE em 2026 saiu de 2% a 3% abaixo da alfândega em abr, mai e jul (os outros
    # meses batem); por isso os meses do boletim do ano valem a alfândega, a fonte original.
    pior = {"tot": (0, ""), "par": (0, "")}
    for mes, d in g.items():
        for par, (x, m) in d.items():
            for fl, v in (("x", x), ("m", m)):
                if mes in s[(fl, par)]:
                    q = "tot" if par == "tot" else "par"
                    pior[q] = max(pior[q], (abs(s[(fl, par)][mes] / v - 1), "%s %s %s" % (mes, fl, par)))
    print("GACC x FRED (total): maior diferença %.2f%% (%s); x IMTS (parceiros): %.2f%% (%s)"
          % (100 * pior["tot"][0], pior["tot"][1], 100 * pior["par"][0], pior["par"][1]))
    conferir(pior["tot"][1] and pior["tot"][0] < 0.005, "boletim da alfândega não bate com o total do FRED")
    conferir(pior["par"][1] and pior["par"][0] < 0.05, "boletim da alfândega não bate com o IMTS")
    for mes, d in g.items():
        for par, (x, m) in d.items():
            s[("x", par)][mes] = x
            s[("m", par)][mes] = m
    fim = min(max(v) for v in s.values())
    meses = lambda a: ["%d-%02d" % (a, m) for m in range(1, 13)]       # noqa: E731
    ini = 1992
    for d in s.values():
        conferir(all(k in d for a in range(ini, int(fim[:4])) for k in meses(a)), "balança da China: falta mês")
    saldo = {p: {k: s[("x", p)][k] - s[("m", p)][k] for k in s[("x", p)] if k in s[("m", p)]} for p in ("tot", "ue", "uk", "eua")}
    anos = list(range(ini, int(fim[:4]) + (1 if fim[5:] == "12" else 0)))

    def ano(d, a):
        return sum(d[k] for k in meses(a))
    ult12 = ["%d-%02d" % (int(fim[:4]) - (1 if m > int(fim[5:]) else 0), m) for m in range(1, 13)]
    por = {p: [ano(d, a) for a in anos] + ([sum(d[k] for k in ult12)] if fim[5:] != "12" else []) for p, d in saldo.items()}
    por["resto"] = [t - e - u - a for t, e, u, a in zip(por["tot"], por["ue"], por["uk"], por["eua"])]
    pib, ed = weo()
    mf = int(fim[5:])
    pibs = [pib[a] for a in anos] + ([pib[int(fim[:4]) - 1] * (12 - mf) / 12 + pib[int(fim[:4])] * mf / 12] if mf != 12 else [])
    cats = [str(a) for a in anos] + ([fim[:4]] if mf != 12 else [])
    longas = [str(a) for a in anos] + (["12 meses até %s" % cf.rot_mes(fim)] if mf != 12 else [])
    nomes = [("eua", "EUA", AZUL), ("ue", "União Europeia", VERMELHO), ("uk", "Reino Unido", VERDE),
             ("resto", "Resto do mundo", AZUL_ESCURO)]
    variantes = []
    for rot, un, f, casas in (("em US$ bilhões", "usd-bi", lambda v, i: v, 1),
                              ("em % do PIB da China", "%", lambda v, i: 100 * v / pibs[i], 2)):
        ser = lambda nome, cor, vals, **ex: dict(nome=nome, cor=cor, dados=[[str(i), round(f(v, i), casas)] for i, v in enumerate(vals)], **ex)  # noqa: E731
        variantes.append(dict(rot=rot, unidade=un,
                              series=[ser(n, c, por[p], tipo="barra") for p, n, c in nomes]
                              + [ser("Saldo total", BRANCO, por["tot"], largura=5, rotulo=True)]))
    t, u = por["tot"][-1], por["uk"][-1]
    print("  balança da China, %s: total US$ %.0f bi (%.1f%% do PIB); RU US$ %.1f bi; UE US$ %.0f bi; EUA US$ %.0f bi"
          % (longas[-1], t, 100 * t / pibs[-1], u, por["ue"][-1], por["eua"][-1]))
    sub = "Saldo por ano, desde %d" % ini
    if mf != 12:
        sub += "; %s = 12 meses até %s" % (fim[:4], cf.rot_mes(fim))
    x12, m12 = ({k: v / 1000 for k, v in soma_meses(s[(fl, "tot")]).items() if k <= fim} for fl in ("x", "m"))
    print("  comércio da China em 12 meses até %s: exportação US$ %.2f tri, importação US$ %.2f tri" % (fim, x12[fim], m12[fim]))
    g_com = dict(id="china-comercio-total", titulo="Exportação e importação da China",
                 subtitulo="Acumulado em 12 meses, em US$ trilhões, desde %d; %s: exportação de US$ %s tri e importação "
                           "de US$ %s tri" % (int(min(x12)[:4]), cf.rot_mes(fim), cf.br(x12[fim], 2), cf.br(m12[fim], 2)),
                 unidade="usd-tri", fonte="Alfândega da China (GACC), via OCDE (MEI) e FRED; FtM",
                 series=[linha("Exportação", VERMELHO, x12, 2), linha("Importação", AZUL, m12, 2)])
    var_tot = []
    for rot, un, f, casas in (("em US$ bilhões", "usd-bi", lambda v, i: v, 1),
                              ("em % do PIB da China", "%", lambda v, i: 100 * v / pibs[i], 2)):
        var_tot.append(dict(rot=rot, unidade=un, series=[
            dict(nome=n, cor=c, dados=[[str(i), round(f(v, i), casas) + 0.0] for i, v in enumerate(por[p])],
                 largura=5 if p == "tot" else 3, rotulo=True)
            for p, n, c in (("tot", "Total", BRANCO), ("eua", "EUA", AZUL), ("ue", "União Europeia", VERMELHO))]))
    g_tot = dict(id="china-saldo-total-eua-ue", titulo="Balança comercial da China: total, EUA e União Europeia",
                 subtitulo=sub, categorias=cats, categoriasLongas=longas,
                 fonte="Alfândega da China (GACC), via OCDE (MEI), FRED e FMI (IMTS); PIB: FMI (WEO); FtM",
                 variantes=var_tot)
    return saldo["tot"], g_com, g_tot, dict(id="china-balanca-parceiros", titulo="Balança comercial da China por parceiro",
                subtitulo=sub, categorias=cats, categoriasLongas=longas, barra=0.8,
                fonte="Alfândega da China (GACC), via OCDE (MEI), FRED e FMI (IMTS); PIB: FMI (WEO); FtM",
                variantes=variantes)


# ---------------------------------------------------------------- veículos e câmbio da China

def acum12(ytd, escala):
    """{"aaaa-mm": soma de 12 meses} a partir do acumulado no ano {ano: [jan..]}:
    S(a, m) = acumulado(a, m) + total(a - 1) - acumulado(a - 1, m); dezembro = o total do ano."""
    out = {}
    for a, v in ytd.items():
        if len(v) == 12 and v[11] is not None:
            out["%d-12" % a] = v[11] * escala
        ant = ytd.get(a - 1)
        if not ant or len(ant) < 12 or ant[11] is None:
            continue
        for m, x in enumerate(v[:11], 1):
            if x is not None and ant[m - 1] is not None:
                out["%d-%02d" % (a, m)] = (x + ant[11] - ant[m - 1]) * escala
    return out


def grafico_veiculos():
    """Exportação e importação de veículos e de carros de passeio da China, em 12 meses (mil unidades)."""
    s = {}
    for fl in ("x", "m"):
        v = {a: list(x) for a, x in AUTOS_VEIC[fl].items()}
        for i, x in enumerate(v[2014]):          # meses de 2014 que faltam: pela variação do acumulado de 2015
            if x is None:
                v[2014][i] = v[2015][i] / (1 + AUTOS_VEIC_PCT_ACUM_2015[fl][i] / 100)
        conferir(all(abs(v[2015][i] / v[2014][i] - 1 - AUTOS_VEIC_PCT_ACUM_2015[fl][i] / 100) < 0.12
                     for i in range(5, 12)), "GACC: acumulado de 2014 não bate com a variação de 2015 (%s)" % fl)
        c = {a: list(x) for a, x in AUTOS_CARROS[fl].items()}
        for d, pj in ((v, AUTOS_PCT_JAN2021[fl][0]), (c, AUTOS_PCT_JAN2021[fl][1])):
            conferir(d[2020][0] is None, "GACC: jan/2020 já está nas constantes")
            d[2020][0] = d[2021][0] / (1 + pj / 100)  # jan/2020 saiu junto com fevereiro: pela variação de jan/2021
            conferir(d[2020][0] < d[2020][1], "GACC: jan/2020 refeito maior que jan-fev (%s)" % fl)
        s[(fl, "veic")] = acum12(v, 10)          # 10 mil unidades -> mil
        s[(fl, "carros")] = acum12(c, 1 / 1000)
        for m, c in s[(fl, "carros")].items():
            conferir(c <= s[(fl, "veic")].get(m, c) + 20, "GACC %s: mais carros de passeio que veículos em %s" % (fl, m))
        conferir(all(x > 0 for d in (s[(fl, "veic")], s[(fl, "carros")]) for x in d.values()), "GACC: soma negativa")
    u = max(s[("x", "veic")])
    conferir(all(max(d) == u for d in s.values()), "GACC: séries terminam em meses diferentes")
    print("Veículos da China (GACC), 12 meses até %s: exportação %.0f mil (carros %.0f mil), importação %.0f mil (carros %.0f mil)"
          % (u, s[("x", "veic")][u], s[("x", "carros")][u], s[("m", "veic")][u], s[("m", "carros")][u]))
    ser = [(("x", "veic"), "Exportação, veículos", VERMELHO, 5), (("x", "carros"), "Exportação, carros de passeio", LARANJA, 3),
           (("m", "veic"), "Importação, veículos", AZUL, 5), (("m", "carros"), "Importação, carros de passeio", AZUL_CLARO, 3)]
    return dict(id="china-veiculos", titulo="Exportação e importação de veículos da China",
                subtitulo="Em milhares de unidades, acumulado em 12 meses; %s: exportação de %s mil veículos"
                          % (cf.rot_mes(u), "{:,.0f}".format(s[("x", "veic")][u]).replace(",", ".")),
                unidade="mil", fonte="Alfândega da China (GACC, boletim mensal, tabelas 13 e 14), Brad Setser (CFR) e FtM",
                series=[linha(n, c, s[k], 0, largura=w) for k, n, c, w in ser])


def grafico_cambio_china(saldo_aduana):
    """Subvalorização estimada do yuan pelo modelo de conta corrente do FMI, no método de Setser."""
    bp = {}
    for cod, obs in sdmx(FMI_BOP_CHN):
        bp[cod["INDICATOR"]] = {trim(p): v / 1e9 for p, v in obs.items()}
    pib_cny = {}
    for _, obs in sdmx(FMI_PIB_CHN):
        pib_cny.update({trim(p): v / 1e9 for p, v in obs.items()})
    fx = {}
    for _, obs in sdmx(FMI_ER_CHN):
        fx.update({trim(p): v for p, v in obs.items() if p >= "2009"})
    conferir(bp.get("CAB") and bp.get("G") and pib_cny and fx, "FMI: falta conta corrente, bens, PIB ou câmbio da China")
    conferir(all(5.5 < v < 8.5 for v in fx.values()), "FMI (ER): yuan fora de 5,5 a 8,5 por dólar")
    pib = {m: pib_cny[m] / fx[m] for m in pib_cny if m in fx}
    # alfândega por trimestre (US$ bi): só trimestres com os 3 meses
    adu = {}
    for k, v in saldo_aduana.items():
        q = "%s-%02d" % (k[:4], 3 * ((int(k[5:7]) - 1) // 3 + 1))
        adu.setdefault(q, []).append(v)
    adu = {q: sum(v) for q, v in adu.items() if len(v) == 3}
    ajuste = {q: (adu[q] - bp["G"][q] if q >= SETSER_AJUSTE_DESDE else 0.0) for q in bp["G"] if q in adu}
    cc4, aj4, pib4 = soma4(bp["CAB"]), soma4({q: bp["CAB"][q] + ajuste[q] for q in ajuste}), soma4(pib)
    # conferência: PIB em US$ (4 trimestres) contra o WEO nos quartos trimestres
    w, _ = weo()
    dif = max((abs(pib4[m] / w[int(m[:4])] - 1), m) for m in pib4 if m.endswith("-12") and int(m[:4]) in w)
    print("  PIB da China em US$ (QNEA x ER) contra o WEO: maior diferença %.2f%% (%s)" % (100 * dif[0], dif[1][:4]))
    conferir(dif[0] < 0.02, "PIB da China em US$ longe do WEO")
    desvio = lambda d: {m: -SETSER_ELAST * (100 * d[m] / pib4[m] - SETSER_NORMA)     # noqa: E731
                        for m in d if m in pib4 and m >= "2011-06"}
    pub, aj = desvio(cc4), desvio(aj4)
    u = max(pub)
    conferir(max(aj) == u, "conta corrente ajustada termina em outro trimestre")
    print("  câmbio da China, %s: conta corrente %.2f%% do PIB (ajustada %.2f%%); desvio %.1f%% (ajustado %.1f%%)"
          % (u, 100 * cc4[u] / pib4[u], 100 * aj4[u] / pib4[u], pub[u], aj[u]))
    return dict(id="china-cambio-setser", titulo="Subvalorização estimada do yuan pelo modelo de conta corrente do FMI",
                subtitulo="Em %%, sem ajuste cíclico; negativo = yuan abaixo do nível de equilíbrio; %s: %s (publicada) e %s (ajustada)"
                          % (rot_tri(u), pct(pub[u]), pct(aj[u])),
                unidade="pct1", buracoMax=3, fonte="FMI (BOP, QNEA, ER e External Sector Report 2026), Alfândega da China (GACC), "
                                              "método de Brad Setser (CFR) e FtM",
                series=[linha("Com a conta corrente publicada", AZUL_CLARO, pub, 1, largura=4, traco="pontilhado"),
                        linha("Com a conta corrente ajustada (bens pela alfândega desde 2022)", BRANCO, aj, 1)])


def grafico_hs87_uk():
    """Comércio de veículos e partes (HS 87) entre China e Reino Unido, em 12 meses (US$ bi): a série do Reino Unido
    (HMRC, libras convertidas pela média mensal do FRED) no período inteiro e a da China (Comtrade) onde existe."""
    fx = cf.fred("EXUSUK")                                            # US$ por libra, média do mês
    uk, url = {}, HMRC_OTS
    while url:
        d = baixar(url, json_=True)
        for r in d["value"]:
            uk[(r["FlowTypeId"], "%d-%02d" % (r["MonthId"] // 100, r["MonthId"] % 100))] = r["V"]
        url = d.get("@odata.nextLink")
    conferir({k[0] for k in uk} == {3, 4}, "HMRC: fluxos inesperados %s" % sorted({k[0] for k in uk}))
    s = {}
    for fl, cod in (("x", 3), ("m", 4)):                  # 3 = importação do Reino Unido (exportação da China), 4 = exportação
        mes = {m: v * fx[m] / 1e6 for (c, m), v in uk.items() if c == cod}            # US$ milhões
        conferir(all(v >= 0 for v in mes.values()) and min(mes) <= "2010-01", "HMRC: série curta ou negativa (%s)" % fl)
        s[fl] = {k: v / 1000 for k, v in soma_meses(mes).items() if k >= "2011-01"}
        cn = {"%d-%02d" % (a, i + 1): v for a, vs in HS87_UK[fl].items() for i, v in enumerate(vs) if v is not None}
        s[fl + "cn"] = {k: v / 1000 for k, v in soma_meses(cn).items()}
        # conferência: os dados dos dois lados ficam perto onde há os dois (2021 a 2024: até 6% na exportação chinesa
        # e 9% na importação; de 2016 a 2018 a importação chinesa vinda do Reino Unido fica cerca de 27% acima da
        # exportação que o Reino Unido registra para a China)
        for a in range(2021, 2025):
            k = "%d-12" % a
            conferir(abs(s[fl][k] / s[fl + "cn"][k] - 1) < 0.12, "HS 87: Reino Unido x China longe em %d (%s)" % (a, fl))
    u = max(s["x"])
    conferir(max(s["m"]) == u, "HMRC: exportação e importação terminam em meses diferentes")
    print("  HS 87 China x Reino Unido, 12 meses até %s (HMRC): China -> RU US$ %.1f bi, RU -> China US$ %.1f bi; "
          "dez/24, dados da China: %.1f e %.1f" % (u, s["x"][u], s["m"][u], s["xcn"]["2024-12"], s["mcn"]["2024-12"]))
    return dict(id="china-uk-veiculos-hs87", titulo="Comércio de veículos e partes (HS 87) entre China e Reino Unido",
                subtitulo="Em US$ bilhões, acumulado em 12 meses; linha cheia: dados do Reino Unido; %s: exportação da "
                          "China de US$ %s bi e importação de US$ %s bi" % (cf.rot_mes(u), cf.br(s["x"][u], 1), cf.br(s["m"][u], 1)),
                unidade="usd-bi", buracoMax=1,
                fonte="HMRC (OTS), Alfândega da China (GACC) via ONU (Comtrade), FRED, Brad Setser (CFR) e FtM",
                series=[linha("Exportação da China", VERMELHO, s["x"], 1),
                        linha("Importação da China", AZUL, s["m"], 1),
                        linha("Exportação (dados chineses)", VERMELHO, s["xcn"], 1, largura=3, traco="pontilhado", rotulo=False),
                        linha("Importação (dados chineses)", AZUL, s["mcn"], 1, largura=3, traco="pontilhado", rotulo=False)])


# ---------------------------------------------------------------- Europa: carros da China e saldo em máquinas e veículos

def jstat(d):
    """{(código de cada dimensão, ...): valor} de uma resposta JSON-stat do Eurostat."""
    ids, size = d["id"], d["size"]
    inv = [{v: k for k, v in d["dimension"][i]["category"]["index"].items()} for i in ids]
    vals = d["value"].items() if isinstance(d["value"], dict) else enumerate(d["value"])
    out = {}
    for k, v in vals:
        if v is None:
            continue
        k, chave = int(k), []
        for j in range(len(ids) - 1, -1, -1):
            chave.append(inv[j][k % size[j]])
            k //= size[j]
        out[tuple(reversed(chave))] = v
    return ids, out


def soma_meses(mes, n=12):
    """{"aaaa-mm": soma dos n meses até ali}, só com os n meses seguidos."""
    ks = sorted(mes)
    idx = lambda k: int(k[:4]) * 12 + int(k[5:7])                     # noqa: E731
    return {ks[j]: sum(mes[k] for k in ks[j - n + 1:j + 1]) for j in range(n - 1, len(ks))
            if idx(ks[j]) - idx(ks[j - n + 1]) == n - 1}


# NC 8703 (carros de passeio) pelo motor. Até 2016, a NC não separava híbridos e elétricos: o 87039010 era
# "só motor elétrico" e entra em elétricos; o 870390 de 2017 em diante (outros motores, como o a hidrogênio) é
# pequeno e também fica em elétricos. 870310 (veículos para neve e carrinhos de golfe) fica de fora.
CARROS_NC = {"870321": "gas", "870322": "gas", "870323": "gas", "870324": "gas",
             "870331": "diesel", "870332": "diesel", "870333": "diesel",
             "870340": "hib", "870350": "hib", "870360": "hib", "870370": "hib", "870380": "ev", "870390": "ev"}


def grafico_ue_carros():
    """Carros importados da China pela UE (27), em unidades, por motor: soma de 3 meses anualizada (mil)."""
    lista = baixar(COMEXT + "&time=2020-01", json_=True)["dimension"]["product"]["category"]["index"]
    cods = sorted(c for c in lista if len(c) == 8 and c[:4] == "8703")
    conferir(len(cods) > 30 and "87038010" in cods, "Comext: lista de códigos da NC 8703 incompleta")
    time.sleep(2)
    ids, d = jstat(baixar(COMEXT + "".join("&product=" + c for c in cods) + "&sinceTimePeriod=2015-10", json_=True))
    ip, it = ids.index("product"), ids.index("time")
    mes, fora = {}, {}
    for k, v in d.items():
        g = CARROS_NC.get(k[ip][:6])
        if g:
            mes.setdefault(k[it], dict.fromkeys(("gas", "diesel", "hib", "ev"), 0))[g] += v
        else:
            fora[k[ip]] = fora.get(k[ip], 0) + v
    conferir(all(c.startswith("870310") for c in fora), "Comext: código de carro fora das categorias: %s" % sorted(fora))
    conferir(min(mes) <= "2015-11" and all(v >= 0 for m in mes.values() for v in m.values()), "Comext: série curta ou negativa")
    s = {g: {m: x * 4 / 1000 for m, x in soma_meses({m: v[g] for m, v in mes.items()}, 3).items() if m >= "2016-01"}
         for g in ("gas", "diesel", "hib", "ev")}
    u = max(s["ev"])
    tot = sum(s[g][u] for g in s)
    print("  carros da China na UE (Comext), 3 meses até %s anualizados: %.0f mil (elétricos %.0f, híbridos %.0f, "
          "gasolina %.0f, diesel %.0f); fora: %s" % (u, tot, s["ev"][u], s["hib"][u], s["gas"][u], s["diesel"][u], fora))
    fmt = lambda x: "{:,.0f}".format(x).replace(",", ".")              # noqa: E731
    return dict(id="ue-carros-china", titulo="Importação de carros da China pela União Europeia, por tipo de motor",
                subtitulo="Em milhares de unidades, soma de 3 meses anualizada; %s: %s mil, dos quais %s mil elétricos "
                          "e %s mil híbridos" % (cf.rot_mes(u), fmt(tot), fmt(s["ev"][u]), fmt(s["hib"][u])),
                unidade="mil", barra=1, fonte="Eurostat (Comext, NC 8703, UE 27) e FtM",
                series=[barras("Diesel", CINZA, s["diesel"], 0), barras("Gasolina", LARANJA, s["gas"], 0),
                        barras("Híbridos (inclusive plug-in)", AMARELO, s["hib"], 0), barras("Elétricos", AZUL, s["ev"], 0)])


MESES_EN = {m: i for i, m in enumerate(("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), 1)}


def cbc_ons(direcao):
    """CUCI 7 do Reino Unido com o mundo (W1) e com a China (CN), mensal, £ milhões:
    {("W1" | "CN", "aaaa-mm"): valor}, do arquivo atual (2018 em diante) e do histórico (1997 a 2017) da ONS."""
    pag = baixar(PAG_CBC % direcao).decode("utf-8", "replace")
    links = sorted(set(re.findall(r'/file\?uri=[^"]*/current/[^"]*\.xlsx', pag)))
    conferir(len(links) == 2, "ONS (país por produto, %s): esperava 2 arquivos, achei %d" % (direcao, len(links)))
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    out = {}
    for link in links:
        time.sleep(3)
        z = zipfile.ZipFile(io.BytesIO(baixar(ONS + html.unescape(link))))
        textos = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        aba = next(rels[a.get(rns + "id")] for a in ET.fromstring(z.read("xl/workbook.xml")).iter(ns + "sheet")
                   if a.get("name").startswith("3. Monthly"))
        meses = None
        with z.open("xl/" + aba.lstrip("/").replace("xl/", "")) as f:
            for _, el in ET.iterparse(f):
                if el.tag != ns + "row":
                    continue
                lin = {}
                for c in el.iter(ns + "c"):
                    v = c.find(ns + "v")
                    if v is not None:
                        lin[re.match(r"[A-Z]+", c.get("r")).group(0)] = textos[int(v.text)] if c.get("t") == "s" else v.text
                el.clear()
                if lin.get("A") == "COMMODITY":
                    meses = {col: "%s-%02d" % (t[:4], MESES_EN[t[4:7]]) for col, t in lin.items()
                             if re.match(r"^\d{4}[A-Z]{3}$", t)}
                elif meses and lin.get("A", "").startswith("7 ") and lin.get("B") in ("W1 Whole world", "CN China"):
                    for col, m in meses.items():
                        if num(lin.get(col)) is not None:
                            out[(lin["B"][:2], m)] = num(lin[col])
        conferir(meses, "ONS (país por produto): sem cabeçalho em %s" % link)
    return out


def grafico_cuci7(pib_q):
    """Saldo de máquinas e equipamentos de transporte (CUCI 7) da UE (fora do bloco) e do Reino Unido,
    com o mundo e com a China, em % do PIB (12 meses). Mês ainda sem PIB: usa os últimos 4 trimestres publicados."""
    ids, d = jstat(baixar(ESTAT_CUCI7, json_=True))
    ip, it = ids.index("partner"), ids.index("time")
    ue = {p: {k[it]: v for k, v in d.items() if k[ip] == p} for p in ("EXT_EU27_2020", "CN_X_HK")}
    time.sleep(2)
    ids, d = jstat(baixar(ESTAT_PIB, json_=True))
    pib_ue = soma4({trim(k[ids.index("time")]): v for k, v in d.items()})
    x, m = cbc_ons("exports"), cbc_ons("imports")
    uk = {p: {k[1]: x[k] - m[k] for k in x if k[0] == p and k in m} for p in ("W1", "CN")}
    pib_uk = soma4(pib_q)
    conferir(all(len(v) > 200 for v in list(ue.values()) + list(uk.values())), "CUCI 7: série curta")

    def pct_pib(bal, pib):
        s, out = soma_meses(bal), {}
        for k, v in s.items():
            q = "%s-%02d" % (k[:4], 3 * ((int(k[5:7]) - 1) // 3 + 1))
            p = pib.get(q) or (pib[max(pib)] if q > max(pib) else None)
            if p and k >= "2002-12":
                out[k] = 100 * v / p
        return out
    s = {("ue", "mundo"): pct_pib(ue["EXT_EU27_2020"], pib_ue), ("ue", "china"): pct_pib(ue["CN_X_HK"], pib_ue),
         ("uk", "mundo"): pct_pib(uk["W1"], pib_uk), ("uk", "china"): pct_pib(uk["CN"], pib_uk)}
    # conferência: saldo do Reino Unido com o mundo (ONS, país por produto, sem ajuste) x série EHBW (BP, com ajuste)
    ehbw = baixar(ONS + "/economy/nationalaccounts/balanceofpayments/timeseries/ehbw/mret/data", json_=True)
    anual = {int(a["year"]): float(a["value"]) for a in ehbw["years"]}
    for a in (2019, 2023, 2025):
        cbc = sum(uk["W1"]["%d-%02d" % (a, i)] for i in range(1, 13))
        print("  CUCI 7 do Reino Unido, %d: £ %.0f mi (país por produto) x £ %.0f mi (EHBW)" % (a, cbc, anual[a]))
        conferir(abs(cbc / anual[a] - 1) < 0.05, "CUCI 7: Reino Unido longe da série EHBW em %d" % a)
    uu, uk_u = max(s[("ue", "mundo")]), max(s[("uk", "mundo")])
    print("  CUCI 7 em %% do PIB: UE %s %.2f (China %.2f); Reino Unido %s %.2f (China %.2f)"
          % (uu, s[("ue", "mundo")][uu], s[("ue", "china")][uu], uk_u, s[("uk", "mundo")][uk_u], s[("uk", "china")][uk_u]))
    var = [dict(rot=rot, unidade="pct1",
                series=[linha("União Europeia", AZUL, s[("ue", p)], 2), linha("Reino Unido", VERMELHO, s[("uk", p)], 2)])
           for rot, p in (("com o mundo", "mundo"), ("com a China", "china"))]
    return dict(id="ue-uk-saldo-cuci7",
                titulo="Saldo comercial de máquinas e equipamentos de transporte da União Europeia e do Reino Unido",
                subtitulo="Em %% do PIB, acumulado em 12 meses; CUCI 7; UE: só comércio com países de fora do bloco; %s: UE %s, "
                          "Reino Unido %s" % (cf.rot_mes(min(uu, uk_u)), pct(s[("ue", "mundo")][min(uu, uk_u)]),
                                              pct(s[("uk", "mundo")][min(uu, uk_u)])),
                fonte="Eurostat (comércio por CUCI e contas nacionais), ONS (comércio por país e produto e PIB) e FtM",
                variantes=var)


# ---------------------------------------------------------------- IDE da China

FONTE_IDE = "MOFCOM, NBS e SAFE (Statistical Bulletin of China's Outward FDI, edições 2017 e 2024) e FtM"


def graficos_ide():
    bi = lambda x: x / 1e5                                             # noqa: E731  (万美元 -> US$ bi)
    n = len(IDE_ANOS)
    for d in (IDE_FLUXO, IDE_ESTOQUE):
        conferir(all(len(v) == n for v in d.values()), "IDE: série com tamanho errado")
    # UE sem o Reino Unido em toda a série
    ue = {k: [t - (u if a <= 2019 else 0) for a, t, u in zip(IDE_ANOS, d["ue_bol"], d["uk"])]
          for k, d in (("fluxo", IDE_FLUXO), ("estoque", IDE_ESTOQUE))}
    i24 = IDE_ANOS.index(2024)
    conferir(abs(sum(e for _, e in IDE_UE_2024.values()) - ue["estoque"][i24]) <= 5, "IDE: países da UE != total (estoque)")
    conferir(abs(sum(f for f, _ in IDE_UE_2024.values()) - ue["fluxo"][i24]) <= 5, "IDE: países da UE != total (fluxo)")
    for j, (k, tot) in enumerate((("ue", ue), ("eua", {"fluxo": IDE_FLUXO["eua"], "estoque": IDE_ESTOQUE["eua"]}))):
        for m, nome in enumerate(("fluxo", "estoque")):
            s = sum(v[j][m] for v in IDE_SETORES_2024.values() if v[j])
            conferir(abs(s - tot[nome][i24]) <= 5, "IDE: setores (%s, %s) != total: %d x %d" % (k, nome, s, tot[nome][i24]))
    cats = [str(a) for a in IDE_ANOS]
    variantes = []
    for rot, d, u in (("fluxo no ano", IDE_FLUXO, ue["fluxo"]), ("estoque no fim do ano", IDE_ESTOQUE, ue["estoque"])):
        ser = lambda nome, cor, vals: cat_barras(nome, cor, {a: bi(v) for a, v in zip(IDE_ANOS, vals)}, IDE_ANOS)  # noqa: E731
        variantes.append(dict(rot=rot, unidade="usd-bi", categorias=cats,
                              series=[ser("União Europeia", VERMELHO, u), ser("Reino Unido", VERDE, d["uk"]),
                                      ser("EUA", AZUL, d["eua"])]))
    e = {"ue": bi(ue["estoque"][i24]), "uk": bi(IDE_ESTOQUE["uk"][i24]), "eua": bi(IDE_ESTOQUE["eua"][i24])}
    tot = bi(IDE_TOTAL_2024)
    print("  IDE da China, estoque 2024: UE US$ %.1f bi, RU %.1f, EUA %.1f; %.1f%% do total de US$ %.0f bi"
          % (e["ue"], e["uk"], e["eua"], 100 * sum(e.values()) / tot, tot))
    g_dest = dict(id="china-ied-destinos", titulo="Investimento direto da China na União Europeia, no Reino Unido e nos EUA",
                  subtitulo="Anual, desde %d, em US$ bilhões; UE sem o Reino Unido em toda a série" % IDE_ANOS[0],
                  barra=0.8, agrupadas=True, fonte=FONTE_IDE, variantes=variantes)

    # por país, 2024
    paises = [(p, f, s, VERMELHO) for p, (f, s) in IDE_UE_2024.items()]
    paises += [("Reino Unido", IDE_FLUXO["uk"][i24], IDE_ESTOQUE["uk"][i24], VERDE),
               ("EUA", IDE_FLUXO["eua"][i24], IDE_ESTOQUE["eua"][i24], AZUL)]
    rank = []
    for rot, m, corte in (("estoque no fim de 2024", 2, 50000), ("fluxo em 2024", 1, 10000)):
        ordem = sorted(paises, key=lambda x: -x[m])
        grandes = [x for x in ordem if x[3] != VERMELHO or abs(x[m]) >= corte]     # UE: só acima de US$ 0,5 / 0,1 bi
        resto = [x for x in ordem if x not in grandes]
        itens = [["União Europeia (total)", round(bi(ue[{2: "estoque", 1: "fluxo"}[m]][i24]), 1) + 0.0, BRANCO, True]]
        itens += [[x[0], round(bi(x[m]), 1) + 0.0, x[3]] for x in grandes]
        itens.append(["Demais %d da UE" % len(resto), round(bi(sum(x[m] for x in resto)), 1) + 0.0, CINZA])
        rank.append(dict(rot=rot, unidade="usd-bi", sinal=m == 1, itens=itens))      # "+" só no fluxo
    g_pais = dict(id="china-ied-paises", tipo="ranking",
                  titulo="Investimento direto da China por país de destino: União Europeia, Reino Unido e EUA",
                  subtitulo="2024, em US$ bilhões; em vermelho, países da UE", fonte=FONTE_IDE, variantes=rank)

    # por setor, 2024
    setv = []
    for rot, j, m in (("UE, estoque", 0, 1), ("EUA, estoque", 1, 1), ("UE, fluxo", 0, 0), ("EUA, fluxo", 1, 0)):
        vals = {s: v[j][m] for s, v in IDE_SETORES_2024.items() if v[j]}
        ordem = sorted(vals, key=lambda s: (s == "Outros", -vals[s]))
        itens = [["Total", round(bi(sum(vals.values())), 1) + 0.0, BRANCO, True]]
        # setor que arredonda a US$ 0,0 bi sai (só poluía com rótulos "US$ 0,0 bi")
        itens += [[s, round(bi(vals[s]), 1) + 0.0, AZUL if vals[s] >= 0 else VERMELHO] for s in ordem if round(bi(vals[s]), 1)]
        setv.append(dict(rot=rot, unidade="usd-bi", sinal=m == 0, itens=itens))
    g_set = dict(id="china-ied-setores", tipo="ranking",
                 titulo="Investimento direto da China na União Europeia e nos EUA por setor",
                 subtitulo="2024, em US$ bilhões; o boletim chinês não abre o Reino Unido por setor",
                 fonte=FONTE_IDE, variantes=setv)
    return [g_dest, g_pais, g_set]


# ---------------------------------------------------------------- China: BP e PII do SAFE

SAFE = "https://www.safe.gov.cn"
SAFE_BP = SAFE + "/en/2019/0329/1496.html"         # BP trimestral (BPM6), 1998 em diante
SAFE_PII = SAFE + "/en/2018/0928/1459.html"        # PII trimestral, 2011 em diante
# código no começo do rótulo ("1.A.a Goods", "2.2.1.4.2.7 Special...", "3.Net errors..."): partes numéricas ou
# de uma letra, seguidas de espaço (inclusive \xa0) ou do começo de uma palavra
CODIGO = re.compile(r"^(\d+(?:\.(?:\d+|[A-Za-z]))*)\.?(?=\s|[A-Z][a-z])")


def safe_xlsx(pagina, aba, secoes=False):
    """{código: {"aaaa-mm": US$ bi}} de uma planilha do SAFE (fica a primeira linha de cada código).
    secoes=True (PII): os códigos se repetem em ativos e passivos e ganham o prefixo "A:" ou "L:";
    as linhas de total viram "ativo", "passivo" e "pii"."""
    t = baixar(pagina).decode("utf-8", "replace")
    links = re.findall(r'href="(/en/file/[^"]+\.xlsx)"', t)
    conferir(links, "SAFE: sem .xlsx em %s" % pagina)
    d = xlsx(baixar(SAFE + links[0]), aba)
    unid = " ".join(str(v.get("A", "")) for r, v in d.items() if r <= 5)
    conferir("100 million of US dollars" in unid, "SAFE: unidade inesperada em %s (%r)" % (aba, unid))
    cab = next(r for r in sorted(d) if str(d[r].get("A", "")).strip() == "Item")
    cols = {}
    for c, v in d[cab].items():
        v = str(v).strip()
        if c == "A":
            continue
        m = re.fullmatch(r"(\d{4})Q([1-4])", v)
        if m:
            cols[c] = "%s-%02d" % (m.group(1), 3 * int(m.group(2)))
            continue
        if re.fullmatch(r"\d{5}", v):                                  # data do Excel
            dt = datetime.date(1899, 12, 30) + datetime.timedelta(days=int(v))
        else:
            m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", v)
            conferir(m, "SAFE: cabeçalho ilegível %r" % v)
            # vem como dd/mm/aaaa, dd-mm-aaaa e até mm-dd-aaaa; no fim do trimestre o dia (30 ou 31) é o maior
            x, y = int(m.group(1)), int(m.group(2))
            dt = datetime.date(int(m.group(3)), min(x, y), max(x, y))
        conferir(dt.month in (3, 6, 9, 12), "SAFE: data fora do fim de trimestre: %s" % dt)
        cols[c] = "%d-%02d" % (dt.year, dt.month)
    q = sorted(cols.values())
    conferir(len(set(q)) == len(q) and len(soma4({k: 0 for k in q})) == len(q) - 3, "SAFE: trimestres faltando em %s" % aba)
    out, sec = {}, ""
    for r in sorted(d):
        if r <= cab:
            continue
        rot = str(d[r].get("A", "")).replace("\xa0", " ").strip()
        if secoes and rot in ("Assets", "Liabilities", "Net International Investment Position"):
            chave = {"Assets": "ativo", "Liabilities": "passivo"}.get(rot, "pii")
            sec = {"Assets": "A:", "Liabilities": "L:"}.get(rot, sec)
        else:
            m = CODIGO.match(rot)
            if not m:
                continue
            chave = sec + m.group(1)
        if chave in out:
            continue
        out[chave] = {k: num(d[r].get(c)) / 10 for c, k in cols.items() if num(d[r].get(c)) is not None}
    return out


def fx_trimestre():
    """Yuans por dólar, média do trimestre (FRED, EXCHUS): {"aaaa-mm" do fim do trimestre: x}."""
    m = cf.fred("EXCHUS")
    out = {}
    for k in m:
        q = "%s-%02d" % (k[:4], 3 * ((int(k[5:7]) - 1) // 3 + 1))
        out.setdefault(q, []).append(m[k])
    return {q: sum(v) / 3 for q, v in out.items() if len(v) == 3}


def graficos_bp_china():
    bp = safe_xlsx(SAFE_BP, "quarterly(USD)")
    oi_a = ["2.2.1.4.1.%d" % i for i in range(1, 7)]
    oi_p = ["2.2.1.4.2.%d" % i for i in range(1, 8)]
    precisa = ["1", "1.A.a", "1.A.b", "1.B", "1.C", "2.1", "2.2.1", "2.2.2", "3", "2.2.1.1", "2.2.1.1.1", "2.2.1.1.2",
               "2.2.1.2", "2.2.1.2.1", "2.2.1.2.2", "2.2.1.3", "2.2.1.4", "2.2.1.4.1", "2.2.1.4.2"] + oi_a + oi_p
    falta = [c for c in precisa if c not in bp]
    conferir(not falta, "SAFE (BP): faltam as linhas %s" % falta)
    trims = sorted(bp["1"])
    conferir(all(set(bp[c]) == set(trims) for c in precisa), "SAFE (BP): linhas com trimestres diferentes")
    v = lambda c, q: bp[c][q]                                         # noqa: E731
    pior = 0
    for q in trims:
        for tot, partes in (("1", ["1.A.a", "1.A.b", "1.B", "1.C"]), ("2.2.1", ["2.2.1.1", "2.2.1.2", "2.2.1.3", "2.2.1.4"]),
                            ("2.2.1.1", ["2.2.1.1.1", "2.2.1.1.2"]), ("2.2.1.2", ["2.2.1.2.1", "2.2.1.2.2"]),
                            ("2.2.1.4", ["2.2.1.4.1", "2.2.1.4.2"]), ("2.2.1.4.1", oi_a), ("2.2.1.4.2", oi_p)):
            pior = max(pior, abs(v(tot, q) - sum(v(c, q) for c in partes)))
        fecha = sum(v(c, q) for c in ("1", "2.1", "2.2.1", "2.2.2", "3"))
        conferir(abs(fecha) < 0.05, "SAFE (BP) não fecha em %s: US$ %.2f bi" % (q, fecha))
    conferir(pior < 0.05, "SAFE (BP): componentes não somam o total (US$ %.3f bi)" % pior)
    q4 = {c: soma4(d) for c, d in bp.items() if c in precisa}
    u, ini = max(q4["1"]), min(q4["1"])
    fx = fx_trimestre()
    print("BP da China (SAFE): %s a %s; identidades fecham (maior resto US$ %.3f bi); 4 tri até %s: CC US$ %.0f bi, "
          "financeira US$ %.0f bi, reservas US$ %.0f bi, erros US$ %.0f bi; yuan %.4f"
          % (trims[0], trims[-1], pior, u, q4["1"][u], q4["2.2.1"][u], q4["2.2.2"][u], q4["3"][u], fx.get(u, float("nan"))))
    fonte = "SAFE (Balance of Payments, trimestral, BPM6) e FtM"
    sub = "Acumulado em 4 trimestres, em US$ bilhões, desde %d" % int(ini[:4])
    # cores dos gráficos de BP do usuário: financeira em verde, reservas só com a borda laranja
    contas = [("1", "Conta corrente", AZUL), ("2.1", "Conta capital", AMARELO), ("2.2.1", "Conta financeira", VERDE),
              ("2.2.2", "Reservas internacionais", LARANJA), ("3", "Erros e omissões", VERMELHO)]
    yuan = {q: x for q, x in fx.items() if ini <= q <= u}
    conferir(u in yuan, "EXCHUS: falta o yuan de %s" % u)
    g_bp = dict(id="china-bp", titulo="Balanço de pagamentos da China e câmbio",
                subtitulo="%s; yuans por dólar no eixo da direita; %s: conta corrente de %s"
                          % (sub, rot_tri(u), usd(q4["1"][u])),
                unidade="usd-bi", unidade2="cny", barra=3, buracoMax=3, fonte=fonte + "; câmbio: FRED (EXCHUS)",
                series=[barras(n, c, q4[k], 1, rotulo=k in ("1", "2.2.1", "2.2.2"), contorno=k == "2.2.2")
                        for k, n, c in contas]
                + [linha("Yuans por dólar, média do trimestre (dir.)", BRANCO, yuan, 2, largura=3, dir=True, unidade="cny")])
    saldo = {q: -x for q, x in q4["2.2.2"].items()}
    g_saldo = dict(id="china-bp-saldo", titulo="Saldo do balanço de pagamentos da China",
                   subtitulo="%s; saldo = variação das reservas com o sinal trocado; %s: %s"
                             % (sub, rot_tri(u), usd(saldo[u])),
                   unidade="usd-bi", barra=3, buracoMax=3, fonte=fonte,
                   series=[barras("Superávit", AZUL, {q: x for q, x in saldo.items() if x >= 0}, 1, rotulo=False),
                           barras("Déficit", VERMELHO, {q: x for q, x in saldo.items() if x < 0}, 1, rotulo=False)])
    comp = [("1.A.a", "Balança comercial (bens)", AZUL), ("1.A.b", "Serviços", VERMELHO),
            ("1.B", "Renda primária", VERDE), ("1.C", "Renda secundária", AZUL_ESCURO)]
    g_cc = dict(id="china-cc-componentes", titulo="Conta corrente da China por componente",
                subtitulo="%s; %s: bens %s, serviços %s, renda primária %s"
                          % (sub, rot_tri(u), usd(q4["1.A.a"][u]), usd(q4["1.A.b"][u]), usd(q4["1.B"][u])),
                unidade="usd-bi", barra=3, buracoMax=3, fonte=fonte,
                series=[barras(n, c, q4[k], 1) for k, n, c in comp] + [linha("Saldo em conta corrente", BRANCO, q4["1"], 1)])
    soma = lambda *cs: {q: sum(q4[c][q] for c in cs) for q in q4["1"]}             # noqa: E731
    fa = [("IED no exterior", AZUL, q4["2.2.1.1.1"]), ("IED no país", VERMELHO, q4["2.2.1.1.2"]),
          ("Carteira no exterior", VERDE, q4["2.2.1.2.1"]), ("Carteira no país", AZUL_ESCURO, q4["2.2.1.2.2"]),
          ("Outros investimentos e derivativos", AQUA, soma("2.2.1.4", "2.2.1.3"))]
    g_fa = dict(id="china-conta-financeira", titulo="Conta financeira da China por componente",
                subtitulo="%s, sem as reservas; positivo = entrada de capital; %s: saldo de %s"
                          % (sub, rot_tri(u), usd(q4["2.2.1"][u])),
                unidade="usd-bi", barra=3, buracoMax=3, fonte=fonte,
                series=[barras(n, c, d, 1) for n, c, d in fa] + [linha("Saldo da conta financeira", BRANCO, q4["2.2.1"], 1)])
    oi = [("Outras participações", AZUL, soma("2.2.1.4.1.1", "2.2.1.4.2.1")),
          ("Moeda e depósitos", VERMELHO, soma("2.2.1.4.1.2", "2.2.1.4.2.2")),
          ("Empréstimos", VERDE, soma("2.2.1.4.1.3", "2.2.1.4.2.3")),
          ("Seguros e previdência", ROXO, soma("2.2.1.4.1.4", "2.2.1.4.2.4")),
          ("Créditos comerciais", AQUA, soma("2.2.1.4.1.5", "2.2.1.4.2.5")),
          ("Outras contas (inclui DES)", AMARELO, soma("2.2.1.4.1.6", "2.2.1.4.2.6", "2.2.1.4.2.7")),
          ("Derivativos", AZUL_ESCURO, q4["2.2.1.3"])]
    tot_oi = soma("2.2.1.4", "2.2.1.3")
    for q in tot_oi:
        conferir(abs(sum(d[q] for _, _, d in oi) - tot_oi[q]) < 0.2, "outros investimentos: instrumentos != total em %s" % q)
    vazias = [n for n, _, d in oi if max(abs(x) for x in d.values()) < 0.5]
    print("  outros investimentos da China, 4 tri até %s: US$ %.0f bi (%s); sem dados (ficam de fora): %s"
          % (u, tot_oi[u], ", ".join("%s %.0f" % (n.split(" ")[0], d[u]) for n, _, d in oi), vazias))
    g_oi = dict(id="china-outros-investimentos", titulo="Outros investimentos e derivativos da China por instrumento",
                subtitulo="%s; ativos e passivos somados; positivo = entrada de capital; %s: %s"
                          % (sub, rot_tri(u), usd(tot_oi[u])),
                unidade="usd-bi", barra=3, buracoMax=3, fonte=fonte,
                series=[barras(n, c, d, 1) for n, c, d in oi if n not in vazias]
                + [linha("Outros investimentos e derivativos", BRANCO, tot_oi, 1)])

    # posição internacional de investimento (estoques no fim do trimestre)
    p = safe_xlsx(SAFE_PII, "Quarterly(USD)", secoes=True)
    pa, pp = ["A:%d" % i for i in range(1, 6)], ["L:%d" % i for i in range(1, 5)]
    falta = [c for c in ["ativo", "passivo", "pii"] + pa + pp if c not in p]
    conferir(not falta, "SAFE (PII): faltam as linhas %s" % falta)
    qs = sorted(p["pii"])
    for q in qs:
        e = (abs(p["ativo"][q] - sum(p[c][q] for c in pa)), abs(p["passivo"][q] - sum(p[c][q] for c in pp)),
             abs(p["ativo"][q] - p["passivo"][q] - p["pii"][q]))
        conferir(max(e) < 0.2, "SAFE (PII) não fecha em %s: %s" % (q, e))
    up = qs[-1]
    tri = lambda d, s=1: {q: s * x / 1000 for q, x in d.items()}                 # noqa: E731
    sp = lambda *cs: {q: sum(p[c][q] for c in cs) for q in qs}                   # noqa: E731
    print("PII da China (SAFE): %s a %s; %s: ativos US$ %.2f tri, passivos US$ %.2f tri, líquida US$ %.2f tri, "
          "reservas US$ %.2f tri" % (qs[0], up, up, p["ativo"][up] / 1000, p["passivo"][up] / 1000, p["pii"][up] / 1000,
                                    p["A:5"][up] / 1000))
    # cores dos gráficos de BP do usuário; reservas só com a borda laranja
    pii = [("IED no exterior", AZUL, tri(p["A:1"])), ("Carteira no exterior", AZUL_ESCURO, tri(p["A:2"])),
           ("Outros e derivativos no exterior", AQUA, tri(sp("A:3", "A:4"))),
           ("Reservas internacionais", LARANJA, tri(p["A:5"])),
           ("IED no país", VERMELHO, tri(p["L:1"], -1)), ("Carteira no país", VERDE, tri(p["L:2"], -1)),
           ("Outros e derivativos no país", ROXO, tri(sp("L:3", "L:4"), -1))]
    g_pii = dict(id="china-pii", titulo="Posição internacional de investimento da China",
                 subtitulo="Estoque no fim do trimestre, em US$ trilhões, desde %d; passivos com sinal negativo; %s: "
                           "posição líquida de US$ %s tri" % (int(qs[0][:4]), rot_tri(up), cf.br(p["pii"][up] / 1000, 2)),
                 unidade="usd-tri", barra=3, buracoMax=3, fonte="SAFE (International Investment Position, trimestral) e FtM",
                 series=[barras(n, c, d, 2, contorno=n == "Reservas internacionais") for n, c, d in pii]
                 + [linha("Posição líquida", BRANCO, tri(p["pii"]), 2)])
    return [g_bp, g_saldo, g_cc, g_fa, g_oi, g_pii], bp["1"]


# ---------------------------------------------------------------- China: superávit em % do PIB do resto do mundo (Setser)

WEO_MUNDO = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.RES/WEO/+/G001+CHN.NGDPD.A?attributes=dsd&measures=all"
GACC_ANO = "http://english.customs.gov.cn/statics/report/monthly%d.html"
# ONU (Comtrade, dados da alfândega da China), baixados uma vez (a prévia pública limita as consultas): CUCI rev. 3
# até 2006 e rev. 4 desde 2007 (as duas dão o mesmo saldo das seções 5 a 8 em 2007). A alfândega só abre o ouro
# (SH 7108) desde 2015; antes, o ouro entra na seção 9 da CUCI (que salta de US$ 3 bi em 2009 para US$ 105 bi em 2013)
COMTRADE_CN = {   # ano: (importação de ouro SH 7108, importação da seção 9, exportação e importação das seções 5 a 8), US$ bi
    2000: (None, 1.72, 223.23, 176.63), 2001: (None, 1.68, 239.18, 196.13), 2002: (None, 1.56, 296.41, 244.34),
    2003: (None, 1.28, 402.46, 338.71), 2004: (None, 1.53, 551.66, 442.43), 2005: (None, 2.01, 711.31, 510.23),
    2006: (None, 2.03, 913.70, 602.30), 2007: (None, 2.46, 1155.44, 710.41), 2008: (None, 4.41, 1351.03, 765.76),
    2009: (None, 3.31, 1136.92, 713.05), 2010: (None, 18.44, 1494.61, 943.90), 2011: (None, 49.51, 1795.50, 1089.67),
    2012: (None, 68.77, 1946.80, 1114.65), 2013: (None, 104.74, 2100.01, 1187.17), 2014: (None, 82.76, 2227.33, 1229.53),
    2015: (78.98, 86.12, 2167.16, 1121.39), 2016: (63.98, 76.90, 1986.69, 1069.97), 2017: (51.39, 66.08, 2139.88, 1198.08),
    2018: (62.27, 75.61, 2345.86, 1358.42), 2019: (43.92, 58.83, 2347.46, 1289.63), 2020: (11.41, 22.32, 2445.73, 1356.71),
    2021: (47.28, 60.41, 3135.97, 1644.03), 2022: (76.65, 84.43, 3374.79, 1541.89), 2023: (91.92, 102.81, 3142.39, 1368.45),
    2024: (102.71, 111.99, 3306.53, 1411.69), 2025: (102.24, 110.79, 3473.22, 1455.25),
}


def weo_mundo():
    """{ano: PIB do mundo sem a China, US$ bi} do WEO."""
    d = baixar(WEO_MUNDO, json_=True)
    st = d["data"]["structures"][0]
    cs = [v["id"] for v in st["dimensions"]["series"][0]["values"]]
    tempo = [v["value"] for v in st["dimensions"]["observation"][0]["values"]]
    s = {}
    for k, x in d["data"]["dataSets"][0]["series"].items():
        s[cs[int(k.split(":")[0])]] = {int(tempo[int(j)]): float(v[0]) / 1e9 for j, v in x["observations"].items()
                                       if v[0] not in (None, "")}
    conferir(set(s) == {"G001", "CHN"}, "WEO: falta o mundo ou a China")
    return {a: s["G001"][a] - s["CHN"][a] for a in s["G001"] if a in s["CHN"]}


def gacc_cuci(url):
    """((ano, mês), {seção: (exportação, importação) acumuladas no ano, US$ bi}) da tabela 3 da alfândega (CUCI rev. 3)."""
    t = pagina(url).decode("utf-8", "replace")
    tit = re.search(r"Section and Division,\s*(\d+)\.(\d{4})", t)
    conferir(tit, "GACC: título da tabela 3 em %s" % url)
    out = {}
    for tr in re.findall(r"<tr.*?</tr>", t, re.S | re.I):
        cel = [html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
               for c in re.findall(r"<td.*?</td>", tr, re.S | re.I)]
        m = re.match(r"^([5-9])\s+[A-Z]", cel[0]) if cel else None
        if not m or m.group(1) in out:
            continue
        v = [num(x.replace(",", "")) for x in cel[1:5]]
        conferir(None not in v, "GACC (tabela 3): número ilegível na seção %s" % m.group(1))
        x, mm = (v[0], v[1]) if tit.group(1) == "1" and len(cel) < 6 else (v[1], v[3])
        out[m.group(1)] = (x / 1e6, mm / 1e6)
    conferir(len(out) == 5, "GACC (tabela 3): faltam seções em %s" % url)
    return (int(tit.group(2)), int(tit.group(1))), out


def gacc_cuci_meses(indice):
    """{mês: url} da tabela 3 numa página de índice da alfândega."""
    t = pagina(indice).decode("utf-8", "replace")
    lin = re.search(r"Section and Division.*?</tr>", t, re.S)
    conferir(lin, "GACC: linha da tabela 3 no índice %s" % indice)
    return {i + 1: u for i, (u, _) in enumerate(re.findall(r'href="?(http[^" >]+)"?\s*>\s*(\w+)\.', lin.group(0)))}


def grafico_superavit_mundo(saldo_aduana, cc_q):
    """Superávit da China em % do PIB do resto do mundo (como Brad Setser): conta corrente do SAFE, saldo de bens da
    alfândega sem a importação de ouro e saldo das manufaturas (CUCI 5 a 8, que não têm ouro)."""
    # ouro onde a alfândega não o abre: seção 9 x participação do ouro na seção 9 no ano mais próximo com o dado
    com_ouro = sorted(a for a, v in COMTRADE_CN.items() if v[0] is not None)
    fatia = lambda a: COMTRADE_CN[a][0] / COMTRADE_CN[a][1]                    # noqa: E731
    perto = lambda a: min(com_ouro, key=lambda b: (abs(b - a), b))           # noqa: E731
    ouro = {a: v[0] if v[0] is not None else v[1] * fatia(perto(a)) for a, v in COMTRADE_CN.items()}
    manuf = {a: v[2] - v[3] for a, v in COMTRADE_CN.items()}
    # último ano: tabela 3 da alfândega, 12 meses até o último mês (acumulado do ano + ano anterior - mesmo período)
    meses = gacc_cuci_meses(GACC)
    (a, m), atual = gacc_cuci(meses[max(meses)])
    ant = gacc_cuci_meses(GACC_ANO % (a - 1))
    (_, _), dez = gacc_cuci(ant[12])
    (_, _), mesmo = gacc_cuci(ant[m]) if m != 12 else ((0, 0), {k: (0.0, 0.0) for k in dez})
    doze = {k: tuple(atual[k][i] + dez[k][i] - mesmo[k][i] for i in (0, 1)) for k in atual}
    # conferência: o ano anterior inteiro da alfândega bate com a ONU?
    if a - 1 in COMTRADE_CN:
        mx, mm = sum(dez[k][0] for k in "5678"), sum(dez[k][1] for k in "5678")
        c = COMTRADE_CN[a - 1]
        dif = max(abs(mx / c[2] - 1), abs(mm / c[3] - 1), abs(dez["9"][1] / c[1] - 1))
        print("  alfândega (tabela 3) x ONU, %d: maior diferença %.2f%%" % (a - 1, 100 * dif))
        conferir(dif < 0.03, "tabela 3 da alfândega longe da ONU em %d" % (a - 1))
    fim = "%d-%02d" % (a, m)
    conferir(fim <= max(saldo_aduana), "alfândega: saldo total termina antes da tabela 3")
    anos = list(range(2000, a))
    conferir(all(x in COMTRADE_CN for x in anos), "COMTRADE_CN: falta ano")
    ult12 = ["%d-%02d" % (a - (1 if i > m else 0), i) for i in range(1, 13)]
    bens = {x: sum(saldo_aduana["%d-%02d" % (x, i)] for i in range(1, 13)) + ouro[x] for x in anos}
    ouro_u = doze["9"][1] * fatia(perto(a))
    bens_u = sum(saldo_aduana[k] for k in ult12) + ouro_u
    manuf_u = sum(doze[k][0] - doze[k][1] for k in "5678")
    # conta corrente: soma dos 4 trimestres de cada ano; último ponto, os 4 trimestres até o último publicado
    cc = {x: sum(cc_q["%d-%02d" % (x, t)] for t in (3, 6, 9, 12)) for x in anos}
    q4 = soma4(cc_q)
    uq = max(q4)
    conferir(uq[:4] == str(a), "SAFE: conta corrente não chega a %d" % a)
    pib = weo_mundo()
    peso = lambda k: pib[int(k[:4]) - 1] * (12 - int(k[5:])) / 12 + pib[int(k[:4])] * int(k[5:]) / 12   # noqa: E731
    p = lambda d, u, pu: [[str(i), round(100 * d[x] / pib[x], 2)] for i, x in enumerate(anos)] + [[str(len(anos)), round(100 * u / pu, 2)]]  # noqa: E731
    s_cc, s_bens, s_man = p(cc, q4[uq], peso(uq)), p(bens, bens_u, peso(fim)), p(manuf, manuf_u, peso(fim))
    print("Superávit da China em %% do PIB do mundo sem a China: 2008 CC %.2f; 2015 bens %.2f; último (%s/%s): "
          "CC %.2f, bens sem ouro %.2f (ouro estimado US$ %.0f bi), manufaturas %.2f"
          % (s_cc[8][1], s_bens[15][1], fim, uq, s_cc[-1][1], s_bens[-1][1], ouro_u, s_man[-1][1]))
    conferir(0 < s_man[-1][1] < 5 and 0 < s_bens[-1][1] < 4, "superávit da China fora do esperado")
    cats = [str(x) for x in anos] + [str(a)]
    longas = [str(x) for x in anos] + ["12 meses até %s (conta corrente: 4 trimestres até %s)" % (cf.rot_mes(fim), rot_tri(uq))]
    fonte = ("SAFE (BP), Alfândega da China (GACC, boletim mensal, tabela 3) e ONU (Comtrade), FMI (WEO), "
             "Brad Setser (CFR) e FtM")
    return dict(id="china-superavit-pib-mundo", titulo="Superávit da China em % do PIB do resto do mundo",
                subtitulo="Por ano, desde 2000; PIB mundial sem a China; %s: 12 meses até %s" % (a, cf.rot_mes(fim)),
                unidade="%", categorias=cats, categoriasLongas=longas, fonte=fonte,
                nota="Bens: saldo da alfândega sem a importação de ouro (SH 7108; antes de 2015 e em %d, a alfândega não "
                     "abre o ouro, e ele sai da seção 9 da CUCI pela participação do ouro nela no ano mais próximo). "
                     "Manufaturas: seções 5 a 8 da CUCI, que não incluem o ouro. Fonte: %s." % (a, fonte),
                series=[dict(nome="Manufaturas, sem ouro", cor=AZUL, dados=s_man, largura=4, rotulo=True),
                        dict(nome="Bens pela alfândega, sem ouro", cor=VERMELHO, dados=s_bens, largura=5, rotulo=True),
                        dict(nome="Conta corrente publicada", cor=BRANCO, dados=s_cc, largura=3, traco="pontilhado",
                             rotulo=True)])


# ---------------------------------------------------------------- China: comércio por país (alfândega)

# nomes da tabela 2 da alfândega (depois de normalizar) em português; um país que entrar num ranking
# sem nome aqui para o script
NOMES_PT = {
    "Hong Kong, China": "Hong Kong", "United States": "EUA", "Taiwan, China": "Taiwan", "India": "Índia",
    "Viet Nam": "Vietnã", "Netherlands": "Países Baixos", "Mexico": "México", "United Kingdom": "Reino Unido",
    "Australia": "Austrália", "Thailand": "Tailândia", "Singapore": "Singapura", "Brazil": "Brasil",
    "Republic of Korea": "Coreia do Sul", "Poland": "Polônia", "Philippines": "Filipinas",
    "United Arab Emirates": "Emirados Árabes", "Spain": "Espanha", "Turkiye": "Turquia", "Switzerland": "Suíça",
    "Belgium": "Bélgica", "Italy": "Itália", "Germany": "Alemanha", "Nigeria": "Nigéria", "Oman": "Omã",
    "Russia": "Rússia", "Bangladesh": "Bangladesh", "Pakistan": "Paquistão", "Liberia": "Libéria", "Egypt": "Egito",
    "Peru": "Peru", "Malaysia": "Malásia", "Japan": "Japão", "Iraq": "Iraque", "Indonesia": "Indonésia",
    "Qatar": "Catar", "Chile": "Chile", "Mongolia": "Mongólia", "Canada": "Canadá", "South Africa": "África do Sul",
    "France": "França", "Saudi Arabia": "Arábia Saudita", "Angola": "Angola", "Kazakhstan": "Cazaquistão",
    "Kyrgyzstan": "Quirguistão", "Argentina": "Argentina", "Colombia": "Colômbia", "Israel": "Israel",
    "Iran": "Irã", "Kuwait": "Kuwait", "Cambodia": "Camboja", "Myanmar": "Mianmar", "Lao": "Laos",
    "Sweden": "Suécia", "Ireland": "Irlanda", "Austria": "Áustria", "Denmark": "Dinamarca", "Finland": "Finlândia",
    "Norway": "Noruega", "Czechia(Czech Republic)": "Tchéquia", "Hungary": "Hungria", "Romania": "Romênia",
    "Greece": "Grécia", "Portugal": "Portugal", "Slovenia": "Eslovênia", "Ukraine": "Ucrânia",
    "New Zealand": "Nova Zelândia", "Panama": "Panamá", "Ecuador": "Equador", "Venezuela": "Venezuela",
    "Marshall Islands": "Ilhas Marshall", "Algeria": "Argélia", "Morocco": "Marrocos", "Kenya": "Quênia",
    "Ghana": "Gana", "Tanzania": "Tanzânia", "Democratic Republic of Congo": "Rep. Dem. do Congo",
    "Congo": "Congo", "Guinea": "Guiné", "Zambia": "Zâmbia", "Ethiopia": "Etiópia", "Uzbekistan": "Uzbequistão",
    "Turkmenistan": "Turcomenistão", "Sri Lanka": "Sri Lanka", "Nepal": "Nepal", "Jordan": "Jordânia",
    "Uruguay": "Uruguai", "Paraguay": "Paraguai", "Bolivia": "Bolívia", "Guatemala": "Guatemala",
    "Dominican Republic": "República Dominicana", "Puerto Rico": "Porto Rico", "Gabon": "Gabão",
    "Libya": "Líbia", "Mozambique": "Moçambique", "Tajikistan": "Tadjiquistão", "Azerbaijan": "Azerbaijão",
    "Georgia": "Geórgia", "Belarus": "Belarus", "Slovakia": "Eslováquia", "Lithuania": "Lituânia",
    "Luxembourg": "Luxemburgo", "Brunei": "Brunei", "Macao, China": "Macau",
    "Democratic People's Republic of Korea": "Coreia do Norte", "Cote d'Ivoire": "Costa do Marfim",
    "Senegal": "Senegal", "Cameroon": "Camarões", "Sudan": "Sudão", "South Sudan": "Sudão do Sul",
    "Bahrain": "Bahrein", "Yemen": "Iêmen", "Syria": "Síria", "Lebanon": "Líbano", "Afghanistan": "Afeganistão",
    "Mauritania": "Mauritânia", "Togo": "Togo", "Benin": "Benin", "Djibouti": "Djibuti", "Cuba": "Cuba",
    "Costa Rica": "Costa Rica", "Honduras": "Honduras", "Nicaragua": "Nicarágua", "El Salvador": "El Salvador",
    "Trinidad and Tobago": "Trinidad e Tobago", "Guyana": "Guiana", "Papua New Guinea": "Papua-Nova Guiné",
    "Serbia": "Sérvia", "Croatia": "Croácia", "Bulgaria": "Bulgária", "Estonia": "Estônia", "Latvia": "Letônia",
    "Malta": "Malta", "Cyprus": "Chipre", "Tunisia": "Tunísia", "Iceland": "Islândia", "Albania": "Albânia",
    "Armenia": "Armênia", "Bosnia and Herzegovina": "Bósnia e Herzegovina", "North Macedonia": "Macedônia do Norte",
    "Montenegro": "Montenegro", "Moldova": "Moldávia", "Zimbabwe": "Zimbábue", "Uganda": "Uganda", "Mali": "Mali",
    "Madagascar": "Madagascar", "Namibia": "Namíbia", "Botswana": "Botsuana", "Burkina Faso": "Burkina Faso",
    "Niger": "Níger", "Chad": "Chade", "Sierra Leone": "Serra Leoa", "Somalia": "Somália", "Rwanda": "Ruanda",
    "Malawi": "Malawi", "Equatorial Guinea": "Guiné Equatorial", "Mauritius": "Maurício", "Jamaica": "Jamaica",
    "Bahamas": "Bahamas", "Haiti": "Haiti", "Suriname": "Suriname", "Fiji": "Fiji", "Solomon Islands": "Ilhas Salomão",
    "Maldives": "Maldivas", "Timor-Leste": "Timor-Leste", "Palestine": "Palestina", "Cayman Islands": "Ilhas Cayman",
    "British Virgin Islands": "Ilhas Virgens Britânicas", "Bermuda": "Bermudas", "Liechtenstein": "Liechtenstein",
    "Monaco": "Mônaco", "Gibraltar": "Gibraltar", "Eswatini(Swaziland)": "Essuatíni",
}
GACC_GRUPOS = ("TOTAL", "ASEAN", "EU", "APEC", "RCEP", "BRI", "China", "Antarctica")


def nome_gacc(n):
    import unicodedata
    n = unicodedata.normalize("NFKC", n)
    n = "".join(c for c in unicodedata.normalize("NFKD", n) if not unicodedata.combining(c))
    n = re.sub(r"\s*,\s*", ", ", re.sub(r"\s+", " ", n)).strip()
    return {"Naoero": "Nauru"}.get(n, n)


_PAG = {}


def pagina(url):
    """Página da alfândega, baixada uma vez só por rodada."""
    if url not in _PAG:
        _PAG[url] = baixar(url)
        time.sleep(1)
    return _PAG[url]


def gacc_indice(url):
    """{"Jan".."Dec": url da tabela 2 (comércio por país)} de um índice de boletins da alfândega."""
    t = pagina(url).decode("utf-8", "replace")
    lin = re.search(r"Imports and Exports by Country.*?</tr>", t, re.S)
    conferir(lin, "GACC: linha da tabela 2 no índice %s" % url)
    return {m: u for u, m in re.findall(r'href="?(http[^" >]+)"?\s*>\s*(\w+)\.', lin.group(0))}


def gacc_paises(url):
    """((ano, mês), {país: (exportação, importação) acumuladas no ano, US$ bi}, {país: (% total, % x, % m)})."""
    t = pagina(url).decode("utf-8", "replace")
    tit = re.search(r"Origin/Destination,\s*(\d+)\.(\d{4})", t)
    conferir(tit, "GACC: título da tabela 2 em %s" % url)
    out, var = {}, {}
    for tr in re.findall(r"<tr.*?</tr>", t, re.S | re.I):
        cel = [html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
               for c in re.findall(r"<td.*?</td>", tr, re.S | re.I)]
        if len(cel) != 10 or not re.fullmatch(r"[\d,\-]+", cel[1]):
            continue
        n = nome_gacc(cel[0])
        v = [num(x.replace(",", "")) if x not in ("-", "") else 0.0 for x in cel[1:7]]
        conferir(all(x is not None for x in v), "GACC: número ilegível em %s" % n)
        conferir(n not in out, "GACC: país repetido %s" % n)
        out[n] = (v[3] / 1e6, v[5] / 1e6)
        var[n] = tuple(num(x) for x in cel[7:10])
    conferir("TOTAL" in out and len(out) > 200, "GACC: tabela 2 incompleta em %s" % url)
    cont = [n for n in out if n.endswith(":")]
    conferir(len(cont) == 6, "GACC: esperava 6 continentes, achei %s" % cont)
    for i in (0, 1):
        s = sum(out[n][i] for n in cont) + sum(x[i] for n, x in out.items() if "Unknown" in n)
        conferir(abs(s / out["TOTAL"][i] - 1) < 0.001, "GACC: continentes != total em %s" % url)
    return (int(tit.group(2)), int(tit.group(1))), out, var


def graficos_parceiros_china():
    atual = gacc_indice(GACC)
    meses_en = list(MESES_EN)
    ult = max(atual, key=lambda m: MESES_EN[m.upper()])
    (a1, m1), agora, var = gacc_paises(atual[ult])
    anterior = gacc_indice(GACC.replace("monthly.html", "monthly%d.html" % (a1 - 1)))
    (a0, m0), antes, _ = gacc_paises(anterior[meses_en[m1 - 1].title()])
    (ad, md), ano_ant, _ = gacc_paises(anterior["Dec"])
    conferir((a0, m0) == (a1 - 1, m1) and (ad, md) == (a1 - 1, 12), "GACC: boletins do ano anterior errados")
    # conferência: a variação calculada bate com a publicada (total, exportação e importação)
    for i, j in ((0, 1), (1, 2)):
        calc = 100 * (agora["TOTAL"][i] / antes["TOTAL"][i] - 1)
        conferir(abs(calc - var["TOTAL"][j]) < 0.3, "GACC: variação do total (%d) %.1f%% x %.1f%% publicada"
                 % (i, calc, var["TOTAL"][j]))
    tt = sum(agora["TOTAL"])
    print("Alfândega da China por país: jan-%s/%d x %d: exportação %+.1f%% (publicada %+.1f%%), importação %+.1f%% "
          "(publicada %+.1f%%); corrente de comércio US$ %.0f bi"
          % (cf.MESES[m1 - 1], a1, a0, 100 * (agora["TOTAL"][0] / antes["TOTAL"][0] - 1), var["TOTAL"][1],
             100 * (agora["TOTAL"][1] / antes["TOTAL"][1] - 1), var["TOTAL"][2], tt))
    pais = lambda n: not (n.endswith(":") or n in GACC_GRUPOS or "Unknown" in n)     # noqa: E731
    blocos = [("EU", "União Europeia"), ("ASEAN", "ASEAN")]

    def nome(n):
        conferir(n in NOMES_PT, "GACC: falta o nome em português de %r" % n)
        return NOMES_PT[n]
    cor = lambda x: AZUL if x >= 0 else VERMELHO                                    # noqa: E731
    r1 = lambda x: round(x, 1) + 0.0                                                # noqa: E731

    # saldo por parceiro no ano anterior inteiro
    sal = {n: x - m for n, (x, m) in ano_ant.items()}
    top = sorted((n for n in sal if pais(n)), key=lambda n: -abs(sal[n]))[:25]
    itens = [["Total", r1(sal["TOTAL"]), BRANCO, True]] + [[b, r1(sal[k]), AZUL_CLARO] for k, b in blocos]
    itens += [[nome(n), r1(sal[n]), cor(sal[n])] for n in sorted(top, key=lambda n: -sal[n])]
    print("  saldo de %d: total US$ %.0f bi; %s" % (ad, sal["TOTAL"], ", ".join("%s %.0f" % (i[0], i[1]) for i in itens[3:9])))
    g_sal = dict(id="china-saldo-parceiros", tipo="ranking", titulo="Saldo comercial da China por parceiro em %d" % ad,
                 subtitulo="Exportação menos importação, em US$ bilhões; os 25 maiores saldos em valor absoluto; "
                           "UE e ASEAN em azul-claro",
                 fonte="Alfândega da China (GACC, boletim mensal, tabela 2) e FtM",
                 variantes=[dict(rot="%d" % ad, unidade="usd-bi", itens=itens)])

    # variação no acumulado do ano
    rank = []
    for rot, f in (("saldo", lambda d, n: d[n][0] - d[n][1]), ("exportação", lambda d, n: d[n][0]),
                   ("importação", lambda d, n: d[n][1])):
        dv = {n: f(agora, n) - f(antes, n) for n in agora if n in antes}
        top = sorted((n for n in dv if pais(n)), key=lambda n: -abs(dv[n]))[:20]
        if "United States" not in top:
            top.append("United States")
        itens = [["Total", r1(dv["TOTAL"]), BRANCO, True]] + [[b, r1(dv[k]), AZUL_CLARO] for k, b in blocos]
        itens += [[nome(n), r1(dv[n]), cor(dv[n])] for n in sorted(top, key=lambda n: -dv[n])]
        rank.append(dict(rot=rot, unidade="usd-bi", sinal=True, itens=itens))
        print("  variação jan-%s (%s): total US$ %+.0f bi; EUA %+.1f; UE %+.1f; ASEAN %+.1f"
              % (cf.MESES[m1 - 1], rot, dv["TOTAL"], dv["United States"], dv["EU"], dv["ASEAN"]))
    per = "jan-%s/%d" % (cf.MESES[m1 - 1], a1 % 100)
    g_var = dict(id="china-variacao-parceiros", tipo="ranking",
                 titulo="Variação do comércio da China por parceiro, %s contra %s/%d" % (per, per[:-3], a0 % 100),
                 subtitulo="Em US$ bilhões; as 20 maiores variações em valor absoluto e os EUA; UE e ASEAN em azul-claro",
                 fonte="Alfândega da China (GACC, boletim mensal, tabela 2) e FtM", variantes=rank)
    return [g_sal, g_var]


# ---------------------------------------------------------------- China: câmbio pela PPC relativa

FMI_CPI_CHN = ("https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/CPI/+/CHN.CPI._T.IX.M"
               "?attributes=dsd&measures=all")
# Pontos de partida (o câmbio de mercado na base é tido como de equilíbrio):
#   mai/2015: o FMI encerra a missão do Artigo IV (26/05/2015) dizendo que o yuan "não está mais subvalorizado"
#             (imf.org/en/news/articles/2015/09/28/04/54/tr052615);
#   2018: External Sector Report 2019, posição externa da China "em linha" com os fundamentos;
#   2019: conta corrente de cerca de 0,7% do PIB, junto da norma do FMI (0,6%); ESR 2020, "em linha".
PPC_BASES = (("mai/2015", ["2015-05"], AZUL), ("2018", ["2018-%02d" % m for m in range(1, 13)], VERMELHO),
             ("2019", ["2019-%02d" % m for m in range(1, 13)], VERDE))


def grafico_ppc_china():
    cn = {}
    for cod, obs in sdmx(FMI_CPI_CHN):
        if cod.get("COICOP_1999") == "_T" and cod.get("TYPE_OF_TRANSFORMATION") == "IX":
            cn.update({p.replace("-M", "-"): x for p, x in obs.items()})
    us, fx = cf.fred("CPIAUCNS"), cf.fred("EXCHUS")
    # conferência: inflação da China do FMI x OCDE (FRED, CHNCPIALLMINMEI, que parou em 2025)
    oc = cf.fred("CHNCPIALLMINMEI")
    a12 = lambda s, k: 100 * (s[k] / s["%d%s" % (int(k[:4]) - 1, k[4:])] - 1)     # noqa: E731
    comum = [k for k in oc if k in cn and k >= "1995-01" and "%d%s" % (int(k[:4]) - 1, k[4:]) in oc]
    dif = max((abs(a12(cn, k) - a12(oc, k)), k) for k in comum)
    print("Câmbio pela PPC: IPC da China (FMI) até %s; inflação x OCDE: maior diferença %.3f p.p. (%s, %d meses)"
          % (max(cn), dif[0], dif[1], len(comum)))
    conferir(len(comum) > 300 and dif[0] < 0.05, "IPC da China: FMI longe da OCDE")
    fim = min(max(cn), max(us), max(fx))
    meses = sorted(k for k in fx if "2005-01" <= k <= fim)
    # o BLS não publicou o IPC de out/2025 (paralisação do governo americano): o mês fica em branco, sem interpolar
    sem = [k for k in meses if k not in cn or k not in us]
    print("  meses sem IPC (ficam em branco): %s" % sem)
    conferir(len(sem) <= 2 and fim not in sem, "câmbio pela PPC: falta IPC em %s" % sem)
    # o câmbio de mercado tem o mês: o buraco fica só nas linhas de PPC
    series, txt = [linha("Câmbio de mercado", BRANCO, {k: fx[k] for k in meses}, 2)], []
    meses = [k for k in meses if k not in sem]
    for rot, base, c in PPC_BASES:
        e, pc, pu = (sum(d[k] for k in base) / len(base) for d in (fx, cn, us))
        ppc = {k: e * (cn[k] / pc) / (us[k] / pu) for k in meses if k >= base[0]}
        conferir(abs(sum(ppc[k] for k in base) / len(base) / e - 1) < 0.005, "PPC %s: não volta ao câmbio da base" % rot)
        print("  base %s: câmbio ¥ %.4f; PPC em %s ¥ %.3f; mercado %.1f%% acima" % (rot, e, fim, ppc[fim], 100 * (fx[fim] / ppc[fim] - 1)))
        txt.append(ppc[fim])
        series.append(linha("PPC relativa, base %s" % rot, c, ppc, 2, largura=3))
    return dict(id="china-ppc-relativa", titulo="Yuan: câmbio de mercado e pela paridade do poder de compra relativa",
                subtitulo="Yuans por dólar, média mensal; PPC = câmbio da base x IPC da China ÷ IPC dos EUA; %s: ¥ %s "
                          "no mercado e de ¥ %s a ¥ %s pela PPC" % (cf.rot_mes(fim), cf.br(fx[fim], 2), cf.br(min(txt), 2),
                                                                     cf.br(max(txt), 2)),
                unidade="cny", fonte="FMI (CPI), BLS e Federal Reserve via FRED (CPIAUCNS e EXCHUS) e FtM",
                series=series)


def grafico_cambio_real_china():
    r = cf.fred("RBCNBIS")
    u = max(r)
    pico = max(r, key=r.get)
    # tendência log-linear por mínimos quadrados na amostra inteira: ln(índice) = a + b x meses
    ks = sorted(r)
    xs = list(range(len(ks)))
    ys = [math.log(r[k]) for k in ks]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    a = my - b * mx
    tend = {k: math.exp(a + b * x) for k, x in zip(ks, xs)}
    anual = 100 * (math.exp(12 * b) - 1)
    desvio = 100 * (r[u] / tend[u] - 1)
    conferir(abs(sum(y - (a + b * x) for x, y in zip(xs, ys))) < 1e-6, "câmbio real: resíduos da tendência não somam zero")
    print("Câmbio real efetivo do yuan (BIS): %s a %s; %s: %.1f; pico %.1f em %s; tendência %+.2f%% ao ano, "
          "último ponto %+.1f%% da tendência" % (min(r), u, u, r[u], r[pico], pico, anual, desvio))
    return dict(id="china-cambio-real", titulo="Câmbio real efetivo do yuan",
                subtitulo="Índice amplo do BIS, 2020 = 100, média mensal; alta = yuan mais forte; %s: %s, %s%% %s da tendência"
                          % (cf.rot_mes(u), cf.br(r[u], 1), cf.br(abs(desvio), 1), "acima" if desvio >= 0 else "abaixo"),
                unidade="ind", eixo=dict(zero=False), fonte="BIS via FRED (RBCNBIS) e FtM",
                nota="Tendência: reta de mínimos quadrados do logaritmo do índice contra o tempo, de %s a %s (%s%% ao ano)."
                     % (cf.rot_mes(ks[0]), cf.rot_mes(u), cf.br(anual, 1)),
                series=[linha("Câmbio real efetivo", BRANCO, r, 1),
                        linha("Tendência", AZUL, tend, 1, largura=4, traco="pontilhado")])


# Os dois gráficos de câmbio de Brad Setser (CFR, "What's the Renminbi Got to Do With It?", dez/2026), refeitos
# com os dados das fontes: o yuan contra o dólar, o euro e a cesta do CFETS, e o proxy de intervenção (Weilandt).
SAFE_RMB = SAFE + "/AppStructured/hlw/RMBQuery.do"     # paridade central diária (yuans por 100 unidades)
SAFE_CAMBIO_BANCOS = SAFE + "/en/2023/0215/2048.html"   # Data on Foreign Exchange Settlement and Sales by Banks
PARIDADE_INI = "2015-10-01"
CFETS_INDICE = "https://www.chinamoney.com.cn/ags/ms/cm-u-bk-fx/RmbIdxHis?lang=cn&startDate=%s&endDate=%s"


def celulas(linha_html):
    linha_html = re.sub(r"<!--.*?-->", "", linha_html, flags=re.S)       # o SAFE comenta código dentro da célula
    return [html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
            for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", linha_html, re.S)]


_PARIDADE = {}


def safe_paridade(ini, moedas=("美元", "欧元")):
    """Paridade central (SAFE), yuans por unidade: {moeda: {"aaaa-mm-dd": x}}, em janelas de 2 anos."""
    if (ini, moedas) in _PARIDADE:
        return _PARIDADE[(ini, moedas)]
    out = _PARIDADE[(ini, moedas)] = {m: {} for m in moedas}
    a = datetime.date.fromisoformat(ini)
    hoje = datetime.date.today()
    while a <= hoje:
        b = min(hoje, datetime.date(a.year + 2, a.month, a.day) - datetime.timedelta(days=1))
        corpo = ("startDate=%s&endDate=%s&queryYN=true" % (a, b)).encode()
        for i in range(5):
            try:
                req = urllib.request.Request(SAFE_RMB, data=corpo, headers=UA)
                with urllib.request.urlopen(req, timeout=180) as r:
                    t = r.read().decode("utf-8", "replace")
                break
            except Exception as e:                                    # noqa: BLE001
                ultimo = e
                time.sleep(10 * (i + 1))
        else:
            raise RuntimeError("SAFE paridade: %s" % ultimo)
        t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
        linhas = [celulas(x) for x in re.split(r"<tr[\s>]", t)]          # tabelas aninhadas: corta em cada <tr>
        cab = next((c for c in linhas if c and c[0] == "日期" and all(m in c for m in moedas)), None)
        conferir(cab, "SAFE paridade: sem cabeçalho com %s em %s a %s" % ("/".join(moedas), a, b))
        col = {m: cab.index(m) for m in moedas}
        n = 0
        for c in linhas:
            if c and re.fullmatch(r"\d{4}-\d{2}-\d{2}", c[0]):
                for m in moedas:
                    v = num(c[col[m]])
                    if v is not None:
                        out[m][c[0]] = v / 100
                n += 1
        conferir(n > 100 or b == hoje, "SAFE paridade: só %d dias em %s a %s" % (n, a, b))
        a = b + datetime.timedelta(days=1)
        time.sleep(2)
    return out


def cfets_cesta(ini):
    """Índice da cesta do CFETS (chinamoney), 2014 = 100: {"aaaa-mm-dd": x}, consultas de um ano."""
    out = {}
    a = datetime.date.fromisoformat(ini)
    hoje = datetime.date.today()
    while a <= hoje:
        b = min(hoje, datetime.date(a.year + 1, a.month, a.day) - datetime.timedelta(days=1))
        for i in range(6):
            try:
                req = urllib.request.Request(CFETS_INDICE % (a, b),
                                             headers=dict(UA, Referer="https://www.chinamoney.com.cn/chinese/bkrmbidx/"))
                with urllib.request.urlopen(req, timeout=120) as r:
                    d = json.loads(r.read())
                break
            except Exception as e:                                    # noqa: BLE001 (403 em rajada: esperar)
                ultimo = e
                time.sleep(30 * (i + 1))
        else:
            raise RuntimeError("CFETS: %s" % ultimo)
        conferir(d["data"]["startDate"] == str(a), "CFETS: a consulta ignorou as datas (%s)" % d["data"])
        for x in d["records"]:
            out[x["showDate"]] = float(x["cfetsIndexRate"])
        a = b + datetime.timedelta(days=1)
        time.sleep(5)
    return out


def semanal(d):
    """Último valor de cada semana (segunda a domingo), na data da sexta: {"aaaa-mm-dd": x}."""
    out = {}
    for k in sorted(d):
        dt = datetime.date.fromisoformat(k)
        out[str(dt + datetime.timedelta(days=4 - dt.weekday()))] = d[k]
    return out


def grafico_yuan_moedas():
    ini = "2020-12-21"
    us = {k: v for k, v in cf.fred("DEXCHUS", mensal=False).items() if k >= ini}     # yuans por dólar
    eu = cf.fred("DEXUSEU", mensal=False)                                           # dólares por euro
    cesta = cfets_cesta(ini)
    par = safe_paridade(PARIDADE_INI)
    # yuans por euro = yuans por dólar x dólares por euro; conferido contra a paridade central do euro (SAFE)
    eur = {k: us[k] * eu[k] for k in us if k in eu}
    # (a paridade sai às 9h15 de Pequim e o H.10 ao meio-dia de Nova York: em dias agitados, como 10/04/2025, a
    # diferença passa de 3%; a mediana fica perto de 0,4%)
    difs = sorted(abs(eur[k] / par["欧元"][k] - 1) for k in eur if k in par["欧元"])
    dif, med = difs[-1], difs[len(difs) // 2]
    conferir(len(difs) > 500 and med < 0.01 and dif < 0.04,
             "yuan x euro: FRED e paridade do SAFE diferem %.1f%% (mediana %.2f%%)" % (100 * dif, 100 * med))
    dif_us = max(abs(us[k] / par["美元"][k] - 1) for k in us if k in par["美元"])
    conferir(dif_us < 0.03, "yuan x dólar: FRED e paridade do SAFE diferem %.1f%%" % (100 * dif_us))
    # valor do yuan (dólares ou euros por yuan, e a cesta), semanal, contra a média de 2022
    vals = {"Dólar": semanal({k: 1 / v for k, v in us.items()}),
            "Euro": semanal({k: 1 / v for k, v in eur.items()}),
            "Cesta do CFETS": semanal(cesta)}
    fim = min(max(v) for v in vals.values())
    out = {}
    for n, s in vals.items():
        base = [v for k, v in s.items() if k[:4] == "2022"]
        conferir(len(base) >= 50, "%s: só %d semanas em 2022" % (n, len(base)))
        m = sum(base) / len(base)
        out[n] = {k: 100 * (v / m - 1) for k, v in s.items() if k <= fim}
    for n, s in out.items():
        print("  yuan x %s (semanal, vs. média de 2022): %s: %+.1f%%; mín. %+.1f%%, máx. %+.1f%%"
              % (n, fim, s[fim], min(s.values()), max(s.values())))
    print("  conferência: FRED x paridade do SAFE, desvio máximo dólar %.2f%%, euro %.2f%% (mediana %.2f%%)"
          % (100 * dif_us, 100 * dif, 100 * med))
    rot = "%s/%s/%s" % (fim[8:], fim[5:7], fim[2:4])
    return dict(id="china-yuan-moedas", titulo="Yuan contra o dólar, o euro e a cesta do CFETS",
                subtitulo="Variação semanal em relação à média de 2022; alta = yuan mais forte; %s: dólar %s, euro %s, cesta %s"
                          % (rot, pct(out["Dólar"][fim]), pct(out["Euro"][fim]), pct(out["Cesta do CFETS"][fim])),
                unidade="pct1", diario=True, buracoMax=15,
                fonte="Federal Reserve (H.10, via FRED), CFETS (índice da cesta), Brad Setser (CFR) e FtM",
                nota="Dólar e euro: yuans por dólar (DEXCHUS) e dólares por euro (DEXUSEU), último dado de cada semana; "
                     "índice do CFETS publicado às sextas.",
                series=[linha("Dólar", AZUL, out["Dólar"], 1, largura=3),
                        linha("Euro", VERMELHO, out["Euro"], 1, largura=3),
                        linha("Cesta do CFETS", BRANCO, out["Cesta do CFETS"], 1, largura=3, traco="pontilhado")])


def safe_liquidacao():
    """Liquidação e venda de câmbio pelos bancos (SAFE), US$ bi por mês: saldo à vista (próprio + clientes)
    e saldo dos contratos a termo em aberto."""
    t = baixar(SAFE_CAMBIO_BANCOS).decode("utf-8", "replace")
    links = [l for l, r in re.findall(r'<a[^>]+href="(/en/file/[^"]+\.xlsx)"[^>]*>(.*?)</a>', t, re.S)
             if "Time-series" in re.sub(r"<[^>]+>", "", r)]
    conferir(len(links) == 1, "SAFE: planilha Time-series de liquidação de câmbio não encontrada")
    b = baixar(SAFE + links[0])

    def ler(aba, unid):
        d = xlsx(b, aba)
        u = " ".join(str(v.get("A", "")) for r, v in d.items() if r <= 4)
        conferir(unid in u, "SAFE liquidação: unidade inesperada em %s (%r)" % (aba, u))
        cab = next(r for r in sorted(d) if str(d[r].get("A", "")).strip() == "Item")
        cols = {}
        for c, v in d[cab].items():
            if c in ("A", "B"):
                continue
            v = str(v).strip()
            if re.fullmatch(r"\d{4}", v):
                cols[c] = v
            else:
                conferir(re.fullmatch(r"\d{5}", v), "SAFE liquidação: cabeçalho ilegível %r" % v)
                dt = datetime.date(1899, 12, 30) + datetime.timedelta(days=int(v))
                cols[c] = "%d-%02d" % (dt.year, dt.month)
        # chave (seção em romano, rótulo): "(I) by banks for themselves" se repete em I, II e III; em IV a VII o
        # rótulo fica na coluna B ("Foreign exchange settlement", "Balance")
        linhas, sec = {}, ""
        for r in sorted(d):
            if r <= cab:
                continue
            a, bb = str(d[r].get("A", "")).strip(), str(d[r].get("B", "")).strip()
            mr = re.match(r"([IVX]+)\.\s", a)
            if mr:
                sec = mr.group(1)
            chave = (sec, bb or a)
            if chave not in linhas:
                linhas[chave] = {k: num(d[r].get(c)) / 10 for c, k in cols.items() if num(d[r].get(c)) is not None}
        return linhas

    m = ler("in USD (Monthly)", "USD 100 million")
    an = ler("in USD (Annual)", "USD 100 million")

    def pega(L, sec, rot):
        conferir((sec, rot) in L, "SAFE liquidação: linha %s / %s não encontrada" % (sec, rot))
        return L[(sec, rot)]

    liq, ven, sal = pega(m, "I", "I. Foreign exchange settlement"), pega(m, "II", "II. Foreign exchange sales"), \
        pega(m, "III", "III. Balance")
    proprio, clientes = pega(m, "III", "(I) by banks for themselves"), pega(m, "III", "(II) by banks for customers")
    t_liq, t_ven, t_sal = pega(m, "VII", "Foreign exchange settlement"), pega(m, "VII", "Foreign exchange sales"), \
        pega(m, "VII", "Balance")
    for k in sal:
        conferir(abs(liq[k] - ven[k] - sal[k]) < 0.05, "SAFE: liquidação - venda != saldo em %s" % k)
        conferir(abs(proprio[k] + clientes[k] - sal[k]) < 0.05, "SAFE: próprio + clientes != saldo em %s" % k)
    for k in t_sal:
        conferir(abs(t_liq[k] - t_ven[k] - t_sal[k]) < 0.05, "SAFE: termo em aberto não fecha em %s" % k)
    sal_an = pega(an, "III", "III. Balance")
    anos = [a for a in sal_an if all("%s-%02d" % (a, i) in sal for i in range(1, 13))]
    dif = max(abs(sum(sal["%s-%02d" % (a, i)] for i in range(1, 13)) - sal_an[a]) for a in anos)
    conferir(anos and dif < 0.5, "SAFE: soma dos meses x ano difere US$ %.2f bi" % dif)
    print("  SAFE liquidação: %s a %s; conferências ok (soma dos meses x ano: até US$ %.2f bi em %d anos)"
          % (min(sal), max(sal), dif, len(anos)))
    return sal, t_sal


def grafico_intervencao_china():
    ini = "2015-10-01"
    sal, termo = safe_liquidacao()
    # proxy de intervenção (Weilandt/Setser): saldo de câmbio dos bancos à vista mais a variação do saldo a termo em aberto
    ks = sorted(k for k in sal if k in termo)
    prox = {k: sal[k] + termo[k] - termo[a] for a, k in zip(ks, ks[1:]) if k >= ini[:7]}
    mercado = {k: v for k, v in cf.fred("DEXCHUS", mensal=False).items() if k >= ini}
    par = {k: v for k, v in safe_paridade(PARIDADE_INI)["美元"].items() if k >= ini}
    dif = max(abs(mercado[k] / par[k] - 1) for k in mercado if k in par)
    conferir(dif < 0.03, "yuan x dólar: FRED e paridade do SAFE diferem %.1f%%" % (100 * dif))
    # degrau mensal: o valor do mês do primeiro ao último dia, no eixo diário
    degrau = {}
    for k, v in prox.items():
        a, m_ = int(k[:4]), int(k[5:7])
        ult = (datetime.date(a + m_ // 12, m_ % 12 + 1, 1) - datetime.timedelta(days=1)).day
        degrau["%s-01" % k] = v
        degrau["%s-%02d" % (k, ult)] = v
    u, um, up = max(prox), max(mercado), max(par)
    print("  proxy de intervenção: %s: US$ %.1f bi (saldo à vista %.1f, variação a termo %+.1f); máx. %.1f em %s"
          % (u, prox[u], sal[u], prox[u] - sal[u], max(prox.values()), max(prox, key=prox.get)))
    print("  yuans por dólar: mercado %s %.4f; paridade %s %.4f; desvio máximo %.2f%%" % (um, mercado[um], up, par[up], 100 * dif))
    return dict(id="china-intervencao", titulo="Proxy de intervenção cambial da China e yuans por dólar",
                subtitulo="Proxy: saldo de câmbio dos bancos ajustado pelos contratos a termo, em US$ bilhões por mês "
                          "(eixo da direita); eixo do yuan invertido; %s: %s" % (cf.rot_mes(u), usd(prox[u], 1)),
                unidade="cny", unidade2="usd-bi", diario=True, buracoMax=12,
                eixo=dict(zero=False, inverter=True),
                fonte="SAFE (liquidação e venda de câmbio pelos bancos; paridade central), Federal Reserve (H.10, via FRED), "
                      "Brad Setser e Michael Weilandt (CFR) e FtM",
                nota="Proxy: saldo da liquidação menos a venda de câmbio dos bancos (por conta própria e de clientes) "
                     "mais a variação do saldo dos contratos a termo em aberto. Câmbio de mercado: DEXCHUS.",
                series=[linha("Câmbio de mercado", BRANCO, mercado, 4, largura=3),
                        linha("Paridade central", AZUL, par, 4, largura=2, rotulo=False),
                        linha("Proxy de intervenção (dir.)", VERMELHO, degrau, 1, largura=3, dir=True, unidade="usd-bi",
                              buracoMax=35)])


# Importação de bens dos EUA (Census, base alfandegária, US$ milhões, via FRED): China, México e 7 países do
# Sudeste Asiático (Vietnã, Tailândia, Malásia, Indonésia, Filipinas, Singapura e Camboja)
EUA_SUDESTE = ("IMP5520", "IMP5490", "IMP5570", "IMP5600", "IMP5650", "IMP5590", "IMP5550")


def grafico_importacoes_eua():
    cn, mx, tot = cf.fred("IMPCH"), cf.fred("IMPMX"), cf.fred("IMP0004")
    se_ = [cf.fred(c) for c in EUA_SUDESTE]
    ms = sorted(set(cn) & set(mx) & set(tot) & set.intersection(*[set(s) for s in se_]))
    se = {m: sum(s[m] for s in se_) for m in ms}
    s = {k: soma_meses({m: d[m] for m in ms}) for k, d in (("cn", cn), ("se", se), ("mx", mx), ("tot", tot))}
    ks = [k for k in sorted(s["cn"]) if k >= "2010-12"]
    u = ks[-1]
    pico = max(ks, key=lambda k: s["cn"][k])
    print("Importação dos EUA (Census), 12 meses até %s: China US$ %.0f bi (pico %.0f em %s), Sudeste Asiático %.0f, "
          "México %.0f; China %.1f%% do total" % (u, s["cn"][u] / 1000, s["cn"][pico] / 1000, pico, s["se"][u] / 1000,
                                                 s["mx"][u] / 1000, 100 * s["cn"][u] / s["tot"][u]))
    nomes = (("cn", "China", VERMELHO), ("se", "Sudeste Asiático (7 países)", AZUL), ("mx", "México", VERDE))
    var = [dict(rot="em US$ bilhões", unidade="usd-bi",
                series=[linha(n, c, {k: s[p][k] / 1000 for k in ks}, 1) for p, n, c in nomes]),
           dict(rot="em % do total", unidade="pct1",
                series=[linha(n, c, {k: 100 * s[p][k] / s["tot"][k] for k in ks}, 1) for p, n, c in nomes])]
    return dict(id="eua-importacoes-china", titulo="Importação de bens dos EUA: China, Sudeste Asiático e México",
                subtitulo="Acumulado em 12 meses, desde 2010; Sudeste Asiático = Vietnã, Tailândia, Malásia, Indonésia, "
                          "Filipinas, Singapura e Camboja",
                fonte="Census Bureau via FRED e FtM", variantes=var)


def banco_mundial(ind, paises):
    url = ("https://api.worldbank.org/v2/country/%s/indicator/%s?format=json&per_page=2000" % (";".join(paises), ind))
    d = baixar(url, json_=True)
    conferir(isinstance(d, list) and len(d) == 2 and d[1], "Banco Mundial: resposta vazia para %s" % ind)
    out = {}
    for r in d[1]:
        if r["value"] is not None:
            out.setdefault(r["countryiso3code"], {})[int(r["date"])] = float(r["value"])
    return out


def graficos_absorcao():
    man, con = banco_mundial("NV.IND.MANF.CD", ["CHN", "WLD"]), banco_mundial("NE.CON.PRVT.CD", ["CHN", "WLD"])
    s = {k: {a: 100 * d["CHN"][a] / d["WLD"][a] for a in d["CHN"] if a in d["WLD"] and a >= 1997}
         for k, d in (("man", man), ("con", con))}
    anos = sorted(set(s["man"]) | set(s["con"]))
    um, uc = max(s["man"]), max(s["con"])
    print("Banco Mundial: China %d: %.1f%% da indústria mundial; %d: %.1f%% do consumo das famílias"
          % (um, s["man"][um], uc, s["con"][uc]))
    g1 = dict(id="china-industria-consumo", titulo="Participação da China na indústria e no consumo das famílias do mundo",
              subtitulo="Em %% do total mundial, em dólares correntes, desde %d; %d: %s da indústria de transformação; "
                        "%d: %s do consumo das famílias" % (anos[0], um, pct(s["man"][um]), uc, pct(s["con"][uc])),
              unidade="pct1", categorias=[str(a) for a in anos], fonte="Banco Mundial (WDI) e FtM",
              series=[cat_linha("Indústria de transformação (valor adicionado)", AZUL, s["man"], anos),
                      cat_linha("Consumo das famílias", VERMELHO, s["con"], anos)])
    time.sleep(1)
    z = banco_mundial("NE.CON.PRVT.ZS", ["CHN", "EUU", "USA", "WLD"])
    anos = [a for a in sorted(z["CHN"]) if a >= 1980]
    u = max(z["CHN"])
    print("  consumo das famílias em %% do PIB, %d: China %.1f, UE %.1f, EUA %.1f, mundo %.1f"
          % (u, z["CHN"][u], z["EUU"].get(u, float("nan")), z["USA"].get(u, float("nan")), z["WLD"].get(u, float("nan"))))
    g2 = dict(id="china-consumo-pib", titulo="Consumo das famílias em % do PIB: China, União Europeia, EUA e mundo",
              subtitulo="Anual, desde %d; %d: China %s" % (anos[0], u, pct(z["CHN"][u])),
              unidade="pct1", categorias=[str(a) for a in anos], fonte="Banco Mundial (WDI)",
              series=[cat_linha("China", BRANCO, z["CHN"], anos), cat_linha("União Europeia", VERMELHO, z["EUU"], anos, largura=3),
                      cat_linha("EUA", AZUL, z["USA"], anos, largura=3), cat_linha("Mundo", CINZA, z["WLD"], anos, largura=3)])
    return [g1, g2]


def grafico_exportacoes_mundo():
    """Fatia de China, Japão, Alemanha e EUA nas exportações mundiais, desde 1970 (Banco Mundial)."""
    PAISES = (("CHN", "China", BRANCO), ("JPN", "Japão", VERDE), ("DEU", "Alemanha", VERMELHO), ("USA", "EUA", AZUL))
    cods = [p for p, _, _ in PAISES] + ["WLD"]
    s = {}
    for ind in ("TX.VAL.MRCH.CD.WT", "NE.EXP.GNFS.CD"):
        time.sleep(1)
        d = banco_mundial(ind, cods)
        s[ind] = {p: {a: 100 * d[p][a] / d["WLD"][a] for a in d.get(p, {}) if a >= 1970 and d["WLD"].get(a)}
                  for p, _, _ in PAISES}
        for a in d["WLD"]:
            if a >= 1970:
                conferir(sum(s[ind][p].get(a, 0) for p, _, _ in PAISES) < 100, "Banco Mundial %s: soma >= 100%% em %d" % (ind, a))
        conferir(all(1970 in s[ind][p] for p, _, _ in PAISES), "Banco Mundial %s: sem 1970 para algum país" % ind)
    b = s["TX.VAL.MRCH.CD.WT"]
    u = min(max(b[p]) for p, _, _ in PAISES)
    ug = min(max(s["NE.EXP.GNFS.CD"][p]) for p, _, _ in PAISES)
    print("Banco Mundial, fatia das exportações mundiais de bens, 1970 -> %d: %s; bens e serviços até %d"
          % (u, ", ".join("%s %.1f -> %.1f" % (n, b[p][1970], b[p][u]) for p, n, _ in PAISES), ug))
    anos = list(range(1970, u + 1))
    curtas = [str(a) if a % 5 == 0 else "" for a in anos]

    def series(dd, fim):
        return [cat_linha(n, c, {a: v for a, v in dd[p].items() if a <= fim}, anos, 1, **({} if p == "CHN" else {"largura": 3}))
                for p, n, c in PAISES]
    return dict(id="mundo-exportacoes-paises", titulo="Participação nas exportações mundiais: China, Japão, Alemanha e EUA",
                subtitulo="Anual, em %% do total mundial em dólares correntes, desde 1970; %d: %s"
                          % (u, ", ".join("%s %s" % (n, pct(b[p][u])) for p, n, _ in PAISES)),
                categorias=curtas, categoriasLongas=[str(a) for a in anos],
                nota="Alemanha até a reunificação: só a Alemanha Ocidental.",
                fonte="Banco Mundial (WDI; bens: OMC) e FtM",
                variantes=[dict(rot="bens", unidade="pct1", series=series(b, u)),
                           dict(rot="bens e serviços", unidade="pct1", series=series(s["NE.EXP.GNFS.CD"], ug))])


BCE_BOX = "https://www.ecb.europa.eu/press/economic-bulletin/focus/2026/html/ecb.ebbox202606_01~5db7b925ff.en.html"


def figuras_bce():
    """Gráfico A do box 1 do Economic Bulletin 6/2026 do BCE, como imagem (pedido de 15/12/2026: sem refazer)."""
    fonte = "BCE (Economic Bulletin 6/2026, box 1; Trade Data Monitor e cálculos do BCE)"
    nota = ("Índice de semelhança das exportações: sobreposição da composição setorial das exportações de bens de cada país "
            "com a da China; UE, área do euro e demais países da UE sem o comércio dentro de cada grupo; setores pela CUCI.")
    comum = dict(tipo="figura", fonte=fonte, nota=nota, link=BCE_BOX, rotuloLink="Ver o box do BCE")
    for f in ("bce-similaridade-2025.png", "bce-similaridade-setores.png"):
        conferir(os.path.exists(os.path.join(os.path.dirname(SAIDA), "..", "assets", "china-shock", f)), "falta a imagem %s" % f)
    return [dict(id="ue-bce-similaridade-china", imagem="assets/china-shock/bce-similaridade-2025.png",
                 titulo="Semelhança das exportações de bens de cada país da UE com as da China",
                 subtitulo="Eixo horizontal: índice de semelhança em 2025, em %; eixo vertical: variação desde 2019, em pontos percentuais",
                 **comum),
            dict(id="ue-bce-similaridade-setores", imagem="assets/china-shock/bce-similaridade-setores.png",
                 titulo="Contribuição de cada setor para a variação da semelhança das exportações com a China",
                 subtitulo="De 2019 a 2025, em pontos percentuais; DE, ES, FR, PL, IT, demais países da UE e UE",
                 **comum)]


# ---------------------------------------------------------------- Reino Unido e UE: carros, baterias, químicos, emprego

HMRC_IMP = ("https://api.uktradeinfo.com/OTS?$apply=filter(MonthId%%20ge%%20201501%%20and%%20Commodity/%s%%20eq%%20'%s'"
            "%%20and%%20FlowTypeId%%20le%%203)/groupby((MonthId,FlowTypeId,CountryId),"
            "aggregate(Value%%20with%%20sum%%20as%%20V,SuppUnit%%20with%%20sum%%20as%%20U))")


HMRC_VU_MIN = 1500      # £ por unidade: abaixo disso, a unidade suplementar do HMRC está errada (ver hmrc_importacao)
HMRC_IMP6 = HMRC_IMP.replace("CountryId),", "CountryId,Commodity/Hs6Code),")


def hmrc_importacao(nivel, cod, paises=(), fora6=(), vu_min=0):
    """Importação do Reino Unido (HMRC, OTS) por origem, mensal: {"aaaa-mm": {"CN"|"UE"|"resto": [£, unidades]}}.
    Fluxo 1 = importação da UE, 3 = de fora da UE (2 e 4 são exportação); China = país 720. Os países em
    `paises` (CountryId do HMRC) saem também à parte, na chave "pais:<id>", sem sair do seu grupo.
    Com `fora6` ou `vu_min`, a consulta abre por SH6: os códigos em `fora6` saem inteiros, e as unidades de
    um registro (mês, fluxo, país, SH6) com valor unitário abaixo de `vu_min` libras saem (erro de unidade
    suplementar do HMRC: 239 mil "carros" a £2 cada); o valor em libras desse registro fica."""
    seis = bool(fora6 or vu_min)
    url, out = (HMRC_IMP6 if seis else HMRC_IMP) % (nivel, cod), {}
    descarte = {}
    while url:
        d = baixar(url, json_=True)
        for r in d["value"]:
            if r["FlowTypeId"] not in (1, 3):
                continue
            uni = r["U"] or 0
            if seis:
                h6 = r["Commodity"]["Hs6Code"]
                if h6 in fora6:
                    continue
                if vu_min and uni and (r["V"] or 0) / uni < vu_min:
                    descarte.setdefault(a_mes(r), []).append((uni, h6, r["CountryId"], (r["V"] or 0) / uni))
                    uni = 0
            g = "CN" if r["CountryId"] == 720 else ("UE" if r["FlowTypeId"] == 1 else "resto")
            conferir(not (g == "CN" and r["FlowTypeId"] == 1), "HMRC: China no fluxo da UE")
            a = out.setdefault(a_mes(r), {}).setdefault(g, [0.0, 0.0])
            a[0] += r["V"] or 0
            a[1] += uni
            if r["CountryId"] in paises:
                b = out[a_mes(r)].setdefault("pais:%d" % r["CountryId"], [0.0, 0.0])
                b[0] += r["V"] or 0
                b[1] += uni
        url = d.get("@odata.nextLink")
    if vu_min:
        ult = sorted(out)[-12:]
        maiores = sorted((x for m in ult for x in descarte.get(m, [])), reverse=True)[:5]
        print("  HMRC %s: unidades descartadas (abaixo de £%d por unidade) nos 12 meses até %s: %.0f mil; maiores %s"
              % (cod, vu_min, ult[-1], sum(x[0] for m in ult for x in descarte.get(m, [])) / 1000,
                 ["%s país %d: %.0f a £%.0f" % (h, c, n, v) for n, h, c, v in maiores]))
    return out


def a_mes(r):
    return "%d-%02d" % (r["MonthId"] // 100, r["MonthId"] % 100)


NOTA_CARROS_UK = ("Sem o SH 870310 (carrinhos de golfe e veículos para neve). Unidades: fora os registros por mês, país "
                  "e SH6 com valor abaixo de £1.500 por unidade (erros de unidade do HMRC); o valor desses registros fica.")


def graficos_uk_importacao():
    # 4 = Alemanha; sem 870310 (carrinho de golfe, veículo de neve), como na série da UE (CARROS_NC)
    car = hmrc_importacao("Hs4Code", "8703", paises=(4,), fora6=("870310",), vu_min=HMRC_VU_MIN)
    ms = sorted(car)
    conferir(len(ms) > 100 and all(all(g in car[m] for g in ("UE", "CN", "resto", "pais:4")) for m in ms[-24:]),
             "HMRC (8703): série curta ou sem origem")
    u12 = {g: soma_meses({m: car[m].get(g, [0, 0])[1] / 1000 for m in ms}) for g in ("UE", "CN", "resto")}
    ks = sorted(u12["CN"])
    u = ks[-1]
    tot = {k: sum(u12[g][k] for g in u12) for k in ks}
    print("HMRC, carros (8703), 12 meses até %s: UE %.0f mil, China %.0f mil (%.1f%%), resto %.0f mil"
          % (u, u12["UE"][u], u12["CN"][u], 100 * u12["CN"][u] / tot[u], u12["resto"][u]))
    nomes = (("UE", "União Europeia", AZUL), ("CN", "China", VERMELHO), ("resto", "Resto do mundo", CINZA))
    g_car = dict(id="uk-carros-origem", titulo="Importação de carros pelo Reino Unido por origem",
                 subtitulo="SH 8703, acumulado em 12 meses, desde %s; %s: China com %s das unidades"
                           % (cf.rot_mes(ks[0]), cf.rot_mes(u), pct(100 * u12["CN"][u] / tot[u])),
                 nota=NOTA_CARROS_UK, fonte="HMRC (OTS) e FtM",
                 variantes=[dict(rot="em milhares de unidades", unidade="mil",
                                 series=[linha(n, c, u12[g], 0) for g, n, c in nomes]),
                            dict(rot="participação da China, %", unidade="pct1",
                                 series=[linha("China", VERMELHO, {k: 100 * u12["CN"][k] / tot[k] for k in ks}, 1)])])
    # China x Alemanha: unidades e valor (US$, libra convertida pela média do mês no FRED)
    fx = cf.fred("EXUSUK")
    cd = {}
    for g, nome in (("CN", "China"), ("pais:4", "Alemanha")):
        cd[(nome, "u")] = soma_meses({m: car[m][g][1] / 1000 for m in ms})
        cd[(nome, "v")] = soma_meses({m: car[m][g][0] * fx[m] / 1e9 for m in ms if m in fx})
    uc = max(cd[("China", "v")])
    conferir(uc == max(cd[("China", "u")]) == max(cd[("Alemanha", "u")]), "HMRC/FRED: séries de carros terminam em meses diferentes")
    conferir(all(cd[("Alemanha", "u")][k] < u12["UE"][k] for k in cd[("Alemanha", "u")]), "HMRC: Alemanha maior que a UE")
    print("  carros (8703), 12 meses até %s: China %.0f mil (US$ %.1f bi), Alemanha %.0f mil (US$ %.1f bi)"
          % (uc, cd[("China", "u")][uc], cd[("China", "v")][uc], cd[("Alemanha", "u")][uc], cd[("Alemanha", "v")][uc]))
    nm = lambda x: "{:,.0f}".format(x).replace(",", ".")                     # noqa: E731
    g_cd = dict(id="uk-carros-china-alemanha", titulo="Importação de carros pelo Reino Unido: China e Alemanha",
                subtitulo="SH 8703, acumulado em 12 meses, desde %s; %s: China com %s mil e Alemanha com %s mil"
                          % (cf.rot_mes(min(cd[("China", "u")])), cf.rot_mes(uc), nm(cd[("China", "u")][uc]),
                             nm(cd[("Alemanha", "u")][uc])),
                nota=NOTA_CARROS_UK, fonte="HMRC (OTS), FRED (EXUSUK) e FtM",
                variantes=[dict(rot="em milhares de unidades", unidade="mil",
                                series=[linha("China", VERMELHO, cd[("China", "u")], 0),
                                        linha("Alemanha", AZUL, cd[("Alemanha", "u")], 0)]),
                           dict(rot="em US$ bilhões", unidade="usd-bi",
                                series=[linha("China", VERMELHO, cd[("China", "v")], 1),
                                        linha("Alemanha", AZUL, cd[("Alemanha", "v")], 1)])])
    time.sleep(2)
    time.sleep(20)                     # o HMRC devolve 500 se a consulta vem logo depois da de carros (SH6)
    bat = hmrc_importacao("Hs6Code", "850760")
    ms = sorted(bat)
    v12 = {g: soma_meses({m: bat[m].get(g, [0, 0])[0] / 1e9 for m in ms}) for g in ("UE", "CN", "resto")}
    ks = sorted(v12["CN"])
    u = ks[-1]
    tot = {k: sum(v12[g][k] for g in v12) for k in ks}
    sh = {k: 100 * v12["CN"][k] / tot[k] for k in ks}
    print("HMRC, baterias de lítio (850760), 12 meses até %s: £ %.2f bi, China %.1f%%" % (u, tot[u], sh[u]))
    g_bat = dict(id="uk-baterias-origem", titulo="Importação de baterias de íon de lítio pelo Reino Unido por origem",
                 subtitulo="SH 850760, acumulado em 12 meses, desde %s; %s: China com %s do valor"
                           % (cf.rot_mes(ks[0]), cf.rot_mes(u), pct(sh[u])),
                 fonte="HMRC (OTS) e FtM",
                 variantes=[dict(rot="em £ milhões", unidade="gbp-mi",
                                 series=[linha(n, c, {k: 1000 * x for k, x in v12[g].items()}, 0) for g, n, c in nomes]),
                            dict(rot="participação da China, %", unidade="pct1", series=[linha("China", VERMELHO, sh, 1)])])
    return [g_car, g_cd, g_bat]


COMEXT_EUR = ("https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409?format=JSON&lang=en"
              "&freq=M&reporter=EU27_2020&flow=1&indicators=VALUE_IN_EUROS&partner=CN&partner=EXT_EU27_2020"
              "&sinceTimePeriod=2015-01")


# emprego industrial: os 6 maiores empregadores da UE com série dessazonalizada; cor fixa por país;
# os 3 últimos começam desligados (botão no cartão)
PAISES_EMP = (("DE", "Alemanha", AZUL, True), ("IT", "Itália", VERDE, True), ("ES", "Espanha", VERMELHO, False),
              ("RO", "Romênia", "#1F497D", False), ("HU", "Hungria", "#8EB4E3", False), ("NL", "Países Baixos", "#632523", False))


def graficos_ue():
    # comércio total da UE com a China (sem Hong Kong), € milhões
    ids, d = jstat(baixar(ESTAT + "ext_st_eu27_2020sitc?format=JSON&lang=en&geo=EU27_2020&sitc06=TOTAL&indic_et=TRD_VAL"
                          "&stk_flow=BAL_RT&stk_flow=IMP&stk_flow=EXP&partner=CN_X_HK", json_=True))
    fl, it = ids.index("stk_flow"), ids.index("time")
    m = {f: {k[it]: v / 1000 for k, v in d.items() if k[fl] == f} for f in ("EXP", "IMP", "BAL_RT")}
    conferir(all(abs(m["EXP"][k] - m["IMP"][k] - m["BAL_RT"][k]) < 0.01 for k in m["BAL_RT"] if k in m["EXP"]),
             "Eurostat: exportação - importação != saldo")
    s = {f: soma_meses(v) for f, v in m.items()}
    u = max(s["BAL_RT"])
    print("UE x China (Eurostat), 12 meses até %s: exportação € %.0f bi, importação € %.0f bi, saldo € %.0f bi "
          "(€ %.2f bi por dia)" % (u, s["EXP"][u], s["IMP"][u], s["BAL_RT"][u], s["BAL_RT"][u] / 365))
    g_com = dict(id="ue-china-comercio", titulo="Comércio da União Europeia com a China",
                 subtitulo="Acumulado em 12 meses, em € bilhões, desde %s; China sem Hong Kong; %s: saldo de %s€ %s bi"
                           % (cf.rot_mes(min(s["BAL_RT"])), cf.rot_mes(u), "-" if s["BAL_RT"][u] < 0 else "",
                              cf.br(abs(s["BAL_RT"][u]), 0)),
                 unidade="eur-bi", fonte="Eurostat (comércio internacional por CUCI) e FtM",
                 series=[linha("Exportação para a China", AZUL, s["EXP"], 1, largura=3),
                         linha("Importação da China", VERMELHO, s["IMP"], 1, largura=3),
                         linha("Saldo", BRANCO, s["BAL_RT"], 1)])
    time.sleep(2)

    # baterias de íon de lítio (NC 85076000) e químicos orgânicos (29) e farmacêuticos (30): fatia da China
    # nas importações da UE de fora do bloco, em valor
    def comext(produtos):
        ids, d = jstat(baixar(COMEXT_EUR + "".join("&product=" + p for p in produtos), json_=True))
        ip, ipa, it = ids.index("product"), ids.index("partner"), ids.index("time")
        out = {}
        for k, v in d.items():
            out.setdefault((k[ip], k[ipa]), {})[k[it]] = v
        return out
    ce = comext(["85076000"])
    time.sleep(2)
    ce.update(comext(["29", "30"]))
    r = {}
    for p in ("85076000", "29", "30"):
        cn, ex = soma_meses(ce[(p, "CN")]), soma_meses(ce[(p, "EXT_EU27_2020")])
        r[p] = ({k: v / 1e9 for k, v in cn.items()}, {k: 100 * cn[k] / ex[k] for k in cn if k in ex})
        conferir(all(0 <= x <= 100 for x in r[p][1].values()), "Comext %s: fatia fora de 0 a 100" % p)
        u = max(r[p][1])
        print("  Comext %s, 12 meses até %s: China € %.1f bi, %.1f%% das importações de fora da UE" % (p, u, r[p][0][u], r[p][1][u]))
    u = max(r["85076000"][1])
    g_bat = dict(id="ue-baterias-china", titulo="Importação de baterias de íon de lítio da China pela União Europeia",
                 subtitulo="NC 85076000, acumulado em 12 meses, desde %s; %s: China com %s das importações de fora da UE"
                           % (cf.rot_mes(min(r["85076000"][1])), cf.rot_mes(u), pct(r["85076000"][1][u])),
                 fonte="Eurostat (Comext) e FtM",
                 variantes=[dict(rot="% das importações de fora da UE", unidade="pct1",
                                 series=[linha("China", VERMELHO, r["85076000"][1], 1)]),
                            dict(rot="em € bilhões", unidade="eur-bi", series=[linha("China", VERMELHO, r["85076000"][0], 1)])])
    u = max(r["29"][1])
    g_quim = dict(id="ue-quimicos-china", titulo="Importação de químicos orgânicos e farmacêuticos da China pela União Europeia",
                  subtitulo="Capítulos 29 e 30 da NC, acumulado em 12 meses; %s: químicos orgânicos %s e farmacêuticos %s "
                            "das importações de fora da UE" % (cf.rot_mes(u), pct(r["29"][1][u]), pct(r["30"][1][u])),
                  fonte="Eurostat (Comext) e FtM",
                  variantes=[dict(rot="% das importações de fora da UE", unidade="pct1",
                                  series=[linha("Químicos orgânicos (29)", AZUL, r["29"][1], 1),
                                          linha("Farmacêuticos (30)", VERMELHO, r["30"][1], 1)]),
                             dict(rot="em € bilhões", unidade="eur-bi",
                                  series=[linha("Químicos orgânicos (29)", AZUL, r["29"][0], 1),
                                          linha("Farmacêuticos (30)", VERMELHO, r["30"][0], 1)])])
    time.sleep(2)

    # emprego na indústria de transformação (contas nacionais, com ajuste sazonal), 2019 = 100
    ids, d = jstat(baixar(ESTAT + "namq_10_a10_e?format=JSON&lang=en&geo=EU27_2020" + "".join("&geo=" + p for p, _, _, _ in PAISES_EMP)
                          + "&na_item=EMP_DC"
                          "&unit=THS_PER&nace_r2=C&nace_r2=TOTAL&s_adj=SCA", json_=True))
    ig, it, ia = ids.index("geo"), ids.index("time"), ids.index("nace_r2")
    e, tot = {}, {}
    for k, v in d.items():
        (e if k[ia] == "C" else tot).setdefault(k[ig], {})[trim(k[it])] = v
    ind = {}
    # França, Polônia e Tchéquia não publicam esse corte com ajuste sazonal e de calendário no Eurostat
    print("  emprego industrial (Eurostat): países com dados %s" % sorted(e))
    conferir(all(x in e for x in ["EU27_2020"] + [p for p, _, _, _ in PAISES_EMP]),
             "Eurostat: falta emprego industrial de %s" % [p for p, _, _, _ in PAISES_EMP if p not in e])
    for g in ["EU27_2020"] + [p for p, _, _, _ in PAISES_EMP]:
        base = [e[g]["2019-%02d" % m] for m in (3, 6, 9, 12)]
        ind[g] = {q: 100 * x / (sum(base) / 4) for q, x in e[g].items() if q >= "2000-03"}
    # fatia da indústria no emprego total do mesmo país, mesmo trimestre e mesmo ajuste
    fat, mil = {}, {}
    for g in ind:
        conferir(g in tot, "Eurostat: sem emprego total de %s" % g)
        fat[g] = {q: 100 * x / tot[g][q] for q, x in e[g].items() if q >= "2000-03" and tot[g].get(q)}
        mil[g] = {q: x for q, x in e[g].items() if q >= "2000-03"}
        conferir(all(0 < x < 50 for x in fat[g].values()), "Eurostat: fatia da indústria fora de 0 a 50%% em %s" % g)
    u = max(ind["EU27_2020"])
    print("  emprego industrial (Eurostat) %s, 2019 = 100: UE %.0f mil (%.1f%% do total); %s"
          % (u, e["EU27_2020"][u], fat["EU27_2020"][u],
             ", ".join("%s %.1f, %.0f mil, %.1f%%" % (g, ind[g][u], mil[g][u], fat[g][u]) for g in ind if u in ind[g])))
    # a UE soma os países: a indústria da UE tem de ser maior que a soma dos países do gráfico
    conferir(all(mil["EU27_2020"][q] > sum(mil[g].get(q, 0) for g, _, _, _ in PAISES_EMP) for q in mil["EU27_2020"]),
             "Eurostat: emprego industrial da UE menor que a soma dos países")

    def series_emp(dd, casas):
        return ([linha("União Europeia", BRANCO, dd["EU27_2020"], casas)]
                + [linha(n, c, dd[g], casas, largura=3, **({} if vis else {"oculta": True})) for g, n, c, vis in PAISES_EMP])
    g_emp = dict(id="ue-emprego-industria", titulo="Emprego na indústria de transformação na União Europeia e em países do bloco",
                 escolherSeries=True,
                 nota="Só entram países com a série com ajuste sazonal e de calendário no Eurostat; França, Polônia e Tchéquia não têm.",
                 subtitulo="Trimestral, com ajuste sazonal, desde 2000; %s: UE com %s milhões de pessoas, %s do emprego total"
                           % (rot_tri(u), cf.br(mil["EU27_2020"][u] / 1000, 1), pct(fat["EU27_2020"][u])),
                 buracoMax=3, fonte="Eurostat (contas nacionais, emprego por atividade) e FtM",
                 variantes=[dict(rot="% do emprego total", unidade="pct1", series=series_emp(fat, 1)),
                            dict(rot="em milhares de pessoas", unidade="mil", series=series_emp(mil, 0)),
                            dict(rot="índice, média de 2019 = 100", unidade="ind", series=series_emp(ind, 1))])
    return g_com, g_bat, g_quim, g_emp


# ---------------------------------------------------------------- montagem

def main():
    pib, pib_q = pib_uk()
    time.sleep(3)
    fx, fx_q = cambio()
    g_uk = graficos_bp_uk(pib_q, fx_q)
    pink = pink_china()
    g_bp = graficos_bp(pink, pib, fx)
    g_car = grafico_carros()
    g_va = graficos_va()
    g_ukimp = graficos_uk_importacao()
    g_hs87 = grafico_hs87_uk()
    saldo_cn, g_com, g_tot, g_cn = grafico_china()
    g_parc = graficos_parceiros_china()
    g_bpcn, cc_cn = graficos_bp_china()
    g_sup = grafico_superavit_mundo(saldo_cn, cc_cn)
    g_veic = grafico_veiculos()
    g_fx = grafico_cambio_china(saldo_cn)
    g_ppc = grafico_ppc_china()
    g_reer = grafico_cambio_real_china()
    g_ymo = grafico_yuan_moedas()
    g_int = grafico_intervencao_china()
    g_eua = grafico_importacoes_eua()
    g_ide = graficos_ide()
    g_abs = graficos_absorcao()
    g_expm = grafico_exportacoes_mundo()
    g_bce = figuras_bce()
    g_ue = graficos_ue()
    g_uecar = grafico_ue_carros()
    g_cuci7 = grafico_cuci7(pib_q)
    g_pibcn = grafico_pib_china()
    todos = (g_uk + g_bp + [g_car, g_ukimp[0], g_ukimp[1], g_hs87, g_ukimp[2]] + g_va
             + [g_ue[0], g_uecar, g_cuci7, g_ue[1], g_ue[2], g_ue[3]]
             + [g_pibcn, g_com, g_tot, g_cn, g_sup] + g_parc + g_bpcn + [g_veic, g_eua, g_ppc, g_fx, g_reer, g_ymo, g_int] + g_ide + g_abs + [g_expm] + g_bce)
    ids = [g["id"] for g in todos]
    conferir(len(ids) == len(set(ids)), "ids repetidos: %s" % sorted(k for k in ids if ids.count(k) > 1))
    por_id = {g["id"]: g for g in todos}
    # país = divisória ("parte"); dentro dele, uma seção por categoria, na ordem desta lista
    CATEGORIAS = [
        ("Reino Unido", [
            ("Balanço de pagamentos", ["uk-bp", "uk-cc-componentes", "uk-conta-financeira", "uk-china-cc", "uk-china-fluxos"]),
            ("Carros, veículos e baterias", ["uk-carros", "uk-carros-origem", "uk-carros-china-alemanha",
                                             "china-uk-veiculos-hs87", "uk-baterias-origem"]),
            ("Valor adicionado por setor", ["uk-va-setores", "uk-va-setores-tempo"])]),
        ("União Europeia", [
            ("Comércio", ["ue-china-comercio", "ue-uk-saldo-cuci7", "ue-carros-china", "ue-baterias-china", "ue-quimicos-china"]),
            ("Semelhança das exportações com a China", ["ue-bce-similaridade-china", "ue-bce-similaridade-setores"]),
            ("Emprego na indústria", ["ue-emprego-industria"])]),
        ("China", [
            ("PIB, indústria e consumo", ["china-pib-demanda", "china-industria-consumo", "china-consumo-pib"]),
            ("Comércio", ["mundo-exportacoes-paises", "china-comercio-total", "china-saldo-total-eua-ue", "china-balanca-parceiros",
                          "china-superavit-pib-mundo", "china-saldo-parceiros", "china-variacao-parceiros",
                          "china-veiculos", "eua-importacoes-china"]),
            ("Balanço de pagamentos", ["china-bp", "china-bp-saldo", "china-cc-componentes", "china-conta-financeira",
                                       "china-outros-investimentos", "china-pii"]),
            ("Câmbio", ["china-ppc-relativa", "china-cambio-setser", "china-cambio-real", "china-yuan-moedas",
                        "china-intervencao"]),
            ("Investimento direto no exterior", ["china-ied-destinos", "china-ied-paises", "china-ied-setores"])]),
    ]
    secoes = []
    for pais, cats in CATEGORIAS:
        for i, (cat, lista) in enumerate(cats):
            sec = dict(titulo=cat, texto="", fontes=[], figuras=[], graficos=[por_id.pop(k) for k in lista])
            if i == 0:
                sec["parte"] = pais
            secoes.append(sec)
    conferir(not por_id, "gráficos sem categoria: %s" % sorted(por_id))
    for sec in secoes:
        for g in sec["graficos"]:
            achatar(g)
            g["apresentarDaqui"] = True
            if g.get("tipo") != "figura":
                g.setdefault("eixo", {})["folga"] = True   # um passo a mais quando a série encosta no limite
    print("%d gráficos: %s" % (len(ids), ", ".join(ids)))
    doc = dict(assunto="China Shock 2.0", grupo="Análise de Cenário",
               fonte="ONS, HMRC, SMMT, Sefton e Weale (ESCoE), NBS, Alfândega da China (GACC), SAFE, CFETS, MOFCOM, Eurostat, OCDE, "
                     "FMI, BIS, Census Bureau, BLS e Federal Reserve via FRED, Banco Mundial, OMC, BCE, CFR e FtM",
               referencia=max(k for k, _ in g_com["series"][0]["dados"]), atualizado=datetime.date.today().isoformat(),
               formato="artigo", secoes=secoes)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    print("gravado %s" % SAIDA)


if __name__ == "__main__":
    main()
