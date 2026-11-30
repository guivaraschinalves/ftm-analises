#!/usr/bin/env python3
"""
Gasto público em % do PIB contra o PIB per capita, 2026 (um ponto por país,
tamanho da bolha pelo PIB em PPC, com a reta de mínimos quadrados). Refaz o gráfico do
Our World in Data ("Government spending as share of GDP vs. GDP per capita",
2022) com os dados de 2026. Gera dados/gasto-publico.json. Só biblioteca padrão.
Rodado à mão. Página própria: gasto-publico.html.

Pedido dele em 25/11/2026.

DE ONDE VEM CADA COISA (FMI, World Economic Outlook, API SDMX 3.0 do portal
de dados do FMI, dataflow IMF.RES/WEO; a edição vem no atributo de cada série)

  - GGX_NGDP: despesa total do governo geral, % do PIB (inclui juros), a
    mesma medida do gráfico do OWID, que também usa o FMI.
  - PPPPC: PIB per capita em paridade de poder de compra, dólares
    internacionais correntes. O OWID usava o Maddison (dólares de 2011), que
    não chega a 2026; por isso a escala do eixo X não é a mesma do original.
  - PPPGDP: PIB em PPC, dólares internacionais correntes (tamanho da bolha).
  - LP: população (corte de 1 milhão de habitantes e dica).
  - 2026 é estimativa do FMI na edição corrente do WEO, não dado fechado.

CONFERÊNCIAS QUE ABORTAM
  - GGX_NGDP = GGX / NGDP × 100 em cada país e ano (≤ 0,05 p.p.); exceções
    em TOL_GGX (países de ano fiscal, Venezuela e Polônia).
  - PPPPC = PPPGDP / LP em cada país (≤ 0,5%).
  - Amostra de pelo menos 150 países e Brasil presente.

O GASTO AO LONGO DO TEMPO (seção nova, 25/11/2026)

  - Gasto total, 1830 em diante: Our World in Data (historical-gov-spending-gdp),
    que junta o "Public Finances in Modern History" e o WEO do FMI. É uma
    safra anterior do FMI: de 2011 a 2019 fica a até 1,5 p.p. do WEO atual
    (conferência que aborta), mas nos anos 1990 e 2000 o Reino Unido chega a
    7 p.p. de diferença. Por isso o OWID só entra na série longa; a
    decomposição usa o WEO atual.
  - Consumo e investimento do governo geral: contas nacionais da OCDE
    (DSD_NASEC10@DF_TABLE12, setor S13, P3 = despesa de consumo final, P51G =
    formação bruta de capital fixo), em moeda local, divididos pelo PIB nominal
    do Banco Mundial (NY.GDP.MKTP.CN). Conferência: P3/PIB contra a série
    pronta do Banco Mundial (NE.CON.GOVT.ZS), ≤ 1 p.p. (o Reino Unido difere
    0,9 p.p. no começo dos anos 1990 por revisão).
  - Demais despesas = gasto total do WEO menos consumo menos investimento:
    transferências, juros, subsídios e outras. O total da OCDE (OTE) não serve
    de teto: para o Brasil passa de 60% do PIB, contra uns 48% do FMI.
    Conferência: o resto não pode ser negativo.
  - China só a partir de 2008 (INICIO_COMP).
  - Brasil só vai até 2020 (o último ano com investimento do governo na
    OCDE); Japão começa em 2005, Alemanha em 1995, Reino Unido em 1990.

CRÉDITO AO SETOR NÃO FINANCEIRO (seção nova, 26/11/2026)

  - BIS, "Credit to the non-financial sector" (WS_TC, API v1), trimestral, em
    % do PIB, credor = todos os setores, ajustado a quebras. Tomadores: G
    (governo geral), H (famílias e ISFLSF), N (empresas não financeiras), P
    (setor privado não financeiro = H + N) e C (setor não financeiro = G + P).
  - O total do BIS usa o governo a valor de mercado quando há essa série e a
    valor nominal quando não há; aqui o governo segue a mesma regra, para as
    partes somarem o total. Conferências: P = H + N e C = G + H + N (≤ 0,3 p.p.
    do PIB) em cada país; só países (sem agregados) e todos no mesmo trimestre.
  - O "crédito ao governo" do BIS é a dívida do governo geral (títulos e
    empréstimos, com qualquer credor), não só crédito bancário; pode diferir da
    dívida bruta publicada por cada país.

APOSENTADORIAS (seção nova, 26/11/2026)

  - OCDE, Pensions at a Glance: taxa bruta de reposição (GPRR100, homens, regimes
    obrigatórios) da API (DSD_PAG@DF_PRR, só a edição corrente) e idade futura de
    aposentadoria (DF_DPS, FRPLF22). As edições anteriores ficam em PRR_EDICOES.
  - Conferência: as médias da OCDE (38) e da UE (27) refeitas como média simples
    dos membros batem com as publicadas (≤ 0,1 p.p.).

A reta: gasto (% do PIB) = a + b · log10(PIB per capita), mínimos quadrados
sem ponderação (cada país conta um). Como o eixo X é logarítmico, ela sai reta.

Os nomes dos países em português foram gerados uma vez pela tabela CLDR
(Intl.DisplayNames, pt-BR) a partir do código ISO; trocar só se o FMI mudar
a lista de países.
"""
import datetime
import json
import math
import os
import sys
import time
import urllib.request
import zipfile
import io
import re
import xml.etree.ElementTree as ET

RAIZ = os.path.join(os.path.dirname(__file__), "..")
SAIDA = os.path.join(RAIZ, "dados", "gasto-publico.json")
API = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.RES/WEO/+/"
API_GFS = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/GFS_SOO/+/"
API_ICSD = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.FAD/ICSD/+/"
WB_PAISES = "https://api.worldbank.org/v2/country?format=json&per_page=400"
UA = {"User-Agent": "ftm-analises"}
ANO = "2026"
DESTAQUE = "BRA"
ANO_INI = "2001"   # o primeiro ano com Brasil e EUA no WEO (GGX_NGDP)
ANO_GFS_INI, ANO_GFS_FIM, ANO_GFS_PADRAO = "2010", "2024", "2023"
ANO_ICSD_INI, ANO_ICSD_FIM = "2001", "2019"
# países com o nome escrito ao lado da bolha na visão global (os demais só na dica;
# ao filtrar uma região, o motor rotula todos os países que couberem sem sobreposição)
ROTULADOS = ["USA", "CHN", "IND", "FRA", "DEU", "GBR", "ARG", "CHL", "COL", "MEX", "PER", "URY",
             "JPN", "KOR", "NGA", "SGP", "NOR", "IRL", "RUS", "ZAF", "RWA", "VEN"]
REGIOES_DISP = [
    dict(id="todas", rot="Todas"),
    dict(id="latam", rot="América Latina"),
    dict(id="eur", rot="Europa e Ásia Central"),
    dict(id="asia", rot="Ásia e Pacífico"),
    dict(id="mena", rot="Oriente Médio e N. África"),
    dict(id="afr", rot="África Subsaariana"),
    dict(id="ocde", rot="OCDE"),
]
# IBGE (Contas Nacionais) para completar o Brasil depois do último ano da OCDE: consumo do governo
# pela tabela sinótica 5 (até o último ano do SCN) e investimento do governo geral (S.13, P.51) pelas
# Contas Econômicas Integradas, publicadas até a edição de 2021. As duas são a mesma fonte da OCDE.
IBGE_FTP = "https://ftp.ibge.gov.br/Contas_Nacionais/Sistema_de_Contas_Nacionais/"
IBGE_TAB05 = IBGE_FTP + "2024/tabelas_ods/sinoticas/tab05.ods"
IBGE_CEI = IBGE_FTP + "2021/tabelas_ods/contas_economicas_integradas/contas_economicas_integradas_2000a2021.zip"
# Conta Intermediária de Governo (CIG) do IBGE: investimento do governo geral (P.51) até o ano mais recente,
# montado a partir dos registros fiscais; mede menos que as Contas Nacionais e por isso entra encadeada
IBGE_CIG = "https://ftp.ibge.gov.br/Contas_Nacionais/Financas_Publicas_e_Conta_Intermediaria_de_Governo/%s/CIG_%s.ods"
CIG_INI = 2016
# Política industrial: Juhász, Lane, Oehlsen e Pérez (2025), "Measuring Industrial Policy: A Text-Based
# Approach", medidas do Global Trade Alert classificadas por um modelo BERT (D_IP_bert_3 = 1).
JLOP = "https://raw.githubusercontent.com/industrialpolicygroup/IndustrialPolicyData/main/data/JLOP_2025.xlsx"
ANO_PI_X = "2025"   # PIB per capita do eixo X (como no gráfico de referência)
# nome do país na base -> ISO3; só medidas de um único país (as conjuntas, com "&", ficam fora)
JLOP_ISO = {
    "Algeria": "DZA", "Angola": "AGO", "Argentina": "ARG", "Armenia": "ARM", "Australia": "AUS", "Austria": "AUT",
    "Azerbaijan": "AZE", "Bangladesh": "BGD", "Belarus": "BLR", "Belgium": "BEL", "Bolivia": "BOL",
    "Bosnia & Herzegovina": "BIH", "Botswana": "BWA", "Brazil": "BRA", "Bulgaria": "BGR", "Cambodia": "KHM",
    "Canada": "CAN", "Chile": "CHL", "China": "CHN", "Colombia": "COL", "Congo": "COG", "Croatia": "HRV",
    "Cyprus": "CYP", "Czechia": "CZE", "Denmark": "DNK", "DR Congo": "COD", "Ecuador": "ECU", "Egypt": "EGY",
    "Estonia": "EST", "Ethiopia": "ETH", "Faroe Islands": "FRO", "Finland": "FIN", "France": "FRA", "Gabon": "GAB",
    "Germany": "DEU", "Ghana": "GHA", "Greece": "GRC", "Hong Kong": "HKG", "Hungary": "HUN", "Iceland": "ISL",
    "India": "IND", "Indonesia": "IDN", "Iran": "IRN", "Ireland": "IRL", "Israel": "ISR", "Italy": "ITA",
    "Jamaica": "JAM", "Japan": "JPN", "Jordan": "JOR", "Kazakhstan": "KAZ", "Kenya": "KEN", "Latvia": "LVA",
    "Lithuania": "LTU", "Luxembourg": "LUX", "Malaysia": "MYS", "Malta": "MLT", "Mexico": "MEX", "Moldova": "MDA",
    "Montenegro": "MNE", "Morocco": "MAR", "Mozambique": "MOZ", "Myanmar": "MMR", "Nepal": "NPL",
    "Netherlands": "NLD", "New Zealand": "NZL", "Nigeria": "NGA", "North Macedonia": "MKD", "Norway": "NOR",
    "Oman": "OMN", "Pakistan": "PAK", "Panama": "PAN", "Peru": "PER", "Philippines": "PHL", "Poland": "POL",
    "Portugal": "PRT", "Puerto Rico": "PRI", "Qatar": "QAT", "Republic of Korea": "KOR", "Romania": "ROU",
    "Russia": "RUS", "Rwanda": "RWA", "Saudi Arabia": "SAU", "Serbia": "SRB", "Singapore": "SGP",
    "Slovakia": "SVK", "Slovenia": "SVN", "South Africa": "ZAF", "Spain": "ESP", "Sri Lanka": "LKA",
    "Sweden": "SWE", "Switzerland": "CHE", "Taiwan": "TWN", "Tanzania": "TZA", "Thailand": "THA",
    "Tunisia": "TUN", "Turkey": "TUR", "Ukraine": "UKR", "United Arab Emirates": "ARE", "United Kingdom": "GBR",
    "United States of America": "USA", "Uzbekistan": "UZB", "Venezuela": "VEN", "Vietnam": "VNM",
    "Zimbabwe": "ZWE",
}
# blocos e organismos multilaterais: não são um país e ficam fora da contagem nacional
JLOP_FORA = {"Afreximbank", "African Development Bank", "EC", "EU", "East African Community",
             "Eurasian Development Bank", "Eurasian Economic Union", "SACU"}
# BRICS (membros plenos e a Arábia Saudita, listada pelo bloco) e a Turquia, como no gráfico de referência
BRICS_TUR = {"BRA", "RUS", "IND", "CHN", "ZAF", "EGY", "ETH", "IRN", "ARE", "IDN", "SAU", "TUR"}
# três economias do WEO que não vêm com região na tabela de países do Banco Mundial
REG_EXTRA = {"KOS": "eur", "TWN": "asia", "WBG": "mena"}
OWID = "https://ourworldindata.org/grapher/historical-gov-spending-gdp.csv?v=1&csvType=full&useColumnShortNames=true"
OCDE = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.NAD,DSD_NASEC10@DF_TABLE12,/"
WB = "https://api.worldbank.org/v2/country/%s/indicator/%s?format=json&per_page=5000&date=1950:2030"
# os seis países do gráfico do OWID, na ordem da legenda; o Brasil é a série principal
HIST = [("BRA", "Brasil"), ("DEU", "Alemanha"), ("GBR", "Reino Unido"), ("JPN", "Japão"),
        ("USA", "Estados Unidos"), ("CHN", "China")]
AZUL, VERDE, AZUL_CLARO, AMARELO = "#4F81BD", "#9BBB59", "#8EB4E3", "#FFFF00"
COR_HIST = {"BRA": "#FFFFFF", "DEU": "#4F81BD", "GBR": "#8EB4E3", "JPN": "#9BBB59", "USA": "#C0504D",
            "CHN": "#FFFF00"}
# Antes de 2008 o total do WEO para a China cobre só parte do governo geral (salta de
# 17,9% para 22,1% do PIB em 2008): consumo e investimento das contas nacionais passam
# do total e o resto sairia negativo. A decomposição da China começa em 2008.
INICIO_COMP = {"CHN": "2008"}
BIS = "https://stats.bis.org/api/v1/data/WS_TC/Q..C+G+H+N+P.A..770.A?format=csv&startPeriod=%s"
# nomes dos países do BIS (WS_TC), gerados uma vez pela tabela CLDR pt-BR a partir do código ISO
NOMES_BIS = {"AR": "Argentina", "AT": "Áustria", "AU": "Austrália", "BE": "Bélgica", "BR": "Brasil", "CA": "Canadá",
             "CH": "Suíça", "CL": "Chile", "CN": "China", "CO": "Colômbia", "CZ": "Tchéquia", "DE": "Alemanha",
             "DK": "Dinamarca", "ES": "Espanha", "FI": "Finlândia", "FR": "França", "GB": "Reino Unido",
             "GR": "Grécia", "HK": "Hong Kong", "HU": "Hungria", "ID": "Indonésia", "IE": "Irlanda",
             "IL": "Israel", "IN": "Índia", "IT": "Itália", "JP": "Japão", "KR": "Coreia do Sul",
             "LU": "Luxemburgo", "MX": "México", "MY": "Malásia", "NL": "Países Baixos", "NO": "Noruega",
             "NZ": "Nova Zelândia", "PL": "Polônia", "PT": "Portugal", "RU": "Rússia", "SA": "Arábia Saudita",
             "SE": "Suécia", "SG": "Singapura", "TH": "Tailândia", "TR": "Turquia", "US": "Estados Unidos",
             "ZA": "África do Sul"}
TOP_CREDITO = 20
OCDE_PRR = ("https://sdmx.oecd.org/public/rest/data/OECD.ELS.SPD,DSD_PAG@DF_PRR,/"
            "all?format=csvfilewithlabels")
OCDE_DPS = ("https://sdmx.oecd.org/public/rest/data/OECD.ELS.SPD,DSD_PAG@DF_DPS,/"
            "all?format=csvfilewithlabels")
# Taxa bruta de reposição da aposentadoria, homem com salário médio, regimes obrigatórios, nas
# edições anteriores do Pensions at a Glance (a API da OCDE só tem a edição corrente). Extraídas
# em 26/11/2026 por código das tabelas oficiais: PDFs de 2011 a 2021 (tabela "Gross pension
# replacement rates by earnings", coluna 1,0 vez o salário médio, homens) e página HTML de 2023;
# 2019 e 2021 conferidos PDF x HTML sem diferença. Trocar só se a OCDE corrigir uma edição antiga.
# Média da OCDE: OECD34 até 2015 e todos os membros depois; UE: EU27 ou EU28, conforme a edição.
PRR_EDICOES = {
    "2011": dict(BRA=85.9, CHN=77.9, ESP=81.2, ITA=64.5, FRA=49.1, GBR=31.9, USA=39.4, JPN=34.5, OECD=57.3, EU=61.6, media_ocde="OECD34", media_ue="EU27", tabela="II.2"),
    "2013": dict(BRA=57.5, CHN=77.9, ESP=73.9, ITA=71.2, FRA=58.8, GBR=32.6, USA=38.3, JPN=35.6, OECD=54.4, EU=58.0, media_ocde="OECD34", media_ue="EU27", tabela="4.1"),
    "2015": dict(BRA=69.5, CHN=74.0, ESP=82.1, ITA=69.5, FRA=55.4, GBR=21.6, USA=35.2, JPN=35.1, OECD=52.9, EU=59.0, media_ocde="OECD34", media_ue="EU28", tabela="6.1"),
    "2017": dict(BRA=69.5, CHN=76.0, ESP=72.3, ITA=83.1, FRA=60.5, GBR=22.1, USA=38.3, JPN=34.6, OECD=52.9, EU=58.3, media_ocde="OECD", media_ue="EU28", tabela="4.2"),
    "2019": dict(BRA=58.9, CHN=71.6, ESP=72.3, ITA=79.5, FRA=60.1, GBR=21.7, USA=39.4, JPN=32.0, OECD=49.0, EU=52.0, media_ocde="OECD", media_ue="EU28", tabela="5.1"),
    "2021": dict(BRA=88.4, CHN=71.6, ESP=73.9, ITA=74.6, FRA=60.2, GBR=49.0, USA=39.2, JPN=32.4, OECD=51.8, EU=53.4, media_ocde="OECD", media_ue="EU27", tabela="4.1"),
    "2023": dict(BRA=88.4, CHN=68.3, ESP=80.4, ITA=76.1, FRA=57.6, GBR=41.9, USA=39.1, JPN=32.4, OECD=50.7, EU=54.8, media_ocde="OECD", media_ue="EU27", tabela="4.1"),
}
PRR_PAISES = [("BRA", "Brasil"), ("CHN", "China"), ("ESP", "Espanha"), ("ITA", "Itália"), ("FRA", "França"),
              ("GBR", "Reino Unido"), ("USA", "Estados Unidos"), ("JPN", "Japão")]
PRR_COR = {"BRA": "#FFFFFF", "CHN": "#FFFF00", "ESP": "#C0504D", "ITA": "#9BBB59", "FRA": "#4F81BD",
           "GBR": "#8EB4E3", "USA": "#1F497D", "JPN": "#632523"}
# os 26 países do gráfico do Financial Times (fonte: OCDE), para a versão "seleção"
PRR_FT = ["BRA", "CHN", "ESP", "GRC", "NLD", "AUT", "DNK", "PRT", "ITA", "TUR", "FIN", "FRA", "HUN", "NOR", "GBR",
          "BEL", "CHE", "DEU", "AUS", "USA", "NZL", "CAN", "JPN", "POL", "IRL", "ZAF"]
MEMBROS_OCDE = ["AUS", "AUT", "BEL", "CAN", "CHL", "COL", "CRI", "CZE", "DNK", "EST", "FIN", "FRA", "DEU", "GRC", "HUN",
                "ISL", "IRL", "ISR", "ITA", "JPN", "KOR", "LVA", "LTU", "LUX", "MEX", "NLD", "NZL", "NOR", "POL", "PRT",
                "SVK", "SVN", "ESP", "SWE", "CHE", "TUR", "GBR", "USA"]
MEMBROS_UE = ["AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA", "DEU", "GRC", "HUN", "IRL", "ITA",
              "LVA", "LTU", "LUX", "MLT", "NLD", "POL", "PRT", "ROU", "SVK", "SVN", "ESP", "SWE"]
# GGX_NGDP x GGX / NGDP: tolerância por país (p.p.), de 2001 a 2026 no WEO de set/2026.
# Ano fiscal: o FMI divide pelo PIB do ano fiscal (diferença de até 4,2 p.p., Dominica).
# Venezuela: na hiperinflação o FMI usa outra base de PIB (até 7,9 p.p.). Polônia: 0,17 p.p.
ANO_FISCAL = {"BHS", "BRB", "BWA", "DMA", "FJI", "HKG", "JAM", "LBR", "LCA", "MUS", "SGP", "SWZ", "THA", "TTO"}
TOL_GGX = dict({c: 5.0 for c in ANO_FISCAL}, VEN=10.0, POL=0.25)
VERMELHO, BRANCO, CINZA = "#C0504D", "#FFFFFF", "#8a8a86"

NOMES = {
    "AFG": "Afeganistão", "ECU": "Equador", "ERI": "Eritreia", "LBN": "Líbano", "SEN": "Senegal", "SYR": "Síria",
    "VEN": "Venezuela", "WBG": "Cisjordânia e Gaza",
    "ABW": "Aruba", "AGO": "Angola", "ALB": "Albânia", "AND": "Andorra", "ARE": "Emirados Árabes Unidos",
    "ARG": "Argentina", "ARM": "Armênia", "ATG": "Antígua e Barbuda", "AUS": "Austrália", "AUT": "Áustria",
    "AZE": "Azerbaijão", "BDI": "Burundi", "BEL": "Bélgica", "BEN": "Benin", "BFA": "Burquina Faso",
    "BGD": "Bangladesh", "BGR": "Bulgária", "BHR": "Barein", "BHS": "Bahamas", "BIH": "Bósnia e Herzegovina",
    "BLR": "Bielorrússia", "BLZ": "Belize", "BOL": "Bolívia", "BRA": "Brasil", "BRB": "Barbados",
    "BRN": "Brunei", "BTN": "Butão", "BWA": "Botsuana", "CAF": "República Centro-Africana", "CAN": "Canadá",
    "CHE": "Suíça", "CHL": "Chile", "CHN": "China", "CIV": "Costa do Marfim", "CMR": "Camarões",
    "COD": "Congo - Kinshasa", "COG": "República do Congo", "COL": "Colômbia", "COM": "Comores",
    "CPV": "Cabo Verde", "CRI": "Costa Rica", "CYP": "Chipre", "CZE": "Tchéquia", "DEU": "Alemanha",
    "DJI": "Djibuti", "DMA": "Dominica", "DNK": "Dinamarca", "DOM": "República Dominicana", "DZA": "Argélia",
    "EGY": "Egito", "ESP": "Espanha", "EST": "Estônia", "ETH": "Etiópia", "FIN": "Finlândia", "FJI": "Fiji",
    "FRA": "França", "FSM": "Micronésia", "GAB": "Gabão", "GBR": "Reino Unido", "GEO": "Geórgia",
    "GHA": "Gana", "GIN": "Guiné", "GMB": "Gâmbia", "GNB": "Guiné-Bissau", "GNQ": "Guiné Equatorial",
    "GRC": "Grécia", "GRD": "Granada", "GTM": "Guatemala", "GUY": "Guiana", "HKG": "Hong Kong, RAE da China",
    "HND": "Honduras", "HRV": "Croácia", "HTI": "Haiti", "HUN": "Hungria", "IDN": "Indonésia", "IND": "Índia",
    "IRL": "Irlanda", "IRN": "Irã", "IRQ": "Iraque", "ISL": "Islândia", "ISR": "Israel", "ITA": "Itália",
    "JAM": "Jamaica", "JOR": "Jordânia", "JPN": "Japão", "KAZ": "Cazaquistão", "KEN": "Quênia",
    "KGZ": "Quirguistão", "KHM": "Camboja", "KIR": "Quiribati", "KNA": "São Cristóvão e Névis",
    "KOR": "Coreia do Sul", "KOS": "Kosovo", "KWT": "Kuwait", "LAO": "Laos", "LBR": "Libéria", "LBY": "Líbia",
    "LCA": "Santa Lúcia", "LIE": "Liechtenstein", "LKA": "Sri Lanka", "LSO": "Lesoto", "LTU": "Lituânia",
    "LUX": "Luxemburgo", "LVA": "Letônia", "MAC": "Macau, RAE da China", "MAR": "Marrocos", "MDA": "Moldávia",
    "MDG": "Madagascar", "MDV": "Maldivas", "MEX": "México", "MHL": "Ilhas Marshall",
    "MKD": "Macedônia do Norte", "MLI": "Mali", "MLT": "Malta", "MMR": "Mianmar (Birmânia)",
    "MNE": "Montenegro", "MNG": "Mongólia", "MOZ": "Moçambique", "MRT": "Mauritânia", "MUS": "Maurício",
    "MWI": "Malaui", "MYS": "Malásia", "NAM": "Namíbia", "NER": "Níger", "NGA": "Nigéria", "NIC": "Nicarágua",
    "NLD": "Países Baixos", "NOR": "Noruega", "NPL": "Nepal", "NRU": "Nauru", "NZL": "Nova Zelândia",
    "OMN": "Omã", "PAK": "Paquistão", "PAN": "Panamá", "PER": "Peru", "PHL": "Filipinas", "PLW": "Palau",
    "PNG": "Papua-Nova Guiné", "POL": "Polônia", "PRI": "Porto Rico", "PRT": "Portugal", "PRY": "Paraguai",
    "QAT": "Catar", "ROU": "Romênia", "RUS": "Rússia", "RWA": "Ruanda", "SAU": "Arábia Saudita",
    "SDN": "Sudão", "SGP": "Singapura", "SLB": "Ilhas Salomão", "SLE": "Serra Leoa", "SLV": "El Salvador",
    "SMR": "San Marino", "SOM": "Somália", "SRB": "Sérvia", "SSD": "Sudão do Sul",
    "STP": "São Tomé e Príncipe", "SUR": "Suriname", "SVK": "Eslováquia", "SVN": "Eslovênia", "SWE": "Suécia",
    "SWZ": "Essuatíni", "SYC": "Seicheles", "TCD": "Chade", "TGO": "Togo", "THA": "Tailândia",
    "TJK": "Tadjiquistão", "TKM": "Turcomenistão", "TLS": "Timor-Leste", "TON": "Tonga",
    "TTO": "Trinidad e Tobago", "TUN": "Tunísia", "TUR": "Turquia", "TUV": "Tuvalu", "TWN": "Taiwan",
    "TZA": "Tanzânia", "UGA": "Uganda", "UKR": "Ucrânia", "URY": "Uruguai", "USA": "Estados Unidos",
    "UZB": "Uzbequistão", "VCT": "São Vicente e Granadinas", "VNM": "Vietnã", "VUT": "Vanuatu", "WSM": "Samoa",
    "YEM": "Iêmen", "ZAF": "África do Sul", "ZMB": "Zâmbia", "ZWE": "Zimbábue",
}


def baixar(url, tentativas=4):
    ultimo = None
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
                return r.read()
        except Exception as e:                               # noqa: BLE001
            ultimo = e
            time.sleep(3 * (i + 1))
    raise RuntimeError("não deu para baixar %s: %s" % (url, ultimo))


def conferir(condicao, msg):
    if not condicao:
        raise RuntimeError("conferência falhou: " + msg)


def weo(indicador):
    """{país: {ano: valor}} de um indicador do WEO, e a edição (data da série)."""
    d = json.loads(baixar(API + "*.%s.A" % indicador))
    st = d["data"]["structures"][0]
    paises = [v["id"] for v in st["dimensions"]["series"][0]["values"]]
    anos = [v["value"] for v in st["dimensions"]["observation"][0]["values"]]
    out, edicoes = {}, set()
    for chave, s in d["data"]["dataSets"][0]["series"].items():
        pais = paises[int(chave.split(":")[0])]
        attrs = s.get("attributes") or []
        if attrs and attrs[-1]:
            edicoes.add(attrs[-1])
        obs = {}
        for i, v in s.get("observations", {}).items():
            if v and v[0] not in (None, "", "NaN"):
                obs[anos[int(i)]] = float(v[0])
        out[pais] = obs
    return out, edicoes


def _parse_imf_simples(url):
    """{país: {ano: valor}} de um dataflow SDMX 3.0 do FMI cuja dimensão 0 é o país."""
    d = json.loads(baixar(url))
    st = d["data"]["structures"][0]
    paises = [v["id"] for v in st["dimensions"]["series"][0]["values"]]
    anos = [v["value"] for v in st["dimensions"]["observation"][0]["values"]]
    out = {}
    for chave, s in d["data"]["dataSets"][0]["series"].items():
        pais = paises[int(chave.split(":")[0])]
        obs = {}
        for i, v in s.get("observations", {}).items():
            if v and v[0] not in (None, "", "NaN"):
                obs[anos[int(i)]] = float(v[0])
        if obs:
            out[pais] = obs
    return out


def gfs_soo(indicador, inicio=ANO_GFS_INI):
    """{país: {ano: valor em % do PIB}} do FMI GFS (Statement of Operations, governo geral S13)."""
    return _parse_imf_simples(API_GFS + "*.S13.*.%s.POGDP_PT.A?startPeriod=%s" % (indicador, inicio))


def icsd_serie(indicador, inicio=ANO_ICSD_INI):
    """{país: {ano: valor}} do FMI ICSD (Investment and Capital Stock Dataset)."""
    return _parse_imf_simples(API_ICSD + "*.%s.A?startPeriod=%s" % (indicador, inicio))


def ler_xlsx(conteudo):
    """Linhas da primeira planilha de um .xlsx como lista de dicts (só biblioteca padrão)."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    z = zipfile.ZipFile(io.BytesIO(conteudo))
    textos = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(ns + "si"):
            textos.append("".join(t.text or "" for t in si.iter(ns + "t")))
    planilha = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))[0]

    def coluna(ref):
        n = 0
        for ch in re.match(r"[A-Z]+", ref).group():
            n = n * 26 + ord(ch) - 64
        return n - 1
    linhas = []
    for row in ET.fromstring(z.read(planilha)).iter(ns + "row"):
        r = {}
        for c in row.iter(ns + "c"):
            v, t = c.find(ns + "v"), c.get("t")
            if t == "inlineStr":
                r[coluna(c.get("r"))] = "".join(x.text or "" for x in c.iter(ns + "t"))
            elif v is not None:
                r[coluna(c.get("r"))] = textos[int(v.text)] if t == "s" else v.text
        linhas.append(r)
    cab = [linhas[0].get(i) for i in range(max(linhas[0]) + 1)]
    return [{cab[i]: r.get(i) for i in range(len(cab))} for r in linhas[1:]]


def ler_ods(conteudo):
    """{nome da planilha: [linhas]} de um .ods (só biblioteca padrão); células vazias viram None."""
    t = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
    tx = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    of = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    raiz = ET.fromstring(zipfile.ZipFile(io.BytesIO(conteudo)).read("content.xml"))
    out = {}
    for tb in raiz.iter(t + "table"):
        linhas = []
        for row in tb.iter(t + "table-row"):
            cel = []
            for c in row:
                if c.tag not in (t + "table-cell", t + "covered-table-cell"):
                    continue
                v = c.get(of + "value")
                if v is None:
                    v = " ".join("".join(p.itertext()) for p in c.iter(tx + "p")) or None
                cel.extend([v] * min(int(c.get(t + "number-columns-repeated", "1")), 50))
            while cel and cel[-1] is None:
                cel.pop()
            if cel:
                linhas.append(cel)
        out[tb.get(t + "name")] = linhas
    return out


def carregar_ibge_br():
    """{"P3": {ano: R$}, "P51G": {ano: R$}} do governo geral do Brasil nas Contas Nacionais do IBGE."""
    out = {"P3": {}, "P51G": {}}
    # consumo do governo: tabela 5, colunas "AAAA valor corrente" (milhões de R$)
    linhas = ler_ods(baixar(IBGE_TAB05))["Plan1"]
    cab = next(l for l in linhas if any(re.match(r"\d{4} valor corrente", str(x or "")) for x in l))
    gov = next(l for l in linhas if l and str(l[0] or "").strip() == "Despesa de consumo do governo")
    desloc = len(gov) - len(cab)   # o rótulo da linha pode não ter célula no cabeçalho: alinha pela direita
    for i, h in enumerate(cab):
        m = re.match(r"(\d{4}) valor corrente", str(h or ""))
        if m:
            out["P3"][m.group(1)] = float(gov[i + desloc]) * 1e6
    # investimento do governo geral: CEI de cada ano, linha P.51, coluna S.13
    z = zipfile.ZipFile(io.BytesIO(baixar(IBGE_CEI)))
    for nome in z.namelist():
        m = re.match(r"CEI(\d{4})\.ods$", nome)
        if not m:
            continue
        cei = ler_ods(z.read(nome))["CEI"]
        cab = next(l for l in cei if any("S.13" in str(x or "") for x in l))
        col = next(i for i, x in enumerate(cab) if "S.13" in str(x or ""))
        p51 = next(l for l in cei if len(l) > 11 and l[10] == "P.51")
        conferir(p51[11] == "Formação bruta de capital fixo" and "Governo" in cab[col], "CEI %s: layout mudou" % m.group(1))
        out["P51G"][m.group(1)] = float(p51[col]) * 1e6
    conferir(len(out["P3"]) >= 20 and len(out["P51G"]) >= 20, "IBGE: séries curtas")
    return out


def carregar_cig():
    """{ano: investimento do governo geral (P.51) em R$} da Conta Intermediária de Governo, de CIG_INI ao último."""
    out, ano = {}, CIG_INI
    while True:
        try:
            conteudo = baixar(IBGE_CIG % (ano, ano), tentativas=2)
        except RuntimeError:
            break
        vals = [float(l[1]) for nome, ls in ler_ods(conteudo).items() if nome not in ("linhas", "setores")
                for l in ls if len(l) > 6 and l[5] == "P.51" and l[1] not in (None, "")]
        conferir(len(vals) >= 1, "CIG %d sem a linha P.51" % ano)
        out[str(ano)] = vals[0] * 1e6
        ano += 1
    conferir(len(out) >= 8, "CIG com poucos anos (%d)" % len(out))
    return out


def politica_industrial():
    """{iso3: número de medidas de política industrial, 2010 a 2022} e o total de linhas IP conferido."""
    linhas = ler_xlsx(baixar(JLOP))
    conferir(len(linhas) > 40000, "JLOP com poucas linhas (%d)" % len(linhas))
    conferir(len({r["MeasureID"] for r in linhas}) == len(linhas), "JLOP: MeasureID repetido")
    anos = set()
    cont, gerais, n_ip, n_conj, n_bloco = {}, {}, 0, 0, 0
    for r in linhas:
        flags = [int(float(r[k])) for k in ("D_IP_bert_3", "D_OTHER_INTENTION_bert_3", "D_NOT_ENOUGH_INFO_bert_3")]
        conferir(sum(flags) == 1, "JLOP: medida %s sem exatamente uma classe" % r["MeasureID"])
        anos.add(r["AnnouncedYear"])
        if flags[0] != 1:
            continue
        n_ip += 1
        nome = (r["CountryImposing_cleaned"] or "").strip()
        if nome in JLOP_FORA:
            n_bloco += 1
        elif "&" in nome and nome not in JLOP_ISO:
            n_conj += 1
        else:
            conferir(nome in JLOP_ISO, "JLOP: país sem código ISO: %r" % nome)
            conferir(r["firm_specific"] in ("Firm specific", "Not firm specific"),
                     "JLOP: firm_specific desconhecido: %r" % r["firm_specific"])
            c = JLOP_ISO[nome]
            cont[c] = cont.get(c, 0) + 1
            # medida geral: programa ou regra, não uma operação para uma empresa específica
            if r["firm_specific"] == "Not firm specific":
                gerais[c] = gerais.get(c, 0) + 1
    conferir(sum(cont.values()) + n_conj + n_bloco == n_ip, "JLOP: soma por país não fecha")
    return cont, gerais, n_ip, n_conj, n_bloco, min(anos), max(anos)


def regioes_wb():
    """{iso3: código de região} a partir da tabela oficial de países do Banco Mundial."""
    mapa_nome = {
        "Latin America & Caribbean": "latam",
        "Europe & Central Asia": "eur",
        "East Asia & Pacific": "asia",
        "South Asia": "asia",
        "Middle East, North Africa, Afghanistan & Pakistan": "mena",
        "Middle East & North Africa": "mena",
        "Sub-Saharan Africa": "afr",
        "North America": "na",
    }
    d = json.loads(baixar(WB_PAISES))[1]
    out = dict(REG_EXTRA)
    for r in d:
        if r["region"]["id"] != "NA":
            nome = r["region"]["value"].strip()
            conferir(nome in mapa_nome, "região do Banco Mundial desconhecida: %s" % nome)
            out[r["id"]] = mapa_nome[nome]
    return out


def carregar_owid():
    """{iso3: {ano: gasto % PIB}} do OWID (FMI histórico)."""
    import csv
    import io
    out = {}
    for r in csv.DictReader(io.StringIO(baixar(OWID).decode("utf-8"))):
        if r["code"] in dict(HIST) and r["expenditure"]:
            out.setdefault(r["code"], {})[r["year"]] = float(r["expenditure"])
    return out


def carregar_ocde():
    """{(iso3, P3|P51G): {ano: valor em moeda local}} das contas do governo geral."""
    import csv
    import io
    chave = ".".join(["A", "+".join(c for c, _ in HIST), "S13", "", "", "P51G+P3", "", "", "", "", "", "", ""])
    txt = baixar(OCDE + chave + "?startPeriod=1950&format=csvfilewithlabels").decode("utf-8")
    out = {}
    for r in csv.DictReader(io.StringIO(txt)):
        conferir(r["UNIT_MEASURE"] == "XDC" and r["ACCOUNTING_ENTRY"] == "D", "OCDE: unidade ou lançamento inesperado")
        out.setdefault((r["REF_AREA"], r["TRANSACTION"]), {})[r["TIME_PERIOD"]] = \
            float(r["OBS_VALUE"]) * 10 ** int(r["UNIT_MULT"])
    return out


def carregar_wb(indicador):
    d = json.loads(baixar(WB % (";".join(c for c, _ in HIST), indicador)))[1]
    out = {}
    for r in d:
        if r["value"] is not None:
            out.setdefault(r["countryiso3code"], {})[r["date"]] = float(r["value"])
    return out


def br(v, casas=1):
    s = "{:,.{c}f}".format(v, c=casas)
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def historico(gasto):
    """Gasto total desde 1830 (OWID) e a decomposição consumo, investimento e o resto."""
    owid = carregar_owid()
    ocde = carregar_ocde()
    pib = carregar_wb("NY.GDP.MKTP.CN")
    cons_wb = carregar_wb("NE.CON.GOVT.ZS")

    # 1) série longa do OWID e conferência contra o WEO atual (2011 a 2019)
    for c, nome in HIST:
        conferir(c in owid and len(owid[c]) >= 40, "OWID sem %s" % nome)
        for y in map(str, range(2011, 2020)):
            if y in owid[c] and y in gasto.get(c, {}):
                conferir(abs(owid[c][y] - gasto[c][y]) <= 1.5,
                         "OWID e WEO divergem em %s %s (%.2f x %.2f)" % (nome, y, owid[c][y], gasto[c][y]))
    print("  OWID, último ano:", ", ".join("%s %s %.1f%%" % (n, max(owid[c], key=int), owid[c][max(owid[c], key=int)])
                                         for c, n in HIST))
    # continuação pelo WEO atual: do último ano do OWID até ANO, pontilhada. Começa no
    # valor do próprio WEO no último ano do OWID (não no do OWID), para não criar um
    # degrau artificial entre as duas edições do FMI.
    fim_owid = max(max(owid[c], key=int) for c, _ in HIST)
    anos_weo = [str(y) for y in range(int(fim_owid), int(ANO) + 1)]
    dif = {}
    for c, nome in HIST:
        conferir(all(y in gasto.get(c, {}) for y in anos_weo), "WEO sem %s em %s" % (nome, anos_weo))
        dif[c] = owid[c][fim_owid] - gasto[c][fim_owid]
        conferir(abs(dif[c]) <= 2.5, "OWID e WEO divergem demais em %s %s (%.2f)" % (nome, fim_owid, dif[c]))
    print("  WEO %s a %s:" % (fim_owid, ANO), ", ".join("%s %.1f%% (OWID - WEO em %s: %+.2f)"
          % (n, gasto[c][ANO], fim_owid, dif[c]) for c, n in HIST))
    pior = max(HIST, key=lambda cn: abs(dif[cn[0]]))
    g_total = dict(
        id="gasto-publico-historico",
        titulo="Gasto do governo em %% do PIB, %s a %s" % (min(min(owid[c], key=int) for c, _ in HIST), ANO),
        subtitulo="Despesa total do governo em % do PIB, inclusive juros da dívida; pontilhado: FMI atual",
        unidade="%", buracoMax=12,
        fonte="FMI (Public Finances in Modern History e World Economic Outlook) via Our World in Data e FMI "
              "(World Economic Outlook)",
        nota=("Governo geral (central, estados, municípios e previdência) quando disponível; nos anos mais antigos, "
              "só o governo central. Linha cheia: série do Our World in Data, que usa uma edição anterior do FMI. "
              "Linha pontilhada: World Economic Outlook atual (set/2026), de %s a %s; %s é estimativa do FMI e %s "
              "também pode ser, conforme o país. Em %s as duas edições diferem em até %s pontos do PIB (%s), por "
              "isso a linha pontilhada não começa exatamente no fim da cheia."
              % (fim_owid, ANO, ANO, int(ANO) - 1, fim_owid, br(abs(dif[pior[0]])), pior[1])),
        series=[dict(nome=n, cor=COR_HIST[c], largura=5.0 if c == "BRA" else 4.0,
                     dados=[["%s-01" % y, round(owid[c][y], 2)] for y in sorted(owid[c], key=int)])
                for c, n in HIST]
               + [dict(nome="%s (WEO, %s a %s)" % (n, fim_owid, ANO), cor=COR_HIST[c], legenda=False, rotulo=True,
                       traco="pontilhado", largura=5.0 if c == "BRA" else 4.0,
                       dados=[["%s-01" % y, round(gasto[c][y], 2)] for y in anos_weo])
                  for c, n in HIST],
    )

    # Brasil: completa a OCDE com o IBGE (mesma fonte), depois de conferir os anos em comum
    ibge = carregar_ibge_br()
    completados, ultimo_ocde = {}, {}
    for t in ("P3", "P51G"):
        serie = ocde.setdefault(("BRA", t), {})
        ultimo_ocde[t] = max(serie, key=int)
        comuns = [y for y in ibge[t] if y in serie]
        conferir(len(comuns) >= 15, "IBGE e OCDE com poucos anos em comum em %s" % t)
        for y in comuns:
            conferir(abs(ibge[t][y] / serie[y] - 1) <= 0.001,
                     "IBGE e OCDE divergem no Brasil, %s %s (%.0f x %.0f)" % (t, y, ibge[t][y], serie[y]))
        novos = sorted((y for y in ibge[t] if y not in serie and y > max(serie)), key=int)
        for y in novos:
            serie[y] = ibge[t][y]
        completados[t] = novos
        print("  IBGE x OCDE, Brasil %s: %d anos iguais (%s a %s); completados pelo IBGE: %s"
              % (t, len(comuns), min(comuns), max(comuns), ", ".join(novos) or "nenhum"))

    # 2) consumo e investimento em % do PIB (OCDE / PIB do Banco Mundial)
    cons, inv = {}, {}
    for c, nome in HIST:
        for t, dest in (("P3", cons), ("P51G", inv)):
            for y, v in ocde.get((c, t), {}).items():
                if y in pib.get(c, {}):
                    dest.setdefault(c, {})[y] = v / pib[c][y] * 100
        for y, v in cons.get(c, {}).items():
            if y in cons_wb.get(c, {}):
                conferir(abs(v - cons_wb[c][y]) <= 1.0, "consumo do governo %s %s: OCDE/PIB %.2f x Banco Mundial %.2f"
                         % (nome, y, v, cons_wb[c][y]))
        conferir(c in cons and c in inv, "OCDE sem consumo ou investimento de %s" % nome)

    def linhas(dic, rotulo_br=True):
        return [dict(nome=n, cor=COR_HIST[c], largura=5.0 if c == "BRA" else 4.0, rotulo=rotulo_br or c != "BRA",
                     dados=[["%s-01" % y, round(dic[c][y], 2)] for y in sorted(dic[c], key=int)])
                for c, n in HIST if c in dic]

    # Brasil depois do último ano das Contas Nacionais: CIG encadeada ao nível das Contas Nacionais. A CIG mede
    # menos investimento; a razão CIG / Contas Nacionais nos anos em comum mostra se a diferença é estável.
    cig = carregar_cig()
    base = max(inv["BRA"], key=int)
    razoes = {y: cig[y] / ocde[("BRA", "P51G")][y] for y in cig if y in ocde[("BRA", "P51G")]}
    conferir(base in razoes and len(razoes) >= 5, "CIG sem anos em comum com as Contas Nacionais")
    conferir(all(0.65 <= v <= 0.9 for v in razoes.values()), "razão CIG / Contas Nacionais fora do esperado: %s" % razoes)
    cig_pib = {y: cig[y] / pib["BRA"][y] * 100 for y in cig if y in pib.get("BRA", {})}
    anos_cig = sorted((y for y in cig_pib if int(y) >= int(base)), key=int)
    conferir(len(anos_cig) >= 2, "CIG sem anos depois de %s" % base)
    inv_br_ext = {y: inv["BRA"][base] * cig_pib[y] / cig_pib[base] for y in anos_cig}
    print("  CIG / Contas Nacionais, investimento do governo, %s a %s: %s; encadeada a partir de %s (%.2f%%): %s"
          % (min(razoes), max(razoes), ", ".join("%s %.2f" % (y, razoes[y]) for y in sorted(razoes)), base,
             inv["BRA"][base], ", ".join("%s %.2f%%" % (y, inv_br_ext[y]) for y in anos_cig[1:])))
    serie_br_ext = dict(nome="Brasil (IBGE, CIG encadeada)", cor=COR_HIST["BRA"], largura=5.0, legenda=False,
                        rotulo=True, traco="pontilhado",
                        dados=[["%s-01" % y, round(inv_br_ext[y], 2)] for y in anos_cig])
    g_ci = dict(
        id="gasto-publico-consumo-investimento",
        titulo="Consumo e investimento do governo geral em % do PIB",
        subtitulo="Contas nacionais: consumo final do governo (o G do PIB pela ótica da demanda) e formação bruta "
                  "de capital fixo",
        unidade="%", buracoMax=12,
        fonte="OCDE e IBGE (contas do governo geral), Banco Mundial e FtM",
        nota=("Consumo do governo (P3): salários dos servidores, compras de bens e serviços e a depreciação do "
              "capital público, menos o que o governo vende, mais os bens e serviços que entrega às famílias (como "
              "remédios e serviços de saúde comprados do setor privado). Investimento (P51G): obras, equipamentos e "
              "softwares do governo geral. Os dois em moeda local, divididos pelo PIB nominal do Banco Mundial. Na "
              "China, as contas da OCDE vão até 2023. No Brasil, a série é a da OCDE até %s no consumo e até %s no "
              "investimento, e os anos seguintes vêm das Contas Nacionais do IBGE, a fonte que a OCDE usa (as duas "
              "são idênticas nos anos em comum): o consumo até %s e o investimento até %s, último ano das Contas "
              "Econômicas Integradas publicadas. Linha pontilhada do Brasil, de %s a %s: "
              "variação do investimento na Conta Intermediária de Governo do IBGE, aplicada ao nível das Contas "
              "Nacionais de %s; a CIG, montada a partir dos registros fiscais, mede de %s%% a %s%% menos "
              "investimento que as Contas Nacionais nos anos em comum (%s a %s)."
              % (ultimo_ocde["P3"], ultimo_ocde["P51G"], max(cons["BRA"], key=int), base, base, anos_cig[-1], base,
                 br(100 * (1 - max(razoes.values())), 0), br(100 * (1 - min(razoes.values())), 0),
                 min(razoes), max(razoes))),
        variantes=[dict(rot="Consumo do governo", series=linhas(cons)),
                   dict(rot="Investimento do governo", series=linhas(inv, rotulo_br=False) + [serie_br_ext])],
    )
    g_ci["series"] = g_ci["variantes"][0]["series"]

    # 3) decomposição do gasto total (WEO atual) por país
    variantes = []
    for c, nome in HIST:
        anos = sorted((y for y in gasto.get(c, {}) if y in cons.get(c, {}) and y in inv.get(c, {})), key=int)
        anos = [y for y in anos if int(INICIO_COMP.get(c, "0")) <= int(y) <= datetime.date.today().year - 1]
        conferir(len(anos) >= 15, "decomposição curta para %s (%d anos)" % (nome, len(anos)))
        resto = {y: gasto[c][y] - cons[c][y] - inv[c][y] for y in anos}
        for y, v in resto.items():
            conferir(v >= 0, "resto negativo em %s %s (%.2f)" % (nome, y, v))
        u = anos[-1]
        print("  %s %s: total %.1f = consumo %.1f + investimento %.1f + demais %.1f (%% do PIB)"
              % (nome, u, gasto[c][u], cons[c][u], inv[c][u], resto[u]))
        variantes.append(dict(
            rot="%s (%s a %s)" % (nome, anos[0], u), categorias=anos, barra=1,
            series=[dict(nome="Consumo do governo", cor=AZUL, tipo="barra",
                         dados=[[str(i), round(cons[c][y], 2)] for i, y in enumerate(anos)]),
                    dict(nome="Investimento do governo", cor=VERDE, tipo="barra",
                         dados=[[str(i), round(inv[c][y], 2)] for i, y in enumerate(anos)]),
                    dict(nome="Demais despesas (transferências, juros, subsídios e outras)", cor=VERMELHO, tipo="barra",
                         dados=[[str(i), round(resto[y], 2)] for i, y in enumerate(anos)])]))
    g_comp = dict(
        id="gasto-publico-composicao",
        titulo="Composição do gasto do governo geral em % do PIB",
        subtitulo="Consumo e investimento do governo e as demais despesas, que não entram no PIB pela demanda",
        unidade="%", fonte="FMI (World Economic Outlook), OCDE, Banco Mundial e FtM",
        nota=("Gasto total do World Economic Outlook do FMI, inclusive juros. Consumo e investimento pelas contas "
              "nacionais (OCDE). Demais despesas: o total menos consumo e investimento, isto é, aposentadorias, "
              "benefícios sociais em dinheiro, juros da dívida, subsídios e outras transferências; são despesas "
              "que mudam a renda de quem recebe, mas não são compra do governo e não somam no PIB pela ótica da "
              "demanda. Como as duas fontes usam conceitos um pouco diferentes (o consumo das contas nacionais "
              "inclui a depreciação do capital público), o resto é uma aproximação. Na China, a decomposição começa em "
              "2008: antes disso, o total do FMI não cobre todo o governo geral."),
        variantes=variantes,
    )
    for k in ("categorias", "barra", "series"):
        g_comp[k] = variantes[0][k]
    return [g_total, g_comp, g_ci]


def credito_bis():
    """Composição do crédito ao setor não financeiro (BIS), os TOP_CREDITO países com a maior fatia do governo."""
    import csv
    import io
    ini = "%d-Q1" % (datetime.date.today().year - 2)
    ult = {}
    for r in csv.DictReader(io.StringIO(baixar(BIS % ini).decode("utf-8"))):
        if r["OBS_VALUE"] in ("", "NaN") or r["BORROWERS_CTY"] not in NOMES_BIS:
            continue
        k = (r["BORROWERS_CTY"], r["TC_BORROWERS"], r["VALUATION"])
        if r["TIME_PERIOD"] > ult.get(k, ("", 0))[0]:
            ult[k] = (r["TIME_PERIOD"], float(r["OBS_VALUE"]))
    linhas, trimestres = [], set()
    for c, nome in NOMES_BIS.items():
        gov = ult.get((c, "G", "M")) or ult.get((c, "G", "N"))
        partes = [gov, ult.get((c, "H", "M")), ult.get((c, "N", "M")), ult.get((c, "P", "M")), ult.get((c, "C", "M"))]
        conferir(all(partes), "BIS sem algum setor para %s" % nome)
        trimestres.update(x[0] for x in partes)
        G, H, N, P, C = (x[1] for x in partes)
        conferir(abs(P - H - N) <= 0.3, "BIS %s: privado %.1f != famílias + empresas %.1f" % (nome, P, H + N))
        conferir(abs(C - G - H - N) <= 0.3, "BIS %s: total %.1f != governo + famílias + empresas %.1f" % (nome, C, G + H + N))
        conferir(min(G, H, N) >= 0, "BIS %s: setor negativo" % nome)
        linhas.append(dict(c=c, nome=nome, G=G, H=H, N=N, P=P, C=G + H + N,
                           valor_gov="mercado" if (c, "G", "M") in ult else "nominal"))
    conferir(len(trimestres) == 1, "países do BIS em trimestres diferentes: %s" % sorted(trimestres))
    tri = trimestres.pop()
    for d in linhas:
        d["sG"], d["sH"], d["sN"], d["sP"] = (100 * d[k] / d["C"] for k in ("G", "H", "N", "P"))
    top = sorted(linhas, key=lambda d: -d["sG"])[:TOP_CREDITO]
    print("  BIS %s, %d países; maior fatia do governo:" % (tri, len(linhas)),
          ", ".join("%s %.1f%%" % (d["nome"], d["sG"]) for d in top[:6]), "...", "%s %.1f%%" % (top[-1]["nome"], top[-1]["sG"]))
    rot_tri = "%sº tri/%s" % (tri[-1], tri[:4])

    def itens(chaves):
        return [[d["nome"], round(sum(d[k] for k in chaves), 1), None, d["c"] == "BR", None,
                 [round(d[k], 1) for k in chaves]] for d in top]
    GOV = dict(nome="Governo geral", cor=VERMELHO)
    FAM = dict(nome="Famílias", cor=AZUL)
    EMP = dict(nome="Empresas não financeiras", cor=VERDE)
    variantes = [
        dict(rot="Governo, famílias e empresas (% do total)", semTotal=True, eixoMax=100,
             partes=[GOV, FAM, EMP], itens=itens(["sG", "sH", "sN"])),
        dict(rot="Governo e setor privado (% do total)", semTotal=True, eixoMax=100,
             partes=[GOV, dict(nome="Setor privado não financeiro (famílias + empresas)", cor=AZUL_CLARO)],
             itens=itens(["sG", "sP"])),
        dict(rot="Governo, famílias e empresas (% do PIB)", semTotal=False, eixoMax=None,
             partes=[GOV, FAM, EMP], itens=itens(["G", "H", "N"])),
    ]
    g = dict(
        id="credito-setor-nao-financeiro-composicao",
        tipo="ranking", unidade="pct1",
        titulo="Composição do crédito ao setor não financeiro, %s" % rot_tri,
        subtitulo="Os %d países com a maior fatia do governo geral no total, entre os %d do BIS"
                  % (TOP_CREDITO, len(linhas)),
        fonte="BIS (Credit to the non-financial sector) e FtM",
        nota=("Crédito de todos os credores (bancos, mercado de títulos, estrangeiros e o próprio banco central) ao "
              "setor não financeiro, em %% do PIB, ajustado a quebras pelo BIS. Para o governo geral é a dívida do "
              "governo (títulos e empréstimos), que pode diferir da dívida bruta publicada por cada país; o governo "
              "entra a valor de mercado quando o BIS tem essa série e a valor nominal quando não tem, como no total "
              "do BIS. Setor privado não financeiro = famílias (com as instituições sem fins lucrativos) + empresas "
              "não financeiras; por isso ele aparece numa versão separada, para não ser contado duas vezes. Países "
              "ordenados pela fatia do governo no total, também na versão em %% do PIB. Dados de %s."
              % rot_tri),
        variantes=variantes,
    )
    for k in ("partes", "itens", "semTotal", "eixoMax"):
        if k in variantes[0]:
            g[k] = variantes[0][k]
    return g


def aposentadorias():
    """Taxa bruta de reposição (OCDE): ranking da edição corrente e a série das edições desde 2011."""
    import csv
    import io
    prr, idade, ano_par = {}, {}, set()
    for r in csv.DictReader(io.StringIO(baixar(OCDE_PRR).decode("utf-8-sig"))):
        if r["MEASURE"] == "GPRR100" and r["SEX"] == "M" and r["OPTIONALITY"] == "M":
            prr[r["REF_AREA"]] = float(r["OBS_VALUE"])
            ano_par.add(r["TIME_PERIOD"])
    for r in csv.DictReader(io.StringIO(baixar(OCDE_DPS).decode("utf-8-sig"))):
        if r["MEASURE"] == "FRPLF22" and r["SEX"] == "M" and r["OBS_VALUE"]:
            idade[r["REF_AREA"]] = float(r["OBS_VALUE"])
    conferir(len(ano_par) == 1, "OCDE: mais de um ano de parâmetros na taxa de reposição (%s)" % sorted(ano_par))
    ano_par = ano_par.pop()
    edicao = str(int(ano_par) + 1)          # parâmetros de 2024 = Pensions at a Glance 2025
    conferir(edicao not in PRR_EDICOES, "a edição %s já está em PRR_EDICOES" % edicao)
    for nome, membros, cod in (("OCDE", MEMBROS_OCDE, "OECD_REP"), ("UE", MEMBROS_UE, "EU27")):
        falta = [c for c in membros if c not in prr]
        conferir(not falta, "OCDE: média da %s sem %s" % (nome, falta))
        media = sum(prr[c] for c in membros) / len(membros)
        conferir(abs(media - prr[cod]) <= 0.1, "média da %s refeita %.2f x OCDE %.2f" % (nome, media, prr[cod]))
    for c, _ in PRR_PAISES:
        conferir(c in prr, "OCDE sem taxa de reposição de %s" % c)
    print("  OCDE, taxa de reposição (parâmetros de %s): " % ano_par
          + ", ".join("%s %.1f%%" % (c, prr[c]) for c in ("BRA", "CHN", "ESP", "OECD_REP", "EU27")))

    def nome(c):
        return {"OECD_REP": "Média da OCDE", "EU27": "Média da UE-27"}.get(c, NOMES.get(c, c))

    def itens(codigos):
        cods = sorted(codigos + ["OECD_REP", "EU27"], key=lambda c: -prr[c])
        out = []
        for c in cods:
            rot = nome(c) + (" (%d)" % round(idade[c]) if c in idade and c not in ("OECD_REP", "EU27") else "")
            cor = VERMELHO if c == DESTAQUE else (CINZA if c in ("OECD_REP", "EU27") else AZUL)
            out.append([rot, round(prr[c], 1), cor, c in (DESTAQUE, "OECD_REP", "EU27")])
        return out
    todos = [c for c in prr if c not in ("OECD_REP", "EU27")]
    nota_base = ("Taxa bruta de reposição: aposentadoria dos regimes obrigatórios (públicos e privados) em %% do "
                 "salário, para um homem que ganha o salário médio e trabalha a carreira inteira, desde os 22 anos, "
                 "até a idade normal de aposentadoria, entre parênteses. É uma projeção do modelo da OCDE para quem "
                 "começa a trabalhar hoje, com as regras de %s (Pensions at a Glance %s). Médias simples dos 38 "
                 "países da OCDE e dos 27 da UE." % (ano_par, edicao))
    g_rank = dict(
        id="aposentadoria-taxa-reposicao-ranking", tipo="ranking", unidade="pct1",
        titulo="Taxa bruta de reposição da aposentadoria, regras de %s" % ano_par,
        subtitulo="Aposentadoria em % do salário, homem com salário médio; idade de aposentadoria entre parênteses",
        fonte="OCDE (Pensions at a Glance %s) e FtM" % edicao, nota=nota_base,
        itens=itens(PRR_FT),
        variantes=[dict(rot="%d países selecionados" % len(PRR_FT), itens=itens(PRR_FT)),
                   dict(rot="Todos os países da base (%d)" % len(todos), itens=itens(todos))],
    )

    serie = {e: dict(v) for e, v in PRR_EDICOES.items()}
    serie[edicao] = dict({c: prr[c] for c, _ in PRR_PAISES}, OECD=prr["OECD_REP"], EU=prr["EU27"])
    eds = sorted(serie, key=int)

    def linha(chave, nome_s, cor, principal=False):
        return dict(nome=nome_s, cor=cor, largura=5.0 if principal else 4.0, rotulo=True,
                    dados=[["%s-01" % e, round(serie[e][chave], 1)] for e in eds])
    nota_t = ("Cada ponto é uma edição do Pensions at a Glance (%s a %s): a taxa bruta de reposição projetada para "
              "um homem com salário médio e carreira completa, sob as regras em vigor na época da edição. As "
              "mudanças vêm de reformas, como a do Brasil em 2019 (idade mínima de 65 anos para homens), e também de "
              "revisões do modelo da OCDE: a carreira começa aos 20 anos até a edição de 2017 e aos 22 a partir de "
              "2019. Média da OCDE: 34 países até 2015 e todos os membros depois; UE: 27 ou 28 países, conforme a "
              "edição. Edições de %s a %s extraídas das tabelas oficiais (PDF e página); %s, da API da OCDE."
              % (eds[0], eds[-1], eds[0], eds[-2], edicao))
    g_paises = dict(
        id="aposentadoria-taxa-reposicao-paises", titulo="Taxa bruta de reposição da aposentadoria, %s a %s"
        % (eds[0], eds[-1]),
        subtitulo="Aposentadoria em % do salário, homem com salário médio; por edição do Pensions at a Glance",
        unidade="pct1", buracoMax=25, fonte="OCDE (Pensions at a Glance, edições de %s a %s) e FtM" % (eds[0], eds[-1]),
        nota=nota_t,
        series=[linha(c, n, PRR_COR[c], c == "BRA") for c, n in PRR_PAISES],
    )
    g_medias = dict(
        id="aposentadoria-taxa-reposicao-medias",
        titulo="Taxa bruta de reposição: Brasil, EUA e médias da OCDE e da UE, %s a %s" % (eds[0], eds[-1]),
        subtitulo="Aposentadoria em % do salário, homem com salário médio; por edição do Pensions at a Glance",
        unidade="pct1", buracoMax=25, fonte="OCDE (Pensions at a Glance, edições de %s a %s) e FtM" % (eds[0], eds[-1]),
        nota=nota_t,
        series=[linha("BRA", "Brasil", BRANCO, True), linha("USA", "Estados Unidos", VERMELHO),
                linha("OECD", "Média da OCDE", AZUL), linha("EU", "Média da UE", VERDE)],
    )
    return [g_rank, g_paises, g_medias]


def ols_xy(xs, ys, log_x=True, log_y=False):
    """Mínimos quadrados de y (ou log10(y)) sobre x (ou log10(x)): (a, b, r, ep_b)."""
    tx = [math.log10(x) if log_x else x for x in xs]
    ys = [math.log10(y) if log_y else y for y in ys]
    n = len(tx)
    mx, my = sum(tx) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in tx)
    sxy = sum((x - mx) * (y - my) for x, y in zip(tx, ys))
    syy = sum((y - my) ** 2 for y in ys)
    b = sxy / sxx
    a = my - b * mx
    ep_b = math.sqrt(sum((y - a - b * x) ** 2 for x, y in zip(tx, ys)) / (n - 2) / sxx)
    return a, b, sxy / math.sqrt(sxx * syy), ep_b


def dispersoes_extras(ppc, ngdprppppc, ngdprpc, pop, pppgdp, reg, ref_pib):
    """Três dispersões novas: gasto social vs PIB pc, investimento público vs PIB pc,
    e investimento público (média 10 anos) vs crescimento real do PIB per capita em 10 anos."""
    ocde_set = set(MEMBROS_OCDE)

    # 1) Benefícios sociais do governo geral (FMI GFS, S13, % do PIB) + conferência dos subitens
    g27 = gfs_soo("G27_T")
    g271 = gfs_soo("G271_T")
    g272 = gfs_soo("G272_T")
    g273 = gfs_soo("G273_T")
    n_conf_g27 = 0
    for c, obs in g27.items():
        for y, v in obs.items():
            if y >= ANO_GFS_INI:
                conferir(0 <= v < 50, "GFS G27_T fora da faixa em %s %s (%.2f)" % (c, y, v))
            if all(y in d.get(c, {}) for d in (g271, g272, g273)):
                soma = g271[c][y] + g272[c][y] + g273[c][y]
                conferir(abs(v - soma) <= 0.05,
                         "GFS G27_T != G271+G272+G273 em %s %s (%.3f x %.3f)" % (c, y, v, soma))
                n_conf_g27 += 1
    conferir(n_conf_g27 >= 500 and ANO_GFS_PADRAO in g27.get(DESTAQUE, {}),
             "conferência insuficiente em GFS G27_T (%d pares)" % n_conf_g27)
    print("  GFS G27_T conferido (%d pares G271+G272+G273); Brasil %s: %.2f%%, %s: %.2f%%"
          % (n_conf_g27, ANO_GFS_PADRAO, g27[DESTAQUE][ANO_GFS_PADRAO], ANO_GFS_FIM, g27[DESTAQUE][ANO_GFS_FIM]))

    # 2) Investimento bruto do governo geral (FMI GFS, S13, % do PIB) + conferência NNFAG = G31 + G23
    nnfag = gfs_soo("NNFAG_A_T")
    g31 = gfs_soo("G31_A_T")
    g23 = gfs_soo("G23_T")
    n_conf_inv = 0
    for c, obs in nnfag.items():
        for y, v in obs.items():
            if y >= ANO_GFS_INI:
                conferir(-10 < v < 70, "GFS NNFAG_A_T fora da faixa em %s %s (%.2f)" % (c, y, v))
            if y in g31.get(c, {}) and y in g23.get(c, {}):
                soma = g31[c][y] + g23[c][y]
                conferir(abs(v - soma) <= 0.01,
                         "GFS NNFAG != G31+G23 em %s %s (%.4f x %.4f)" % (c, y, v, soma))
                n_conf_inv += 1
    conferir(n_conf_inv >= 500 and ANO_GFS_PADRAO in nnfag.get(DESTAQUE, {}),
             "conferência insuficiente em GFS NNFAG_A_T (%d pares)" % n_conf_inv)
    print("  GFS NNFAG_A_T conferido (%d pares G31+G23); Brasil %s: %.2f%%, %s: %.2f%%"
          % (n_conf_inv, ANO_GFS_PADRAO, nnfag[DESTAQUE][ANO_GFS_PADRAO], ANO_GFS_FIM, nnfag[DESTAQUE][ANO_GFS_FIM]))

    # 3) Investimento público global (FMI ICSD, P51G_S13, 2001 a 2019) + conferência P51G / PIB
    icsd = icsd_serie("P51G_S13_Q_POGDP_PT", ANO_ICSD_INI)
    icsd_q = icsd_serie("P51G_S13_Q_PU_RY2017", ANO_ICSD_INI)
    icsd_gdp = icsd_serie("B1GQ_Q_PU_RY2017", ANO_ICSD_INI)
    n_conf_icsd = 0
    for c, obs in icsd.items():
        for y, v in obs.items():
            if y >= ANO_ICSD_INI:
                conferir(0 <= v < 60, "ICSD P51G fora da faixa em %s %s (%.2f)" % (c, y, v))
            if y in icsd_q.get(c, {}) and y in icsd_gdp.get(c, {}) and icsd_gdp[c][y]:
                calc = icsd_q[c][y] / icsd_gdp[c][y] * 100
                conferir(abs(v - calc) <= 0.01,
                         "ICSD P51G_POGDP != P51G/PIB em %s %s (%.4f x %.4f)" % (c, y, v, calc))
                n_conf_icsd += 1
    conferir(n_conf_icsd >= 2000 and ANO_ICSD_FIM in icsd.get(DESTAQUE, {}) and ANO_ICSD_FIM in icsd.get("CHN", {}),
             "conferência insuficiente em ICSD (%d pares)" % n_conf_icsd)
    print("  ICSD P51G conferido (%d pares P51G/PIB); %s: Brasil %.2f%%, China %.2f%%, EUA %.2f%%"
          % (n_conf_icsd, ANO_ICSD_FIM, icsd[DESTAQUE][ANO_ICSD_FIM], icsd["CHN"][ANO_ICSD_FIM], icsd["USA"][ANO_ICSD_FIM]))

    # 4) Conferência do crescimento real em 10 anos: NGDPRPPPPC (PPC constante) == NGDPRPC (moeda local constante)
    for y0, y1 in (("2013", "2023"), ("2009", "2019")):
        n_conf_cr = 0
        for c in ngdprppppc:
            if y0 in ngdprppppc[c] and y1 in ngdprppppc[c] and y0 in ngdprpc.get(c, {}) and y1 in ngdprpc.get(c, {}):
                if ngdprppppc[c][y0] > 0 and ngdprpc[c][y0] > 0:
                    g1 = (ngdprppppc[c][y1] / ngdprppppc[c][y0] - 1) * 100
                    g2 = (ngdprpc[c][y1] / ngdprpc[c][y0] - 1) * 100
                    conferir(abs(g1 - g2) <= 0.05,
                             "crescimento 10a NGDPRPPPPC != NGDPRPC em %s (%s-%s: %.4f x %.4f)" % (c, y0, y1, g1, g2))
                    n_conf_cr += 1
        conferir(n_conf_cr >= 150, "poucos países conferidos no crescimento %s-%s (%d)" % (y0, y1, n_conf_cr))

    def ponto_meta(c, y_pib, x, y, nota_br=None, extra=None):
        conferir(c in NOMES and c in reg, "país sem nome ou região: %s" % c)
        p = dict(x=x, y=y, raio=round(0.7 + 3.3 * math.sqrt(pppgdp[c][y_pib] / ref_pib), 3),
                 n=NOMES[c], reg=reg[c], pib=round(pppgdp[c][y_pib] / 1e9, 0), pop=round(pop[c][y_pib] / 1e6, 1))
        if c in ocde_set:
            p["ocde"] = 1
        if extra:
            p.update(extra)
        if c == DESTAQUE:
            p.update(destaque=True, rot=NOMES[c], nota=nota_br or ("%s%% do PIB" % br(y)), cor=VERMELHO, opacidade=1)
        elif c in ROTULADOS:
            p["rot"] = NOMES[c]
        return p

    def montar_variante_anual(rot, serie_y, anos_v, ano_padrao, filtro, rot_y, zero_y=True, fixar_y=True, titulo_v=None,
                              imprime_tag="", log_y=False, nota_fn=None, extra_fn=None, unid="% do PIB"):
        def paises_em(ano):
            return sorted(c for c in serie_y if ano in serie_y[c] and ano in ppc.get(c, {})
                          and ano in pop.get(c, {}) and ano in pppgdp.get(c, {}) and c in NOMES and filtro(c, ano))
        quadros = {}
        for ano in anos_v:
            lista = paises_em(ano)
            conferir(len(lista) >= 40 and DESTAQUE in lista,
                     "%s: amostra pequena em %s (%d países)" % (imprime_tag or rot, ano, len(lista)))
            xs = [ppc[c][ano] for c in lista]
            ys = [serie_y[c][ano] for c in lista]
            a, b, r, ep_b = ols_xy(xs, ys, log_x=True, log_y=log_y)
            if imprime_tag and ano == ano_padrao:
                bx, by = ppc[DESTAQUE][ano], serie_y[DESTAQUE][ano]
                n_latam = sum(1 for c in lista if reg[c] == "latam")
                na_reta = a + b * math.log10(bx)
                print("  %s (%s, %d países, %d Latam): r = %+.2f; Brasil %.2f%s contra %.2f%s da reta"
                      % (imprime_tag, ano, len(lista), n_latam, r, by, unid, 10 ** na_reta if log_y else na_reta, unid))
            pontos = [ponto_meta(c, ano, round(ppc[c][ano], 0), round(serie_y[c][ano], 2),
                                 nota_br=nota_fn(serie_y[c][ano]) if nota_fn else None,
                                 extra=extra_fn(c, ano) if extra_fn else None)
                      for c in sorted(lista, key=lambda k: -pppgdp[k][ano])]
            pontos.sort(key=lambda q: 1 if q.get("destaque") else 0)
            quadros[ano] = dict(
                legenda=[dict(rot="Brasil", cor=VERMELHO), dict(rot="Demais países (%d)" % (len(lista) - 1), cor=CINZA),
                         dict(rot="Tendência linear (r = %s)" % br(r, 2).replace("-", "−"), cor="linha:" + BRANCO)],
                pontos=pontos,
                reta=dict(a=round(a, 4), b=round(b, 4), de=round(min(xs), 0), ate=round(max(xs), 0), cor=BRANCO),
            )
        todos_x = [ppc[c][ano] for ano in anos_v for c in paises_em(ano)]
        todos_y = [serie_y[c][ano] for ano in anos_v for c in paises_em(ano)]
        y_max = max(todos_y)
        y_min = min(todos_y)
        passo_teto = 5 if y_max <= 30 else 10
        eixo_y = dict(unidade="pct1", rot=rot_y, zero=zero_y)
        if log_y:
            conferir(y_min > 0, "%s: escala log no eixo Y com valor <= 0 (%.3f)" % (rot, y_min))
            eixo_y.update(log=True, zero=False)
        elif fixar_y:
            eixo_y["max"] = passo_teto * math.ceil(y_max / passo_teto)
            if y_min < 0:
                eixo_y["zero"] = False
                eixo_y["min"] = -2 * math.ceil(abs(y_min) / 2)
        v = dict(
            rot=rot, anoPadrao=ano_padrao, quadros=quadros,
            eixoX=dict(unidade="usd", log=True, min=round(min(todos_x) / 1.15, 0), max=round(max(todos_x) * 1.15, 0),
                       rot="PIB per capita (US$ internacionais em PPC, escala logarítmica)"),
            eixoY=eixo_y,
        )
        if titulo_v:
            v["titulo"] = titulo_v
        v.update(quadros[ano_padrao])
        return v

    # Gráfico A: Gasto social / PIB vs PIB per capita (FMI GFS G27_T, 2010 a 2024, padrão 2023)
    anos_gfs = [str(y) for y in range(int(ANO_GFS_INI), int(ANO_GFS_FIM) + 1)]
    vs1 = montar_variante_anual(
        "Países com 1 milhão de habitantes ou mais", g27, anos_gfs, ANO_GFS_PADRAO,
        lambda c, a: pop[c][a] >= 1e6, "Benefícios sociais do governo geral (% do PIB)",
        zero_y=True, imprime_tag="Gasto social (≥1M)")
    vs2 = montar_variante_anual(
        "Todos os países (inclui microestados)", g27, anos_gfs, ANO_GFS_PADRAO,
        lambda c, a: True, "Benefícios sociais do governo geral (% do PIB)", zero_y=True)
    g_social = dict(
        id="gasto-social-pib-per-capita",
        tipo="dispersao",
        titulo="Gasto social em %% do PIB vs PIB per capita, %s" % ANO_GFS_PADRAO,
        subtitulo="Benefícios sociais do governo geral (% do PIB) e PIB per capita em PPC; tamanho da bolha pelo PIB",
        nota=("Benefícios sociais do governo geral (G27 no GFS do FMI, setor S13): aposentadorias e pensões da "
              "seguridade social (G271), assistência social (G272) e benefícios a servidores (G273), em dinheiro e em "
              "espécie, em %% do PIB. PIB per capita em paridade de poder de compra (PPPPC, eixo em escala logarítmica) "
              "e PIB em PPC (PPPGDP, tamanho da bolha) do WEO de set/2026. Abre em %s por ser o ano recente com maior "
              "cobertura (em %s parte dos países ainda não reportou ao GFS). Países que não reportam o governo geral "
              "consolidado ao GFS (como China, Índia e Argentina recente) ficam fora da amostra. Regiões pela "
              "classificação do Banco Mundial; reta por mínimos quadrados sobre o logaritmo do PIB per capita."
              % (ANO_GFS_PADRAO, ANO_GFS_FIM)),
        fonte="FMI (GFS e World Economic Outlook) e FtM",
        pontoPadrao=dict(cor=CINZA, opacidade=0.55),
        regioes=REGIOES_DISP,
        dicaModelo=["{n}", "Benefícios sociais: {y:1}% do PIB", "PIB per capita (PPC): US$ {x:0}",
                    "PIB (PPC): US$ {pib:0} bilhões", "População: {pop:1} milhões"],
        variantes=[vs1, vs2],
    )
    for k in ("legenda", "eixoX", "eixoY", "pontos", "reta"):
        g_social[k] = vs1[k]

    # Gráfico B: Investimento público / PIB vs PIB per capita (GFS 2010-2024 e ICSD 2001-2019)
    anos_icsd = [str(y) for y in range(int(ANO_ICSD_INI), int(ANO_ICSD_FIM) + 1)]
    vi1 = montar_variante_anual(
        "FMI GFS, 2010 a 2024 (≥ 1 milhão hab.)", nnfag, anos_gfs, ANO_GFS_PADRAO,
        lambda c, a: pop[c][a] >= 1e6, "Investimento público (% do PIB)", zero_y=False, fixar_y=False,
        titulo_v="Investimento público em %% do PIB vs PIB per capita, %s" % ANO_GFS_PADRAO,
        imprime_tag="Inv. público GFS (≥1M)")
    vi2 = montar_variante_anual(
        "FMI GFS, 2010 a 2024 (todos os países)", nnfag, anos_gfs, ANO_GFS_PADRAO,
        lambda c, a: True, "Investimento público (% do PIB)", zero_y=False, fixar_y=False,
        titulo_v="Investimento público em %% do PIB vs PIB per capita, %s" % ANO_GFS_PADRAO)
    vi3 = montar_variante_anual(
        "FMI ICSD, amostra global, 2001 a 2019 (≥ 1 milhão hab.)", icsd, anos_icsd, ANO_ICSD_FIM,
        lambda c, a: pop[c][a] >= 1e6, "Investimento público (% do PIB)", zero_y=True, fixar_y=False,
        titulo_v="Investimento público em %% do PIB vs PIB per capita, %s" % ANO_ICSD_FIM,
        imprime_tag="Inv. público ICSD (≥1M)")
    vi4 = montar_variante_anual(
        "FMI ICSD, amostra global, 2001 a 2019 (todos os países)", icsd, anos_icsd, ANO_ICSD_FIM,
        lambda c, a: True, "Investimento público (% do PIB)", zero_y=True, fixar_y=False,
        titulo_v="Investimento público em %% do PIB vs PIB per capita, %s" % ANO_ICSD_FIM)
    g_inv = dict(
        id="investimento-publico-pib-per-capita",
        tipo="dispersao",
        titulo="Investimento público em %% do PIB vs PIB per capita, %s" % ANO_GFS_PADRAO,
        subtitulo="Investimento bruto do governo geral (% do PIB) e PIB per capita em PPC; tamanho da bolha pelo PIB",
        nota=("Duas bases oficiais do FMI para o governo geral (S13). No GFS (NNFAG = investimento líquido em ativos "
              "não financeiros G31 + depreciação G23), os dados vão até %s (abre em %s pela cobertura maior), mas não "
              "incluem países sem reporte consolidado ao GFS (como China, Índia e Argentina); valores negativos "
              "ocorrem quando vendas de ativos públicos superam compras (caso de Singapura, com alienação de terras). "
              "No ICSD (formação bruta de capital fixo do governo geral em %% do PIB real de 2017), a cobertura é "
              "global (inclui China, Índia, Argentina e 19 países da América Latina), mas a série oficial encerra em "
              "%s. Eixo X em escala logarítmica; eixo Y em escala linear. Regiões pela classificação do Banco Mundial."
              % (ANO_GFS_FIM, ANO_GFS_PADRAO, ANO_ICSD_FIM)),
        fonte="FMI (GFS, ICSD e World Economic Outlook) e FtM",
        pontoPadrao=dict(cor=CINZA, opacidade=0.55),
        regioes=REGIOES_DISP,
        dicaModelo=["{n}", "Investimento público: {y:1}% do PIB", "PIB per capita (PPC): US$ {x:0}",
                    "PIB (PPC): US$ {pib:0} bilhões", "População: {pop:1} milhões"],
        variantes=[vi1, vi2, vi3, vi4],
    )
    for k in ("legenda", "eixoX", "eixoY", "pontos", "reta"):
        g_inv[k] = vi1[k]

    # Gráfico C: Investimento público (média 10 anos) vs crescimento real do PIB per capita em 10 anos
    def variante_10a(rot, serie_inv, ano_fim, filtro, imprime_tag=""):
        ano_fim_i = int(ano_fim)
        yrs_inv = [str(y) for y in range(ano_fim_i - 9, ano_fim_i + 1)]
        ano_base = str(ano_fim_i - 10)
        lista = sorted(
            c for c in serie_inv
            if all(y in serie_inv[c] for y in yrs_inv)
            and ano_base in ngdprppppc.get(c, {}) and ano_fim in ngdprppppc.get(c, {})
            and ngdprppppc[c][ano_base] > 0
            and ano_fim in pop.get(c, {}) and ano_fim in pppgdp.get(c, {})
            and c in NOMES and filtro(c, ano_fim)
        )
        conferir(len(lista) >= 50 and DESTAQUE in lista,
                 "%s: amostra pequena (%d países)" % (imprime_tag or rot, len(lista)))
        inv_med = {c: sum(serie_inv[c][y] for y in yrs_inv) / 10.0 for c in lista}
        cresc = {c: (ngdprppppc[c][ano_fim] / ngdprppppc[c][ano_base] - 1.0) * 100.0 for c in lista}
        cagr = {c: ((ngdprppppc[c][ano_fim] / ngdprppppc[c][ano_base]) ** 0.1 - 1.0) * 100.0 for c in lista}
        xs = [cresc[c] for c in lista]
        ys = [inv_med[c] for c in lista]
        a, b, r, ep_b = ols_xy(xs, ys, log_x=False)
        if imprime_tag:
            n_latam = sum(1 for c in lista if reg[c] == "latam")
            print("  %s (%s-%s, %d países, %d Latam): r = %+.2f; Brasil inv %.2f%%, cresc %+.1f%% (%.2f%% a.a.)"
                  % (imprime_tag, yrs_inv[0], ano_fim, len(lista), n_latam, r,
                     inv_med[DESTAQUE], cresc[DESTAQUE], cagr[DESTAQUE]))
        pontos = []
        for c in sorted(lista, key=lambda k: -pppgdp[k][ano_fim]):
            cr_fmt = ("%s%s%%" % ("+" if cresc[c] > 0 else "", br(cresc[c]))).replace("-", "−")
            nota_br = "%s%% do PIB; %s" % (br(inv_med[c]), cr_fmt) if c == DESTAQUE else None
            pontos.append(ponto_meta(
                c, ano_fim, round(cresc[c], 1), round(inv_med[c], 2),
                nota_br=nota_br, extra=dict(cagr=round(cagr[c], 2)),
            ))
        pontos.sort(key=lambda q: 1 if q.get("destaque") else 0)
        return dict(
            rot=rot,
            legenda=[dict(rot="Brasil", cor=VERMELHO), dict(rot="Demais países (%d)" % (len(lista) - 1), cor=CINZA),
                     dict(rot="Tendência linear (r = %s)" % br(r, 2).replace("-", "−"), cor="linha:" + BRANCO)],
            pontos=pontos,
            reta=dict(a=round(a, 4), b=round(b, 4), de=round(min(xs), 1), ate=round(max(xs), 1), cor=BRANCO),
            eixoX=dict(unidade="pct1", log=False,
                       rot="Crescimento real do PIB per capita em 10 anos (%s a %s, %%)" % (ano_base, ano_fim)),
            eixoY=dict(unidade="pct1",
                       rot="Investimento público, média de 10 anos (%s a %s, %% do PIB)" % (yrs_inv[0], ano_fim)),
        )

    vc1 = variante_10a("FMI GFS, 2014 a 2023 (≥ 1 milhão hab.)", nnfag, "2023",
                       lambda c, a: pop[c][a] >= 1e6, imprime_tag="Inv 10a x Cresc GFS (≥1M)")
    vc2 = variante_10a("FMI GFS, 2014 a 2023 (todos os países)", nnfag, "2023", lambda c, a: True)
    vc3 = variante_10a("FMI ICSD, amostra global, 2010 a 2019 (≥ 1 milhão hab.)", icsd, "2019",
                       lambda c, a: pop[c][a] >= 1e6, imprime_tag="Inv 10a x Cresc ICSD (≥1M)")
    vc4 = variante_10a("FMI ICSD, amostra global, 2010 a 2019 (todos os países)", icsd, "2019", lambda c, a: True)
    g_inv10 = dict(
        id="investimento-publico-crescimento-10a",
        tipo="dispersao",
        titulo="Investimento público (média de 10 anos) vs crescimento do PIB per capita em 10 anos",
        subtitulo="Média do investimento público (% do PIB) e variação real acumulada do PIB per capita; bolha pelo PIB",
        nota=("Eixo vertical: média aritmética de 10 anos do investimento bruto do governo geral em % do PIB, "
              "exigindo todos os 10 anos completos (2014 a 2023 no GFS, NNFAG_A_T; 2010 a 2019 no ICSD, P51G_S13). "
              "Eixo horizontal: variação real acumulada do PIB per capita em 10 anos (NGDPRPPPPC do FMI WEO, em dólares "
              "internacionais constantes; 2013 a 2023 no GFS e 2009 a 2019 no ICSD, conferida contra a variação em "
              "moeda local constante NGDPRPC). Ambos os eixos ficam em escala linear por haver valores negativos de "
              "crescimento e, no GFS, de investimento líquido de vendas de terras em Singapura. Reta por mínimos "
              "quadrados simples (mesmo peso por país). Regiões pela classificação do Banco Mundial. Abre na base "
              "ICSD, de cobertura global; a GFS só tem os países que reportam 10 anos completos do governo geral ao "
              "FMI e deixa de fora economias que investem e crescem muito, como China e Índia, o que muda o sinal da "
              "reta. O crescimento da Irlanda está inflado pela transferência de patentes de multinacionais para o "
              "país em 2015, quando o PIB real subiu cerca de 25%; ele mede pouco a renda dos irlandeses."),
        fonte="FMI (GFS, ICSD e World Economic Outlook) e FtM",
        pontoPadrao=dict(cor=CINZA, opacidade=0.55),
        regioes=REGIOES_DISP,
        dicaModelo=["{n}", "Investimento público (média 10 anos): {y:1}% do PIB",
                    "Cresc. real do PIB per capita (10 anos): {x:1}% ({cagr:1}% ao ano)",
                    "PIB (PPC): US$ {pib:0} bilhões", "População: {pop:1} milhões"],
        variantes=[vc3, vc4, vc1, vc2],
    )
    for k in ("legenda", "eixoX", "eixoY", "pontos", "reta"):
        g_inv10[k] = vc3[k]

    # Gráfico D: razão investimento público / privado vs PIB per capita (FMI ICSD, 2001 a 2019)
    # Preços correntes: FBCF do governo geral (P51G_S13) e do setor privado (P51G_PS) em moeda local.
    g_v = icsd_serie("P51G_S13_V_XDC", ANO_ICSD_INI)
    p_v = icsd_serie("P51G_PS_V_XDC", ANO_ICSD_INI)
    p_q = icsd_serie("P51G_PS_Q_POGDP_PT", ANO_ICSD_INI)
    pib_v = icsd_serie("B1GQ_V_XDC", ANO_ICSD_INI)
    wb_fbcf = {}
    for r_wb in json.loads(baixar("https://api.worldbank.org/v2/country/all/indicator/NE.GDI.FTOT.ZS"
                                  "?date=%s:%s&format=json&per_page=20000" % (ANO_ICSD_INI, ANO_ICSD_FIM)))[1]:
        if r_wb["value"] is not None:
            wb_fbcf.setdefault(r_wb["countryiso3code"], {})[r_wb["date"]] = float(r_wb["value"])
    razao, pub_pib, priv_pib = {}, {}, {}
    n_conf_q, difs_wb = 0, []
    for c in g_v:
        for y in anos_icsd:
            if y not in g_v[c] or y not in p_v.get(c, {}) or p_v[c][y] <= 0 or g_v[c][y] <= 0:
                continue
            rz = g_v[c][y] / p_v[c][y] * 100
            razao.setdefault(c, {})[y] = rz
            # a razão em preços correntes tem de bater com a razão das participações em preços constantes
            if y in icsd.get(c, {}) and y in p_q.get(c, {}) and p_q[c][y] > 0:
                rq = icsd[c][y] / p_q[c][y] * 100
                conferir(abs(rz / rq - 1) <= 0.001, "ICSD razão pub/priv corrente != constante em %s %s (%.3f x %.3f)"
                         % (c, y, rz, rq))
                n_conf_q += 1
            if y in pib_v.get(c, {}) and pib_v[c][y] > 0:
                pub_pib.setdefault(c, {})[y] = g_v[c][y] / pib_v[c][y] * 100
                priv_pib.setdefault(c, {})[y] = p_v[c][y] / pib_v[c][y] * 100
                if y in wb_fbcf.get(c, {}):
                    difs_wb.append(pub_pib[c][y] + priv_pib[c][y] - wb_fbcf[c][y])
    difs_wb.sort()
    med_wb = difs_wb[len(difs_wb) // 2]
    med_abs_wb = sorted(abs(d) for d in difs_wb)[len(difs_wb) // 2]
    conferir(n_conf_q >= 2000, "conferência insuficiente da razão pub/priv (%d pares)" % n_conf_q)
    conferir(len(difs_wb) >= 2000 and abs(med_wb) <= 0.5 and med_abs_wb <= 1.0,
             "público + privado do ICSD não bate com a FBCF do Banco Mundial (mediana %.2f, |mediana| %.2f, %d pares)"
             % (med_wb, med_abs_wb, len(difs_wb)))
    print("  ICSD razão pub/priv conferida (%d pares corrente x constante); (pub+priv)/PIB - FBCF do Banco Mundial: "
          "mediana %+.2f p.p., mediana absoluta %.2f p.p. (%d pares); Brasil %s: %.1f%%"
          % (n_conf_q, med_wb, med_abs_wb, len(difs_wb), ANO_ICSD_FIM, razao[DESTAQUE][ANO_ICSD_FIM]))

    def extra_razao(c, ano):
        e = {}
        if ano in pub_pib.get(c, {}):
            e.update(gpib=round(pub_pib[c][ano], 1), ppib=round(priv_pib[c][ano], 1))
        return e

    rot_y_razao = "Investimento público em % do privado (escala logarítmica)"
    tit_razao = "Investimento público em %% do privado vs PIB per capita, %s" % ANO_ICSD_FIM
    nota_razao = lambda v: "%s%% do privado" % br(v)
    vr1 = montar_variante_anual(
        "Países com 1 milhão de habitantes ou mais", razao, anos_icsd, ANO_ICSD_FIM,
        lambda c, a: pop[c][a] >= 1e6, rot_y_razao, zero_y=False, fixar_y=False, log_y=True,
        nota_fn=nota_razao, extra_fn=extra_razao, unid="% do privado", imprime_tag="Razão pub/priv ICSD (≥1M)")
    vr2 = montar_variante_anual(
        "Todos os países (inclui microestados)", razao, anos_icsd, ANO_ICSD_FIM,
        lambda c, a: True, rot_y_razao, zero_y=False, fixar_y=False, log_y=True,
        nota_fn=nota_razao, extra_fn=extra_razao, unid="% do privado")
    g_razao = dict(
        id="investimento-publico-privado-pib-per-capita",
        tipo="dispersao",
        titulo=tit_razao,
        subtitulo="Investimento do governo geral em % do investimento privado e PIB per capita em PPC; bolha pelo PIB",
        nota=("Razão entre a formação bruta de capital fixo do governo geral (P51G_S13) e a do setor privado (P51G_PS) "
              "no Investment and Capital Stock Dataset (ICSD) do FMI, em preços correntes e moeda local: 100%% quer dizer "
              "que o governo investe tanto quanto o setor privado; 20%%, que investe 20 para cada 100 do privado. No ICSD, "
              "o setor privado é o investimento total menos o do governo geral, então inclui as empresas estatais; "
              "público + privado bate com a formação bruta de capital fixo do Banco Mundial (diferença absoluta mediana de "
              "%s p.p. do PIB). A série oficial termina em %s. Os dois eixos estão em escala logarítmica: o PIB per capita "
              "vai de cerca de US$ 1 mil a mais de US$ 100 mil, e a razão vai de cerca de 5%% a centenas de por cento "
              "(acima de 100%% em países com setor privado pequeno ou dados atípicos, como a Venezuela). A reta é "
              "ajustada sobre o logaritmo das duas variáveis. Na caixa, as participações no PIB estão em preços correntes "
              "(podem diferir um pouco das do gráfico de investimento público, em preços de 2017). Regiões pela "
              "classificação do Banco Mundial."
              % (br(med_abs_wb, 1), ANO_ICSD_FIM)),
        fonte="FMI (ICSD e World Economic Outlook), Banco Mundial e FtM",
        pontoPadrao=dict(cor=CINZA, opacidade=0.55),
        regioes=REGIOES_DISP,
        dicaModelo=["{n}", "Investimento público: {y:1}% do privado",
                    "Público: {gpib:1}% do PIB; privado: {ppib:1}% do PIB", "PIB per capita (PPC): US$ {x:0}",
                    "PIB (PPC): US$ {pib:0} bilhões", "População: {pop:1} milhões"],
        variantes=[vr1, vr2],
    )
    for k in ("legenda", "eixoX", "eixoY", "pontos", "reta"):
        g_razao[k] = vr1[k]

    # Gráfico E: medidas de política industrial (Juhász et al., 2010 a 2022) vs PIB per capita em PPC
    pi_todas, pi_gerais, n_ip, n_conj, n_bloco, ano_pi0, ano_pi1 = politica_industrial()
    print("  Política industrial (JLOP %s-%s): %d medidas IP; %d de um só país (%d gerais), %d conjuntas e %d de "
          "blocos fora; Brasil %d (%d gerais), EUA %d (%d gerais)"
          % (ano_pi0, ano_pi1, n_ip, sum(pi_todas.values()), sum(pi_gerais.values()), n_conj, n_bloco,
             pi_todas.get(DESTAQUE, 0), pi_gerais.get(DESTAQUE, 0), pi_todas.get("USA", 0), pi_gerais.get("USA", 0)))
    pct_esp = 100 * (1 - sum(pi_gerais.values()) / sum(pi_todas.values()))
    y_pib = ANO_PI_X

    def variante_pi(rot, pi, rot_y, nome_med, filtro, imprime_tag=""):
        lista = sorted(c for c in pi if y_pib in ppc.get(c, {}) and y_pib in pop.get(c, {})
                       and y_pib in pppgdp.get(c, {}) and c in NOMES and c in reg and filtro(c))
        conferir(len(lista) >= 60 and DESTAQUE in lista, "%s: amostra pequena (%d países)" % (rot, len(lista)))
        xs = [ppc[c][y_pib] for c in lista]
        ys = [pi[c] for c in lista]
        a, b, r, ep_b = ols_xy(xs, ys, log_x=True, log_y=True)
        if imprime_tag:
            sem_weo = sorted(c for c in pi if y_pib not in ppc.get(c, {}))
            print("  %s (%d países, %d Latam, %d BRICS+Turquia): log10(medidas) = %.2f + %.2f·log10(PIB pc), r = %+.2f; "
                  "Brasil %d contra %.0f da reta; sem PIB per capita no WEO: %s"
                  % (imprime_tag, len(lista), sum(1 for c in lista if reg[c] == "latam"),
                     sum(1 for c in lista if c in BRICS_TUR), a, b, r, pi[DESTAQUE],
                     10 ** (a + b * math.log10(ppc[DESTAQUE][y_pib])), ", ".join(sem_weo) or "nenhum"))
        pontos = []
        for c in sorted(lista, key=lambda k: -pppgdp[k][y_pib]):
            extra = dict(grupo="brics") if c in BRICS_TUR else None
            pontos.append(ponto_meta(c, y_pib, round(ppc[c][y_pib], 0), pi[c],
                                     nota_br="%s %s" % (br(pi[c], 0), nome_med), extra=extra))
        pontos.sort(key=lambda q: 1 if q.get("destaque") else 0)
        return dict(
            rot=rot,
            legenda=[dict(rot="Brasil", cor=VERMELHO), dict(rot="Demais países (%d)" % (len(lista) - 1), cor=CINZA),
                     dict(rot="Tendência linear (r = %s)" % br(r, 2).replace("-", "−"), cor="linha:" + BRANCO)],
            pontos=pontos,
            reta=dict(a=round(a, 4), b=round(b, 4), de=round(min(xs), 0), ate=round(max(xs), 0), cor=BRANCO),
            eixoX=dict(unidade="usd", log=True, min=round(min(xs) / 1.15, 0), max=round(max(xs) * 1.15, 0),
                       rot="PIB per capita em %s (US$ internacionais em PPC, escala logarítmica)" % y_pib),
            eixoY=dict(unidade="n", log=True, zero=False, rot=rot_y),
        )

    rot_g = "Medidas gerais de política industrial, %s a %s (escala logarítmica)" % (ano_pi0, ano_pi1)
    rot_t = "Todas as medidas de política industrial, %s a %s (escala logarítmica)" % (ano_pi0, ano_pi1)
    um_milhao = lambda c: pop[c][y_pib] >= 1e6
    vp1 = variante_pi("Medidas gerais (≥ 1 milhão hab.)", pi_gerais, rot_g, "medidas gerais", um_milhao,
                      imprime_tag="Política industrial, gerais (≥1M)")
    vp2 = variante_pi("Medidas gerais (todos os países)", pi_gerais, rot_g, "medidas gerais", lambda c: True)
    vp3 = variante_pi("Todas as medidas (≥ 1 milhão hab.)", pi_todas, rot_t, "medidas", um_milhao,
                      imprime_tag="Política industrial, todas (≥1M)")
    vp4 = variante_pi("Todas as medidas (todos os países)", pi_todas, rot_t, "medidas", lambda c: True)
    g_pi = dict(
        id="politica-industrial-pib-per-capita",
        tipo="dispersao",
        titulo="Política industrial vs PIB per capita",
        subtitulo="Número de medidas de política industrial (%s a %s) e PIB per capita em PPC (%s); bolha pelo PIB"
        % (ano_pi0, ano_pi1, y_pib),
        nota=("Medidas anunciadas de %s a %s e classificadas como política industrial por Juhász, Lane, Oehlsen e "
              "Pérez (2025), a partir do Global Trade Alert. A versão padrão conta só as medidas gerais (programas e "
              "regras) e exclui as operações para uma empresa específica (%s%% do total), que inflam países que "
              "publicam cada empréstimo, como o BNDES. Medidas conjuntas de vários países e de blocos ficam fora. É o "
              "número de medidas, não o valor gasto, e a cobertura é maior nas economias grandes; países sem medidas "
              "não aparecem. PIB per capita e PIB em PPC de %s (FMI). Eixos em escala logarítmica. O BRICS inclui a "
              "Arábia Saudita."
              % (ano_pi0, ano_pi1, br(pct_esp, 0), y_pib)),
        fonte="Juhász, Lane, Oehlsen e Pérez (2025), Global Trade Alert, FMI (World Economic Outlook) e FtM",
        pontoPadrao=dict(cor=CINZA, opacidade=0.55),
        regioes=REGIOES_DISP + [dict(id="brics", rot="BRICS + Turquia")],
        dicaModelo=["{n}", "Medidas de política industrial (%s a %s): {y:0}" % (ano_pi0, ano_pi1),
                    "PIB per capita (PPC, %s): US$ {x:0}" % y_pib,
                    "PIB (PPC): US$ {pib:0} bilhões", "População: {pop:1} milhões"],
        variantes=[vp1, vp2, vp3, vp4],
    )
    for k in ("legenda", "eixoX", "eixoY", "pontos", "reta"):
        g_pi[k] = vp1[k]

    return [g_social, g_inv, g_inv10, g_razao, g_pi]


def main():
    gasto, ed = weo("GGX_NGDP")
    ppc, _ = weo("PPPPC")
    ngdprppppc, _ = weo("NGDPRPPPPC")
    ngdprpc, _ = weo("NGDPRPC")
    pop, _ = weo("LP")
    ggx, _ = weo("GGX")
    ngdp, _ = weo("NGDP")
    pppgdp, _ = weo("PPPGDP")
    reg = regioes_wb()
    ocde_set = set(MEMBROS_OCDE)
    print("  WEO, datas das séries:", ", ".join(sorted(ed)))

    def paises_de(ano):
        return sorted(c for c in gasto if ano in gasto[c] and ano in ppc.get(c, {}) and ano in pop.get(c, {})
                      and ano in pppgdp.get(c, {}))

    anos = [str(y) for y in range(int(ANO_INI), int(ANO) + 1)]
    for ano in anos:
        lista = paises_de(ano)
        for c in lista:
            g = gasto[c][ano]
            if ano in ggx.get(c, {}) and ano in ngdp.get(c, {}) and ngdp[c][ano]:
                calc = ggx[c][ano] / ngdp[c][ano] * 100
                tol = TOL_GGX.get(c, 0.05)
                conferir(abs(calc - g) <= tol, "GGX/NGDP de %s %s (%.3f) != GGX_NGDP (%.3f)" % (c, ano, calc, g))
            if pop[c][ano]:
                calc = pppgdp[c][ano] / pop[c][ano]
                conferir(abs(calc / ppc[c][ano] - 1) <= 0.005,
                         "PPPGDP/LP de %s %s (%.0f) != PPPPC (%.0f)" % (c, ano, calc, ppc[c][ano]))
            conferir(c in NOMES and c in reg, "país sem nome ou região: %s" % c)
            conferir(0 < g < 150 and ppc[c][ano] > 100, "valor suspeito em %s %s" % (c, ano))
        conferir(len(lista) >= 150 and DESTAQUE in lista and "USA" in lista,
                 "amostra pequena em %s (%d países)" % (ano, len(lista)))

    # o raio é fixo entre os anos: o maior PIB em PPC de ANO (China) tem o maior raio
    ref = max(pppgdp[c][ANO] for c in paises_de(ANO))

    # eixo Y até 100% do PIB: os países-ano acima disso (Timor-Leste, Líbia e microestados do Pacífico)
    # não são desenhados, mas ficam na reta; a nota diz quais são
    Y_MAX_DISP = 100

    def quadro(lista, ano, imprime=False):
        a, b, r, ep_b = ols_xy([ppc[c][ano] for c in lista], [gasto[c][ano] for c in lista], log_x=True)
        n = len(lista)
        if imprime:
            bx, by = ppc[DESTAQUE][ano], gasto[DESTAQUE][ano]
            print("  %s, %d países: gasto = %.2f + %.2f·log10(PIB pc) (ep %.2f), r = %+.2f; Brasil %.2f%% contra %.2f%% "
                  "da reta" % (ano, n, a, b, ep_b, r, by, a + b * math.log10(bx)))
        pontos = []
        for c in sorted(lista, key=lambda k: -pppgdp[k][ano]):
            g, x, p, y = gasto[c][ano], ppc[c][ano], pop[c][ano], pppgdp[c][ano]
            ponto = dict(x=round(x, 0), y=round(g, 2), raio=round(0.7 + 3.3 * math.sqrt(y / ref), 3),
                         n=NOMES[c], reg=reg[c], pib=round(y / 1e9, 0), pop=round(p / 1e6, 1))
            if c in ocde_set:
                ponto["ocde"] = 1
            if g > Y_MAX_DISP:
                ponto["oculto"] = 1     # acima do teto do eixo: entra na reta, mas não é desenhado
            if c == DESTAQUE:
                ponto.update(destaque=True, rot=NOMES[c], nota="%s%% do PIB" % br(g), cor=VERMELHO, opacidade=1)
            elif c in ROTULADOS:
                ponto["rot"] = NOMES[c]
            pontos.append(ponto)
        pontos.sort(key=lambda q: 1 if q.get("destaque") else 0)   # o Brasil por cima
        return dict(
            legenda=[dict(rot="Brasil", cor=VERMELHO), dict(rot="Demais países (%d)" % (n - 1), cor=CINZA),
                     dict(rot="Tendência linear (r = %s)" % br(r, 2).replace("-", "−"), cor="linha:" + BRANCO)],
            pontos=pontos,
            reta=dict(a=round(a, 4), b=round(b, 4), de=round(min(ppc[c][ano] for c in lista), 0),
                      ate=round(max(ppc[c][ano] for c in lista), 0), cor=BRANCO),
        )

    omitidos = {}   # rótulo da variante -> {país: [anos]}

    def faixas(anos_c):
        ys, out, i = sorted(int(a) for a in anos_c), [], 0
        while i < len(ys):
            j = i
            while j + 1 < len(ys) and ys[j + 1] == ys[j] + 1:
                j += 1
            out.append(str(ys[i]) if i == j else ("%d e %d" % (ys[i], ys[j]) if j == i + 1 else "%d a %d" % (ys[i], ys[j])))
            i = j + 1
        return out[0] if len(out) == 1 else ", ".join(out[:-1]) + " e " + out[-1]

    def variante(rot, filtro):
        fora = omitidos.setdefault(rot, {})
        for ano in anos:
            for c in paises_de(ano):
                if filtro(c, ano) and gasto[c][ano] > Y_MAX_DISP:
                    fora.setdefault(c, []).append(ano)
        listas = {ano: [c for c in paises_de(ano) if filtro(c, ano)] for ano in anos}
        quadros = {ano: quadro(listas[ano], ano, imprime=ano in (ANO_INI, ANO)) for ano in anos}
        todos = [(ppc[c][ano], gasto[c][ano]) for ano in anos for c in listas[ano]]
        x_min, x_max = min(v[0] for v in todos), max(v[0] for v in todos)
        v = dict(rot=rot, anoPadrao=ANO, quadros=quadros,
                 eixoX=dict(unidade="usd", log=True, min=round(x_min / 1.15, 0), max=round(x_max * 1.15, 0),
                            rot="PIB per capita (US$ internacionais em PPC, escala logarítmica)"),
                 eixoY=dict(unidade="pct1", rot="Gasto do governo geral (% do PIB)", zero=True,
                            max=Y_MAX_DISP))
        v.update(quadros[ANO])
        return v

    v1 = variante("Países com 1 milhão de habitantes ou mais", lambda c, ano: pop[c][ano] >= 1e6)
    v2 = variante("Todos os países (inclui microestados)", lambda c, ano: True)
    f1, f2 = omitidos[v1["rot"]], omitidos[v2["rot"]]
    so_f2 = {c: a for c, a in f2.items() if c not in f1}
    conferir(all(sorted(f2[c]) == sorted(f1[c]) for c in f1), "omitidos diferentes entre as versões")
    lista_f = lambda d: "; ".join("%s (%s)" % (NOMES[c], faixas(a)) for c, a in sorted(d.items(), key=lambda kv: NOMES[kv[0]]))
    nota_omit = ("Eixo vertical limitado a 100%% do PIB: os países acima disso não aparecem no gráfico no ano em que "
                 "passam do teto, mas continuam na reta, no r e na contagem de países: %s." % lista_f(f1))
    if so_f2:
        nota_omit += " Na versão com todos os países, também %s." % lista_f(so_f2)
    print("  " + nota_omit)
    g_disp = dict(
        id="gasto-publico-pib-per-capita-2026",
        tipo="dispersao",
        titulo="Gasto público em %% do PIB vs PIB per capita, %s" % ANO,
        subtitulo="Despesa do governo geral (% do PIB) e PIB per capita em PPC; tamanho da bolha pelo PIB",
        nota=("Despesa total do governo geral, inclusive juros da dívida (GGX_NGDP do FMI). PIB per capita em "
              "paridade de poder de compra, em dólares internacionais correntes (PPPPC), no eixo em escala "
              "logarítmica. Tamanho da bolha proporcional ao PIB em PPC (PPPGDP), na mesma escala em todos os anos. "
              "Anos de %s a %s, no World Economic Outlook de set/2026; %s é estimativa do FMI e %s também pode ser, "
              "conforme o país. Reta de tendência por mínimos quadrados do gasto sobre o logaritmo do PIB per capita, "
              "com o mesmo peso para cada país. Regiões pela classificação do Banco Mundial. " % (ANO_INI, ANO, ANO, int(ANO) - 1))
        + nota_omit,
        fonte="FMI (World Economic Outlook) e FtM",
        pontoPadrao=dict(cor=CINZA, opacidade=0.55),
        regioes=REGIOES_DISP,
        dicaModelo=["{n}", "Gasto do governo: {y:1}% do PIB", "PIB per capita (PPC): US$ {x:0}",
                    "PIB (PPC): US$ {pib:0} bilhões", "População: {pop:1} milhões"],
        variantes=[v1, v2],
    )
    for k in ("legenda", "eixoX", "eixoY", "pontos", "reta"):
        g_disp[k] = v1[k]
    meses = sorted((int(d.split("/")[2]), int(d.split("/")[0])) for d in ed)
    referencia = "%04d-%02d" % meses[-1]

    graficos_disp = [g_disp] + dispersoes_extras(ppc, ngdprppppc, ngdprpc, pop, pppgdp, reg, ref)
    graficos_hist = historico(gasto)

    hoje = datetime.date.today().isoformat()
    doc = dict(assunto="Gasto público", grupo="Análises Variadas",
               fonte="FMI, OCDE, Banco Mundial, BIS, Our World in Data e FtM", referencia=referencia, atualizado=hoje, formato="artigo",
               secoes=[dict(titulo="O gasto ao longo do tempo", texto="", fontes=[], figuras=[], graficos=graficos_hist),
                       dict(titulo="Gasto público e renda", texto="", fontes=[], figuras=[], graficos=graficos_disp),
                       dict(titulo="Crédito ao setor não financeiro", texto="", fontes=[], figuras=[],
                            graficos=[credito_bis()]),
                       dict(titulo="Aposentadorias", texto="", fontes=[], figuras=[], graficos=aposentadorias())])
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    print("gravado", SAIDA)


if __name__ == "__main__":
    sys.exit(main())
