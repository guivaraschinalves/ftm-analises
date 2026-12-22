#!/usr/bin/env python3
"""12 anos de Lula: dados/lula-12-anos.json.

Pedido de 21/12/2026 (roteiro do Fernando Ulrich, "12 anos de Lula. Nossa vida
melhorou?"): os governos Lula (2003 a 2010 e 2023 a 2026) dentro da série longa.
Dois conjuntos de gráficos, só gráficos (sem texto):

1. Principal problema do país, Datafolha. A pergunta é a mesma desde junho de
   1996: "Considerando as áreas que são de responsabilidade do governo federal,
   na sua opinião qual é o principal problema do país hoje?" (espontânea e
   única, em % do total da amostra). O Datafolha não tem API nem planilha: os
   números ficam na constante DATAFOLHA, transcritos das tabelas históricas dos
   PDFs oficiais (URL e página em cada bloco). Trocar a cada nova pesquisa: o
   bloco do governo Lula 3 vem da pesquisa mais recente (13 e 14/10/2026).
   Conferências: cada bloco foi comparado contra os outros PDFs que repetem a
   mesma tabela (ver CONFERIDO_EM); aqui o script confere a soma das categorias,
   as datas e os fatos que o próprio Datafolha escreve no texto dos relatórios
   (desemprego liderou sozinho de 1996 a 2006; violência liderou em mar/2007
   com 31%; corrupção liderou pela primeira vez em nov/2015, com 34%; na
   pesquisa de out/2026, violência 20% e saúde 18%).

   Quebra de categoria: até 2022 as tabelas trazem "Economia" e "Inflação" em
   linhas separadas; a partir das pesquisas de 2023 as duas são uma linha só
   ("Economia/ crise econômica/ inflação/ preço elevado dos alimentos"). Para a
   série ficar comparável, antes de 2023 a linha do gráfico é a soma das duas
   (cada uma já arredondada pelo Datafolha). A mesma pesquisa de set e dez/2023
   aparece separada no PDF de dez/2023 (8+2 e 6+2) e somada nos de 2025 e 2026
   (10 e 8): a soma bate.

2. IDH, PNUD (Relatório de Desenvolvimento Humano 2026). Série harmonizada de
   1990 a 2025 (cada relatório recalcula a série inteira; não misturar edições),
   do CSV "Composite indices complete time series", conferida contra a Tabela 2
   do anexo estatístico (HDI trends). Os componentes do Brasil são refeitos com
   as metas do PNUD (nota técnica do RDH) e o IDH refeito como média geométrica
   dos três tem de bater com o publicado.

3. Segurança pública: lula_12_anos_seguranca.py (SIM/DataSUS, UNODC, Anuário
   Brasileiro de Segurança Pública 2026, Sinesp/MJSP e Sinase); fontes,
   definições e conferências no cabeçalho daquele arquivo.

4. Trabalho e empreendedorismo: lula_12_anos_trabalho.py (IBGE: PNAD, PME, PNAD
   Contínua, IPCA, INPC e Demografia das Empresas; MTE via Ipeadata; FGV Ibre;
   CVM; Tax Foundation; Banco Mundial), com quebras e conferências no cabeçalho.

5. Saúde, saneamento e alimentação: lula_12_anos_saude.py (IBGE: Projeções da
   População, ODS, PNAD, PNAD Contínua e POF; Ministério da Saúde: SI-PNI, Sinan e
   CNES; OMS e Unicef; ANS; Banco Mundial), com quebras e conferências no cabeçalho.

6. Educação: lula_12_anos_educacao.py (OCDE: PISA; Inep: Ideb; Ação Educativa e
   Instituto Itaú: Inaf; IBGE: PNAD e PNAD Contínua), com quebras e conferências
   no cabeçalho.

7. Prioridades no Better Life Index da OCDE: lula_12_anos_bli.py (tabela da OCDE
   com o peso médio de cada tema por país, nas cópias do Internet Archive), com
   a leitura dos dados e as conferências no cabeçalho.

8. Contas do governo, custo de vida, renda, pobreza, dívida e moradia:
   lula_12_anos_economia.py (Tesouro, FMI, Banco Central, Dieese, IBGE e Banco
   Mundial), com quebras e conferências no cabeçalho.
"""
import csv
import datetime
import io
import json
import math
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAIDA = os.path.join(RAIZ, "dados", "lula-12-anos.json")

AZUL, VERMELHO, VERDE, AZUL_ESCURO, AZUL_CLARO, VINHO, AMARELO = (
    "#4F81BD", "#C0504D", "#9BBB59", "#1F497D", "#8EB4E3", "#632523", "#FFFF00")
BRANCO = "#FFFFFF"

# ---------------------------------------------------------------- Datafolha
D1511 = "http://media.folha.uol.com.br/datafolha/2015/11/30/avaliacao_dilma.pdf"
D2312 = "https://media.folha.uol.com.br/datafolha/2023/12/11/f3ud7l1.pdf"
O2610 = "https://media.folha.uol.com.br/datafolha/2026/10/16/2sq1uhzy7x0w7caugz-gotqrxffgtdsqnx7qkfqfhs0.pdf"
CONFERIDO_EM = {
    # bloco: outros PDFs oficiais com a mesma tabela, comparados número a número em 21/12/2026
    "Dilma 1": ["D1511 p. 46", "2018/06/22 6daa046c... p. 17"],
    "Dilma 2": ["D1511 p. 47 (até nov/2015)", "2018/06/22 p. 18"],
    "Temer": ["2018/06/22 p. 19 (até jun/2018)"],
    "Lula 3": ["D2312 p. 13 (set e dez/2023)", "2025/12/15 p. 7", "2026/03/12 p. 6", "2026/07/27 p. 11"],
}
CATS = ["saude", "violencia", "economia", "inflacao", "desemprego", "corrupcao", "educacao", "fome"]
# DATAFOLHA (trocar a cada nova pesquisa; transcrito em 21/12/2026).
# "*" (menos de 0,5%) e "-" (nenhuma menção) entram como 0.
# Lula 2: a coluna de 19-20/03/07 aparece duas vezes na tabela do Datafolha; entra uma vez.
DATAFOLHA = [
    dict(bloco="FHC", pdf=D1511, pagina=43,
         campo=["24-25/06/96", "05-06/05/97", "15-17/12/97", "10-11/12/98", "14-15/09/99", "13-15/12/99",
                "19-20/06/00", "12-15/12/00", "21/03/01", "25-28/06/01", "12-14/12/01", "20-21/02/02",
                "04-05/07/02", "19-20/09/02", "09-11/12/02"],
         saude=[15, 14, 15, 16, 12, 9, 10, 12, 12, 9, 11, 10, 10, 8, 7],
         violencia=[2, 5, 2, 3, 6, 8, 13, 12, 10, 7, 10, 21, 19, 18, 14],
         economia=[3, 3, 3, 4, 2, 2, 2, 2, 3, 2, 2, 2, 3, 2, 3],
         inflacao=[0, 0, 0, 0, 0, 1, 1, 2, 1, 1, 1, 1, 2, 1, 5],
         desemprego=[33, 39, 38, 49, 51, 53, 48, 39, 37, 33, 31, 32, 35, 42, 34],
         corrupcao=[4, 3, 1, 1, 2, 3, 3, 3, 2, 5, 7, 3, 1, 1, 2],
         educacao=[8, 7, 10, 7, 4, 4, 6, 6, 7, 4, 5, 5, 5, 6, 3],
         fome=[7, 8, 8, 5, 5, 5, 4, 9, 6, 14, 13, 9, 6, 5, 15]),
    dict(bloco="Lula 1", pdf=D1511, pagina=44,
         campo=["31/03-01/04/03", "24-25/06/03", "28-29/10/03", "08-15/12/03", "1/3/2004", "14-17/12/04",
                "31/05-01/06/05", "13/12/2006"],
         saude=[6, 7, 10, 8, 7, 10, 15, 17],
         violencia=[18, 15, 10, 13, 11, 14, 13, 16],
         economia=[2, 2, 2, 2, 2, 1, 2, 2],
         inflacao=[2, 2, 1, 1, 1, 1, 1, 1],
         desemprego=[31, 42, 46, 41, 49, 36, 37, 27],
         corrupcao=[2, 1, 1, 2, 1, 2, 3, 6],
         educacao=[4, 3, 4, 4, 4, 4, 5, 9],
         fome=[22, 12, 12, 15, 12, 15, 8, 8]),
    dict(bloco="Lula 2", pdf=D1511, pagina=45,
         campo=["19-20/03/07", "26-29/11/07", "25-27/03/08", "25-28/11/08", "16-19/03/09", "14-18/12/09",
                "13-15/09/10", "17-19/11/10"],
         saude=[11, 21, 29, 25, 21, 27, 34, 28],
         violencia=[31, 21, 17, 16, 15, 16, 19, 23],
         economia=[2, 1, 1, 4, 5, 2, 1, 1],
         inflacao=[0, 1, 1, 2, 2, 1, 0, 1],
         desemprego=[22, 18, 20, 18, 23, 14, 10, 9],
         corrupcao=[3, 7, 5, 3, 4, 9, 4, 6],
         educacao=[9, 10, 7, 9, 8, 8, 11, 9],
         fome=[7, 5, 4, 6, 4, 6, 3, 6]),
    dict(bloco="Dilma 1", pdf=D2312, pagina=17,
         campo=["15-16/3/11", "18-19/1/12", "13/12/12", "27-28/6/13", "10-11/2/14", "2-3/4/14", "6-10/6/14",
                "2-3/12/14"],
         saude=[31, 39, 40, 48, 45, 34, 38, 43],
         violencia=[16, 14, 20, 10, 18, 20, 15, 18],
         economia=[1, 1, 1, 2, 0, 1, 1, 3],
         inflacao=[1, 1, 1, 2, 1, 1, 2, 2],
         desemprego=[11, 9, 6, 4, 4, 5, 5, 4],
         corrupcao=[3, 7, 4, 11, 10, 13, 14, 9],
         educacao=[12, 8, 11, 13, 9, 11, 10, 9],
         fome=[7, 5, 3, 2, 2, 3, 2, 1]),
    dict(bloco="Dilma 2", pdf=D2312, pagina=16,
         campo=["03-05/02/15", "09-10/04/15", "17-18/06/15", "25-26/11/15", "17-18/03/16"],
         saude=[26, 23, 22, 16, 17],
         violencia=[14, 7, 7, 8, 4],
         economia=[2, 4, 8, 5, 7],
         inflacao=[3, 9, 8, 3, 3],
         desemprego=[6, 8, 11, 10, 14],
         corrupcao=[21, 22, 21, 34, 37],
         educacao=[9, 10, 10, 8, 5],
         fome=[2, 1, 1, 2, 1]),
    dict(bloco="Temer", pdf=D2312, pagina=15,
         campo=["14-15/07/16", "07-08/12/16", "21-23/06/17", "27-28/09/17", "29-30/11/17", "11-13/04/18",
                "06-07/06/18", "10/09/18", "18-19/12/18"],
         saude=[17, 33, 22, 24, 25, 19, 18, 23, 22],
         violencia=[6, 5, 8, 10, 8, 13, 9, 20, 18],
         economia=[4, 6, 5, 6, 6, 4, 8, 4, 4],
         inflacao=[3, 2, 1, 1, 1, 1, 2, 0, 0],
         desemprego=[16, 16, 17, 18, 19, 13, 14, 14, 13],
         corrupcao=[32, 16, 22, 18, 15, 21, 18, 14, 20],
         educacao=[6, 10, 11, 10, 9, 10, 8, 12, 10],
         fome=[2, 2, 1, 1, 1, 2, 2, 1, 2]),
    dict(bloco="Bolsonaro", pdf=D2312, pagina=14,
         campo=["04-05/07/19", "29-30/08/19", "05-06/12/19", "08-10/12/20", "13-15/09/21", "13-16/12/21",
                "22-23/03/22", "27-28/07/22", "19-20/12/22"],
         saude=[18, 18, 19, 30, 24, 26, 22, 20, 21],
         violencia=[19, 11, 13, 4, 3, 3, 3, 6, 6],
         economia=[8, 7, 8, 8, 13, 12, 15, 13, 9],
         inflacao=[1, 1, 0, 2, 9, 7, 10, 9, 4],
         desemprego=[14, 15, 13, 13, 13, 14, 12, 10, 10],
         corrupcao=[7, 9, 8, 7, 5, 4, 5, 3, 9],
         educacao=[15, 15, 14, 6, 6, 7, 9, 9, 11],
         fome=[1, 1, 2, 2, 6, 8, 6, 10, 12]),
    # a partir daqui "economia" já inclui inflação e preço dos alimentos (inflacao=None)
    dict(bloco="Lula 3", pdf=O2610, pagina=22,
         campo=["12 e 13/09/2023", "05/12/2023", "12 e 13/12/2024", "01 a 03/04/2025", "02 a 04/12/2025",
                "03 a 05/03/26", "22 e 23/07/26", "13 e 14/10/26"],
         saude=[17, 23, 21, 22, 20, 21, 21, 18],
         violencia=[17, 10, 12, 11, 16, 19, 17, 20],
         economia=[10, 8, 12, 22, 11, 11, 14, 15],
         inflacao=None,
         desemprego=[9, 7, 8, 5, 6, 4, 5, 4],
         corrupcao=[6, 8, 7, 7, 8, 9, 9, 7],
         educacao=[11, 10, 8, 9, 9, 9, 8, 6],
         fome=[6, 7, 7, 4, 4, 3, 3, 3]),
]
# texto do relatório de out/2026 (p. 17 do mesmo PDF), para conferir a tabela
TEXTO_OUT_2026 = dict(violencia=20, saude=18, economia=15, corrupcao=7, educacao=6, desemprego=4, fome=3)

# Todas as categorias das três pesquisas de 2026 (mar, jul e out), da tabela
# histórica da p. 22 do PDF de out/2026 (O2610), transcritas em 21/12/2026.
# "-" (nenhuma menção) entra como 0. Ordem e rótulos curtos nossos; as sete
# primeiras repetem as do gráfico e são conferidas contra DATAFOLHA.
CAMPOS_2026 = ["03 a 05/03/26", "22 e 23/07/26", "13 e 14/10/26"]
ROTULOS_2026 = ["Mar/2026", "Jul/2026", "Out/2026"]
TODAS_2026 = [
    ("violencia", "Violência e segurança", [19, 17, 20]),
    ("saude", "Saúde", [21, 21, 18]),
    ("economia", "Economia e inflação", [11, 14, 15]),
    ("corrupcao", "Corrupção", [9, 9, 7]),
    ("educacao", "Educação", [9, 8, 6]),
    ("desemprego", "Desemprego", [4, 5, 4]),
    ("fome", "Fome e miséria", [3, 3, 3]),
    ("impostos", "Impostos altos", [1, 1, 3]),
    ("desigualdade", "Desigualdade social", [3, 2, 2]),
    ("administracao", "Má administração", [2, 1, 1]),
    ("gasto", "Gasto público e orçamento", [0, 0, 1]),
    ("impunidade", "Impunidade e leis", [1, 0, 1]),
    ("salario", "Salário", [2, 1, 1]),
    ("politica", "Política e políticos", [1, 1, 1]),
    ("habitacao", "Habitação", [1, 1, 1]),
    ("infraestrutura", "Infraestrutura", [1, 1, 0]),
    ("presidente", "Presidente", [1, 0, 0]),
]
RESTO_2026 = [
    ("Outras respostas", [7, 4, 7]),
    ("Todas, tudo", [0, 1, 1]),
    ("Nenhum", [1, 1, 2]),
    ("Não sabe", [6, 6, 7]),
]
# texto do relatório de out/2026 (p. 17): out/2026 e, entre parênteses no texto, jul/2026
TEXTO_OUT_2026_JUL = dict(violencia=17, saude=21, economia=14, corrupcao=9, educacao=8, desemprego=5, fome=3,
                          impostos=1, desigualdade=2)
TEXTO_OUT_2026_EXTRA = dict(impostos=3, desigualdade=2)

# Última divulgação de outros institutos sobre o mesmo tema, para comparar com o
# Datafolha de out/2026. Nenhum dos dois publica PDF oficial desta rodada, então
# os valores foram transcritos em 21/12/2026 e são conferidos abaixo.
# Quaest/Pax, Pesquisa Nacional de Segurança e Tecnologia, campo 12 a 15/09/2026,
# divulgada em 18/09/2026: lista completa no texto de NSC Total e Gazeta do Povo.
QUAEST_CAMPO = "set/2026"
QUAEST = [("Violência", 28), ("Corrupção", 22), ("Economia", 19), ("Saúde", 15),
          ("Desemprego", 5), ("Educação", 5), ("Infraestrutura", 1)]
QUAEST_RESTO = [("Outros", 2), ("Não sabe ou não respondeu", 4)]
QUAEST_TEXTO = dict(Violência=28, Corrupção=22, Economia=19, Saúde=15)  # Gazeta do Povo
# AtlasIntel/Bloomberg, campo 11 a 14/12/2026, divulgada em 16/12/2026: gráfico da
# AtlasIntel reproduzido pela CartaCapital, em décimos de ponto percentual; cada
# pessoa pode citar mais de um problema. Os oito primeiros estão no texto da CNN.
ATLAS_CAMPO = "dez/2026"
ATLAS = [("Corrupção", 573), ("Criminalidade e tráfico de drogas", 529), ("Situação da saúde", 225),
         ("Situação da educação", 213), ("Mau funcionamento da justiça", 168),
         ("Violência contra a mulher e feminicídio", 163), ("Impostos altos e ambiente de negócios", 147),
         ("Economia e inflação", 143), ("Extremismo e polarização política", 125),
         ("Pobreza, desemprego e desigualdade", 116), ("Enfraquecimento da democracia", 83),
         ("Equilíbrio fiscal e gestão das finanças públicas", 78), ("Degradação do meio ambiente", 76),
         ("Racismo, homofobia e xenofobia", 75), ("Endividamento das famílias", 64), ("Violência policial", 58),
         ("Conservadorismo", 29), ("Mudança dos valores tradicionais", 29),
         ("Ameaças externas (guerras e terrorismo)", 8), ("Estradas, portos e aeroportos", 5),
         ("Migração e controle das fronteiras", 3)]
ATLAS_RESTO = [("Outro", 7)]
ATLAS_TEXTO = [573, 529, 225, 213, 168, 163, 147, 143]  # CNN Brasil, 16/12/2026

NOMES = dict(saude="Saúde", violencia="Violência e segurança", economia="Economia e inflação",
             desemprego="Desemprego", corrupcao="Corrupção", educacao="Educação", fome="Fome e miséria")
CORES = dict(saude=AZUL, desemprego=VERMELHO, violencia=VERDE, corrupcao=AZUL_ESCURO, economia=AZUL_CLARO,
             educacao=VINHO, fome=AMARELO)

PRESIDENTES = [
    dict(nome="Collor", de="1990-03", ate="1992-09"),
    dict(nome="Itamar", de="1992-10", ate="1994-12"),
    dict(nome="FHC I", de="1995-01", ate="1998-12"),
    dict(nome="FHC II", de="1999-01", ate="2002-12"),
    dict(nome="Lula I", de="2003-01", ate="2006-12"),
    dict(nome="Lula II", de="2007-01", ate="2010-12"),
    dict(nome="Dilma I", de="2011-01", ate="2014-12"),
    dict(nome="Dilma II", de="2015-01", ate="2016-04"),
    dict(nome="Temer", de="2016-05", ate="2018-12"),
    dict(nome="Bolsonaro", de="2019-01", ate="2022-12"),
    dict(nome="Lula III", de="2023-01", ate="2026-12"),
]
SOMBRAS_LULA = [dict(de="2003-01", ate="2010-12"), dict(de="2023-01", ate="2026-12")]


def chave_campo(campo):
    """Mês do último dia de campo: "31/03-01/04/03" vira "2003-04"."""
    m = re.findall(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", campo)
    if not m:
        raise RuntimeError("data de campo ilegível: %r" % campo)
    _, mes, ano = m[-1]
    ano = int(ano)
    if ano < 100:
        ano += 2000 if ano < 50 else 1900
    return "%d-%02d" % (ano, int(mes))


def pesquisas_datafolha():
    linhas = []
    for b in DATAFOLHA:
        n = len(b["campo"])
        for c in CATS:
            if b[c] is not None and len(b[c]) != n:
                raise RuntimeError("Datafolha %s: %s tem %d valores para %d pesquisas" % (b["bloco"], c, len(b[c]), n))
        for i, campo in enumerate(b["campo"]):
            v = {c: b[c][i] for c in CATS if b[c] is not None}
            if b["inflacao"] is not None:
                v["economia"] = v["economia"] + v.pop("inflacao")
            if sum(v.values()) > 100:
                raise RuntimeError("Datafolha %s %s: categorias somam %d%%" % (b["bloco"], campo, sum(v.values())))
            linhas.append(dict(chave=chave_campo(campo), campo=campo, bloco=b["bloco"], v=v))
    chaves = [l["chave"] for l in linhas]
    if chaves != sorted(chaves) or len(set(chaves)) != len(chaves):
        raise RuntimeError("Datafolha: datas fora de ordem ou repetidas")
    if len(linhas) != 70:
        raise RuntimeError("Datafolha: esperava 70 pesquisas (jun/1996 a out/2026), vieram %d" % len(linhas))
    # fatos que o Datafolha escreve no texto dos relatórios
    for l in linhas:
        if l["chave"] <= "2006-12":
            outros = max(x for k, x in l["v"].items() if k != "desemprego")
            if l["v"]["desemprego"] <= outros:
                raise RuntimeError("Datafolha %s: desemprego deveria liderar sozinho (1996 a 2006)" % l["campo"])
    por = {l["chave"]: l["v"] for l in linhas}
    if por["2007-03"]["violencia"] != 31 or max(por["2007-03"].values()) != 31:
        raise RuntimeError("Datafolha mar/2007: violência deveria liderar com 31%")
    if por["2015-11"]["corrupcao"] != 34 or max(por["2015-11"].values()) != 34:
        raise RuntimeError("Datafolha nov/2015: corrupção deveria liderar com 34%")
    for l in linhas:
        if l["chave"] < "2015-11" and l["v"]["corrupcao"] >= max(l["v"].values()):
            raise RuntimeError("Datafolha %s: corrupção não liderava antes de nov/2015" % l["campo"])
    if any(por["2026-10"][k] != x for k, x in TEXTO_OUT_2026.items()):
        raise RuntimeError("Datafolha out/2026: tabela não bate com o texto do relatório")
    if (por["2023-09"]["economia"], por["2023-12"]["economia"]) != (8 + 2, 6 + 2):
        raise RuntimeError("Datafolha 2023: economia + inflação do PDF de dez/2023 não bate com a linha somada")
    return linhas


def grafico_datafolha(linhas):
    series = []
    for c in CORES:
        series.append(dict(nome=NOMES[c], cor=CORES[c], dados=[[l["chave"], l["v"][c]] for l in linhas]))
    return dict(
        id="lula12-principal-problema",
        titulo="Principal problema do país, 1996 a 2026",
        subtitulo="% dos entrevistados, resposta espontânea e única; economia inclui inflação; sombra: governos Lula",
        unidade="pct0", buracoMax=24, eixo=dict(min=0),
        presidentes=PRESIDENTES, sombras=SOMBRAS_LULA,
        fonte="Datafolha (Avaliação de governo)",
        series=series)


def tabela_problemas_2026(linhas):
    """Todas as respostas das pesquisas de 2026, na ordem da mais recente."""
    por_campo = {l["campo"]: l["v"] for l in linhas}
    if [l["campo"] for l in linhas if l["chave"] >= "2026-01"] != CAMPOS_2026:
        raise RuntimeError("Datafolha 2026: as pesquisas do ano mudaram, refazer TODAS_2026")
    for chave, nome, vals in TODAS_2026:
        if len(vals) != 3:
            raise RuntimeError("Datafolha 2026: %s não tem três valores" % nome)
        if chave in CATS:
            serie = [por_campo[c][chave] for c in CAMPOS_2026]
            if serie != vals:
                raise RuntimeError("Datafolha 2026: %s %s não bate com a série do gráfico %s" % (nome, vals, serie))
    ult = {chave: vals[2] for chave, _, vals in TODAS_2026}
    jul = {chave: vals[1] for chave, _, vals in TODAS_2026}
    for k, x in dict(TEXTO_OUT_2026, **TEXTO_OUT_2026_EXTRA).items():
        if ult[k] != x:
            raise RuntimeError("Datafolha out/2026: %s difere do texto do relatório" % k)
    for k, x in TEXTO_OUT_2026_JUL.items():
        if jul[k] != x:
            raise RuntimeError("Datafolha jul/2026: %s difere do texto do relatório de out" % k)
    resto = dict(RESTO_2026)
    if (resto["Nenhum"][2], resto["Não sabe"][2], resto["Não sabe"][1]) != (2, 7, 6):
        raise RuntimeError("Datafolha 2026: nenhum e não sabe diferem do texto do relatório")
    for j, rot in enumerate(ROTULOS_2026):
        soma = sum(v[j] for _, _, v in TODAS_2026) + sum(v[j] for _, v in RESTO_2026)
        if not 97 <= soma <= 103:
            raise RuntimeError("Datafolha %s: categorias somam %d%%" % (rot, soma))
        print("  tabela 2026: %s soma %d%%" % (rot, soma))

    def cel(x):
        return {"t": "%d%%" % x} if x else {"t": "-"}
    ordem = sorted(TODAS_2026, key=lambda t: (-t[2][2], -t[2][1], -t[2][0]))
    corpo = []
    for chave, nome, vals in ordem:
        pos = 1 + sum(1 for _, _, v in TODAS_2026 if v[2] > vals[2])
        corpo.append([{"t": "%dº" % pos if vals[2] else "-"}, {"t": nome, "forte": True}] + [cel(x) for x in vals])
    for nome, vals in RESTO_2026:
        corpo.append([{"t": ""}, {"t": nome}] + [cel(x) for x in vals])
    print("  tabela 2026: 1º %s; último com menção em out: %s" % (ordem[0][1], [n for _, n, v in ordem if v[2]][-1]))
    return dict(
        id="lula12-principal-problema-2026", tipo="tabela",
        titulo="Principal problema do país nas pesquisas de 2026",
        subtitulo="% dos entrevistados, resposta espontânea e única; posição na pesquisa de outubro",
        fonte="Datafolha (Avaliação de governo)",
        colunas=[{"rot": "Posição"}, {"rot": "Problema"}] + [{"rot": r, "num": True} for r in ROTULOS_2026],
        linhas=corpo)


def tabela_institutos():
    """Datafolha (out/2026), Quaest e AtlasIntel lado a lado, cada um na sua ordem."""
    df = sorted([(n, v[2]) for _, n, v in TODAS_2026 if v[2]],
                key=lambda t: (-t[1], -dict((n, v[1]) for _, n, v in TODAS_2026)[t[0]],
                               -dict((n, v[0]) for _, n, v in TODAS_2026)[t[0]]))
    df_resto = [(n, v[2]) for n, v in RESTO_2026 if v[2]]
    # conferências
    for nome, lista, resto, escala, faixa in (("Datafolha", df, df_resto, 1, (97, 103)),
                                             ("Quaest", QUAEST, QUAEST_RESTO, 1, (97, 103)),
                                             ("AtlasIntel", ATLAS, ATLAS_RESTO, 10, (2900, 2934))):
        vals = [v for _, v in lista]
        if vals != sorted(vals, reverse=True):
            raise RuntimeError("%s: itens fora de ordem decrescente" % nome)
        if len({n for n, _ in lista}) != len(lista):
            raise RuntimeError("%s: item repetido" % nome)
        soma = sum(vals) + sum(v for _, v in resto)
        if not faixa[0] <= soma <= faixa[1]:
            raise RuntimeError("%s: respostas somam %s" % (nome, soma))
        print("  comparação: %s soma %s%%, 1º %s" % (nome, soma / escala if escala > 1 else soma, lista[0][0]))
    q = dict(QUAEST)
    if any(q[k] != x for k, x in QUAEST_TEXTO.items()):
        raise RuntimeError("Quaest: lista difere do texto da Gazeta do Povo")
    if [v for _, v in ATLAS[:8]] != ATLAS_TEXTO:
        raise RuntimeError("AtlasIntel: oito primeiros diferem do texto da CNN")
    if sum(v for _, v in ATLAS) + sum(v for _, v in ATLAS_RESTO) != 2917:
        raise RuntimeError("AtlasIntel: soma das menções deveria ser 291,7%")

    def ranqueia(lista, escala):
        out = []
        for n, v in lista:
            pos = 1 + sum(1 for _, x in lista if x > v)
            txt = ("%.1f%%" % (v / 10)).replace(".", ",") if escala == 10 else "%d%%" % v
            out.append(({"t": "%dº %s" % (pos, n), "forte": True}, {"t": txt}))
        return out

    def resto_cel(lista, escala):
        return [({"t": n}, {"t": ("%.1f%%" % (v / 10)).replace(".", ",") if escala == 10 else "%d%%" % v})
                for n, v in lista]

    cols = [(ranqueia(df, 1), resto_cel(df_resto, 1)),
            (ranqueia(QUAEST, 1), resto_cel(QUAEST_RESTO, 1)),
            (ranqueia(ATLAS, 10), resto_cel(ATLAS_RESTO, 10))]
    vazio = ({"t": ""}, {"t": ""})
    corpo = []
    for i in range(max(len(c[0]) for c in cols)):
        corpo.append([x for c in cols for x in (c[0][i] if i < len(c[0]) else vazio)])
    for i in range(max(len(c[1]) for c in cols)):
        corpo.append([x for c in cols for x in (c[1][i] if i < len(c[1]) else vazio)])
    somas = [sum(v for _, v in df + df_resto), sum(v for _, v in QUAEST + QUAEST_RESTO),
             sum(v for _, v in ATLAS + ATLAS_RESTO)]
    corpo.append([{"t": "Soma", "forte": True}, {"t": "%d%%" % somas[0], "forte": True},
                  {"t": ""}, {"t": "%d%%" % somas[1], "forte": True},
                  {"t": ""}, {"t": ("%.1f%%" % (somas[2] / 10)).replace(".", ","), "forte": True}])
    return dict(
        id="lula12-principal-problema-institutos", tipo="tabela",
        titulo="Problemas do país mais citados na última pesquisa do Datafolha, da Quaest e da AtlasIntel",
        subtitulo="% dos entrevistados; na AtlasIntel cada pessoa pode citar mais de um problema",
        fonte="Datafolha (Avaliação de governo), Quaest/Pax (Pesquisa Nacional de Segurança e Tecnologia) "
              "e AtlasIntel/Bloomberg (Latam Pulse)",
        colunas=[{"rot": "Datafolha, out/2026"}, {"rot": "%", "num": True},
                 {"rot": "Quaest/Pax, " + QUAEST_CAMPO}, {"rot": "%", "num": True},
                 {"rot": "AtlasIntel/Bloomberg, " + ATLAS_CAMPO}, {"rot": "%", "num": True}],
        linhas=corpo)


def areas_datafolha(linhas):
    """A mesma série em áreas empilhadas, no eixo de datas do gráfico de linhas, com o
    resto até 100% (outras respostas, nenhum e não sabe) em cinza no topo."""
    series = []
    for c in CORES:
        series.append(dict(nome=NOMES[c], cor=CORES[c], tipo="barra",
                           dados=[[l["chave"], l["v"][c]] for l in linhas]))
    resto = [100 - sum(l["v"].values()) for l in linhas]
    if min(resto) < 0:
        raise RuntimeError("Datafolha: categorias passam de 100% em alguma pesquisa")
    series.append(dict(nome="Outras respostas e não sabe", cor="#8A8A86", tipo="barra",
                       dados=[[l["chave"], r] for l, r in zip(linhas, resto)]))
    print("  áreas: resto até 100%% vai de %d a %d; último (%s) %d" % (min(resto), max(resto), linhas[-1]["chave"], resto[-1]))
    return dict(
        id="lula12-principal-problema-areas",
        titulo="Principal problema do país, 1996 a 2026, em áreas empilhadas",
        subtitulo="% dos entrevistados, resposta espontânea e única; economia inclui inflação",
        unidade="pct0", areaEmpilhada=True, eixo=dict(min=0, max=100),
        presidentes=PRESIDENTES,
        fonte="Datafolha (Avaliação de governo) e FtM",
        series=series)


# ---------------------------------------------------------------- IDH
HDR_CSV = "https://hdr.undp.org/sites/default/files/2026_HDR/HDR26_Composite_indices_complete_time_series.csv"
HDR_TAB2 = "https://hdr.undp.org/sites/default/files/2026_HDR/HDR26_Statistical_Annex_HDI_Trends_Table.xlsx"
PARES = [  # iso3 no CSV, nome na Tabela 2, nome no gráfico, cor, traço
    ("BRA", "Brazil", "Brasil", BRANCO, None),
    ("CHL", "Chile", "Chile", AZUL, None),
    ("ARG", "Argentina", "Argentina", VERMELHO, None),
    ("MEX", "Mexico", "México", VERDE, None),
    ("COL", "Colombia", "Colômbia", AZUL_ESCURO, None),
    ("CHN", "China", "China", AZUL_CLARO, None),
    ("ZZH.LAC", "Latin America and the Caribbean", "América Latina e Caribe", "#8A8A86", "pontilhado"),
    ("ZZK.WORLD", "World", "Mundo", AMARELO, "pontilhado"),
]
ANOS = list(range(1990, 2026))


def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for tentativa in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:
            erro = e
    raise RuntimeError("falha ao baixar %s: %s" % (url, erro))


def tabela2(conteudo):
    """{país: {ano: IDH}} da Tabela 2 (HDI trends), lida só com a biblioteca padrão."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    z = zipfile.ZipFile(io.BytesIO(conteudo))
    textos = ["".join(t.text or "" for t in si.iter(ns + "t"))
              for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(ns + "si")]
    linhas = []
    for row in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(ns + "row"):
        r = {}
        for c in row.iter(ns + "c"):
            v = c.find(ns + "v")
            if v is not None:
                r[re.match(r"[A-Z]+", c.get("r")).group()] = textos[int(v.text)] if c.get("t") == "s" else v.text
        linhas.append(r)
    cab = next(r for r in linhas if r.get("B") == "Country")
    cols = {col: int(ano) for col, ano in cab.items() if col != "B" and re.fullmatch(r"\d{4}", ano or "")}
    if sorted(cols.values()) != [1990, 2000, 2010, 2020, 2022, 2023, 2024, 2025]:
        raise RuntimeError("Tabela 2 do RDH mudou de formato: %s" % sorted(cols.values()))
    out = {}
    for r in linhas:
        if r.get("B") and r is not cab:
            out[r["B"].strip()] = {ano: float(r[col]) for col, ano in cols.items()
                              if re.fullmatch(r"[0-9.]+", r.get(col) or "") and r[col] != ".."}
    return out


def componentes(lin, ano):
    """Índices de saúde, educação e renda pelas metas do PNUD (nota técnica do RDH)."""
    le, eys, mys, gni = (float(lin["%s_%d" % (k, ano)]) for k in ("le", "eys", "mys", "gnipc"))
    saude = (le - 20) / (85 - 20)
    educ = (min(eys, 18) / 18 + min(mys, 15) / 15) / 2
    renda = (math.log(min(max(gni, 100), 75000)) - math.log(100)) / (math.log(75000) - math.log(100))
    return saude, educ, renda, dict(le=le, eys=eys, mys=mys, gni=gni)


def idh():
    texto = baixar(HDR_CSV).decode("latin-1")
    csv_lin = {r["iso3"]: r for r in csv.DictReader(io.StringIO(texto))}
    t2 = tabela2(baixar(HDR_TAB2))
    series, ult = [], {}
    for iso, nome_t2, nome, cor, traco in PARES:
        lin = csv_lin[iso]
        dados = []
        for ano in ANOS:
            v = lin.get("hdi_%d" % ano, "")
            if v == "":
                raise RuntimeError("IDH %s %d vazio no CSV" % (iso, ano))
            dados.append(["%d-01" % ano, round(float(v), 3)])
        # segunda fonte: a Tabela 2 do anexo estatístico
        for ano, v2 in t2[nome_t2].items():
            v1 = float(lin["hdi_%d" % ano])
            if abs(v1 - v2) > 0.0005:
                raise RuntimeError("IDH %s %d: CSV %.3f contra Tabela 2 %.3f" % (iso, ano, v1, v2))
        s = dict(nome=nome, cor=cor, dados=dados)
        if iso == "BRA":
            s.update(largura=6, rotulo=True)
        if traco:
            s["traco"] = traco
        series.append(s)
        ult[nome] = dados[-1][1]
    # ordem de desenho: Brasil por último (por cima)
    series = series[1:] + series[:1]
    g_pares = dict(
        id="lula12-idh-pares",
        titulo="Índice de Desenvolvimento Humano, 1990 a 2025",
        subtitulo="Índice de 0 a 1; série harmonizada do RDH 2026; sombra: governos Lula",
        unidade="n3", buracoMax=12, eixo=dict(min=0.4), presidentes=PRESIDENTES, sombras=SOMBRAS_LULA,
        fonte="PNUD (Relatório de Desenvolvimento Humano 2026)", series=series)

    bra = csv_lin["BRA"]
    comp = {"Saúde": [], "Educação": [], "Renda": [], "IDH": []}
    brutos = {}
    for ano in ANOS:
        s, e, r, b = componentes(bra, ano)
        h = (s * e * r) ** (1 / 3)
        pub = float(bra["hdi_%d" % ano])
        if abs(h - pub) > 0.0015:
            raise RuntimeError("IDH Brasil %d: média geométrica %.4f contra publicado %.3f" % (ano, h, pub))
        k = "%d-01" % ano
        comp["Saúde"].append([k, round(s, 3)])
        comp["Educação"].append([k, round(e, 3)])
        comp["Renda"].append([k, round(r, 3)])
        comp["IDH"].append([k, round(pub, 3)])
        brutos[ano] = b
    g_comp = dict(
        id="lula12-idh-componentes",
        titulo="IDH do Brasil e seus três componentes, 1990 a 2025",
        subtitulo="Índices de 0 a 1; IDH é a média geométrica dos três, com peso igual; sombra: governos Lula",
        unidade="n3", buracoMax=12, presidentes=PRESIDENTES, sombras=SOMBRAS_LULA,
        fonte="PNUD (Relatório de Desenvolvimento Humano 2026) e FtM",
        series=[dict(nome="Saúde (expectativa de vida)", cor=AZUL, dados=comp["Saúde"]),
                dict(nome="Educação (anos de estudo)", cor=VERMELHO, dados=comp["Educação"]),
                dict(nome="Renda (RNB per capita em PPC)", cor=VERDE, dados=comp["Renda"]),
                dict(nome="IDH", cor=BRANCO, largura=6, rotulo=True, dados=comp["IDH"])])
    return g_pares, g_comp, ult, brutos, comp, csv_lin


# ---------------------------------------------------------------- componentes e ranking
# nomes em português: o dicionário do gasto_publico.py cobre quase todos; o resto aqui
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gasto_publico import NOMES as NOMES_GP  # noqa: E402
import lula_12_anos_seguranca as seguranca  # noqa: E402
import lula_12_anos_trabalho as trabalho  # noqa: E402
import lula_12_anos_saude as saude  # noqa: E402
import lula_12_anos_educacao as educ_mod  # noqa: E402
import lula_12_anos_bli as bli  # noqa: E402
import lula_12_anos_economia as economia  # noqa: E402
NOMES_PAISES = dict(NOMES_GP, CUB="Cuba", MCO="Mônaco", PSE="Palestina", HKG="Hong Kong", COD="Congo (RDC)", COG="Congo")
CINZA = "#8A8A86"
# início e fim de cada mandato: o ano da eleição (o país que Lula recebeu), o fim do
# 1º e do 2º mandato e o último dado do RDH 2026 (2025; o de 2026 sai no RDH 2027)
ANOS_RANKING = [(2002, "2002 (eleição)"), (2006, "2006 (fim do 1º mandato)"),
                (2010, "2010 (fim do 2º mandato)"), (2022, "2022 (eleição)"), (2025, "2025 (último dado)")]


def quebra_mys(csv_lin):
    """Ano em que os anos médios de estudo do Brasil caem mais de 1 ano de uma vez (quebra de
    fonte no RDH, não queda real); aborta se não houver exatamente uma."""
    b = csv_lin["BRA"]
    quedas = [a for a in ANOS[1:] if valor_csv(b, "mys", a) < valor_csv(b, "mys", a - 1) - 1]
    if len(quedas) != 1:
        raise RuntimeError("anos médios de estudo do Brasil: esperava uma quebra, achei %s" % quedas)
    return quedas[0]


def valor_csv(lin, campo, ano):
    v = lin.get("%s_%d" % (campo, ano), "")
    try:
        return float(v)
    except ValueError:
        return None


def educacao(lin, ano):
    e, m = valor_csv(lin, "eys", ano), valor_csv(lin, "mys", ano)
    return None if e is None or m is None else (min(e, 18) / 18 + min(m, 15) / 15) / 2


# medida: (título, unidade, subtítulo da unidade, leitor, casas no ranking, fonte com FtM?)
MEDIDAS = {
    "idh": ("IDH", "n3", "Índice de 0 a 1", lambda l, a: valor_csv(l, "hdi", a), 3),
    "vida": ("Expectativa de vida ao nascer", "anos1", "Anos", lambda l, a: valor_csv(l, "le", a), 1),
    "educ": ("Índice de educação do IDH", "n3", "Índice de 0 a 1, média dos anos esperados e dos anos médios de estudo",
             educacao, 3),
    "renda": ("Renda nacional bruta per capita", "usd", "US$ PPC de 2021", lambda l, a: valor_csv(l, "gnipc", a), 0),
}


def posicoes(csv_lin, medida, ano):
    """Posição de cada país (1 = maior valor; empate divide a posição), só países."""
    ler = MEDIDAS[medida][3]
    vals = {iso: ler(l, ano) for iso, l in csv_lin.items() if not iso.startswith("ZZ")}
    vals = {iso: v for iso, v in vals.items() if v is not None}
    ordem = sorted(vals, key=lambda i: -vals[i])
    pos = {iso: 1 + sum(1 for w in vals.values() if w > vals[iso]) for iso in vals}
    return vals, pos, ordem


def rankings(csv_lin):
    # conferência: a posição calculada no IDH de 2025 tem de ser a do RDH, país a país
    _, pos25, _ = posicoes(csv_lin, "idh", 2025)
    for iso, l in csv_lin.items():
        if l.get("hdi_rank_2025") and pos25.get(iso) != int(l["hdi_rank_2025"]):
            raise RuntimeError("ranking IDH 2025 %s: calculado %s contra RDH %s" % (iso, pos25.get(iso), l["hdi_rank_2025"]))
    cores_pares = {iso: cor for iso, _, _, cor, _ in PARES if not iso.startswith("ZZ")}
    # painel fixo (países com dado nos cinco anos) só para o log: o número de países muda
    graficos, resumo = [], {}
    for med, (nome, unid, sub_unid, ler, casas) in MEDIDAS.items():
        painel = set.intersection(*[set(posicoes(csv_lin, med, a)[0]) for a, _ in ANOS_RANKING])
        variantes = []
        for ano, rot in ANOS_RANKING:
            vals, pos, ordem = posicoes(csv_lin, med, ano)
            b = ordem.index("BRA")
            if b - 5 <= 5 or b + 5 >= len(ordem) - 5:
                raise RuntimeError("ranking %s %d: vizinhos do Brasil encostam nos primeiros ou últimos" % (med, ano))
            grupos = [ordem[:5], ordem[b - 5:b + 6], ordem[-5:]]
            itens = []
            for k, grupo in enumerate(grupos):
                if k:
                    itens.append(["…", None])
                for iso in grupo:
                    if iso not in NOMES_PAISES:
                        raise RuntimeError("sem nome em português para %s (%s)" % (iso, csv_lin[iso]["country"]))
                    v = round(vals[iso], casas) if casas else round(vals[iso])
                    if iso == "BRA":
                        itens.append(["%dº %s" % (pos[iso], NOMES_PAISES[iso]), v, BRANCO, True])
                    else:
                        itens.append(["%dº %s" % (pos[iso], NOMES_PAISES[iso]), v, cores_pares.get(iso, CINZA)])
            _, pos_p, _ = posicoes({i: csv_lin[i] for i in painel}, med, ano)
            resumo[(med, ano)] = (pos["BRA"], len(ordem), pos_p["BRA"], len(painel))
            sub = "%s; posição entre os %d países com dado no ano" % (sub_unid.split(",")[0], len(ordem))
            if ano < ANO_QUEBRA_MYS and med in ("idh", "educ"):
                sub += "; " + AVISO_QUEBRA
            # o motor junta " · rot" ao subtítulo da BASE e descarta o da variante;
            # aqui cada ano tem o seu (número de países, aviso), então o ano vai
            # escrito no próprio subtítulo e varianteNoSubtitulo fica False
            variantes.append(dict(rot=rot, itens=itens, subtitulo=sub + " · " + rot))
        g = dict(id="lula12-ranking-" + med, tipo="ranking",
                 titulo="%s: cinco primeiros, vizinhos do Brasil e cinco últimos" % nome,
                 subtitulo="%s; posição entre os países com dado no ano" % sub_unid.split(",")[0], unidade=unid,
                 fonte="PNUD (Relatório de Desenvolvimento Humano 2026) e FtM",
                 itens=variantes[0]["itens"], variantes=variantes, varianteNoSubtitulo=False)
        graficos.append(g)
    return graficos, resumo


EIXO_COMPONENTE = {"educ": dict(min=0.3), "renda": dict(min=0)}


def componentes_pares(csv_lin):
    """Os três componentes do IDH, Brasil contra os pares do gráfico do IDH, 1990 a 2025."""
    graficos = []
    for med, fonte_ftm in (("vida", False), ("educ", True), ("renda", False)):
        nome, unid, sub_unid, ler, casas = MEDIDAS[med]
        series = []
        for iso, _, nome_p, cor, traco in PARES:
            dados = []
            for ano in ANOS:
                v = ler(csv_lin[iso], ano)
                if v is None:
                    raise RuntimeError("%s %s %d vazio no CSV" % (med, iso, ano))
                dados.append(["%d-01" % ano, round(v, casas) if casas else round(v)])
            s = dict(nome=nome_p, cor=cor, dados=dados)
            if iso == "BRA":
                s.update(largura=6, rotulo=True)
            if traco:
                s["traco"] = traco
            series.append(s)
        series = series[1:] + series[:1]
        graficos.append(dict(
            id="lula12-componente-pares-" + med,
            titulo="%s, 1990 a 2025" % nome,
            subtitulo="%s; %ssombra: governos Lula" % (sub_unid, AVISO_QUEBRA + "; " if med == "educ" else ""),
            unidade=unid, buracoMax=12, presidentes=PRESIDENTES, sombras=SOMBRAS_LULA,
            fonte="PNUD (Relatório de Desenvolvimento Humano 2026)" + (" e FtM" if fonte_ftm else ""),
            series=series))
        if med in EIXO_COMPONENTE:
            graficos[-1]["eixo"] = EIXO_COMPONENTE[med]
    return graficos


def tabela_posicoes(resumo):
    """Posição do Brasil em cada medida e ano do ranking, tirada do mesmo
    cálculo dos gráficos de ranking."""
    linhas = []
    for med, (nome, *_resto) in MEDIDAS.items():
        cel = [{"t": nome, "forte": True}]
        for ano, _ in ANOS_RANKING:
            pos, n, _pp, _np = resumo[(med, ano)]
            cel.append({"t": "%dº de %d" % (pos, n)})
        linhas.append(cel)
    return dict(id="lula12-ranking-tabela", tipo="tabela",
                titulo="Posição do Brasil no IDH e nos componentes, 2002 a 2025",
                subtitulo="Posição entre os países com dado no ano; " + AVISO_QUEBRA,
                fonte="PNUD (Relatório de Desenvolvimento Humano 2026) e FtM",
                colunas=[{"rot": "Medida"}] + [{"rot": rot, "num": True} for _, rot in ANOS_RANKING],
                linhas=linhas)


def main():
    linhas = pesquisas_datafolha()
    g_df = grafico_datafolha(linhas)
    g_pares, g_comp, ult, brutos, comp, csv_lin = idh()
    global ANO_QUEBRA_MYS, AVISO_QUEBRA
    ANO_QUEBRA_MYS = quebra_mys(csv_lin)
    AVISO_QUEBRA = "anos de estudo do Brasil com quebra de série em %d" % ANO_QUEBRA_MYS
    g_rank, resumo = rankings(csv_lin)
    g_rank = [tabela_posicoes(resumo)] + g_rank
    g_cp = componentes_pares(csv_lin)
    sec_seg = seguranca.secoes(PRESIDENTES, SOMBRAS_LULA)
    sec_eco = economia.secoes(PRESIDENTES, SOMBRAS_LULA)
    sec_trab = trabalho.secoes(PRESIDENTES, SOMBRAS_LULA)
    sec_sau = saude.secoes(PRESIDENTES, SOMBRAS_LULA)
    sec_edu = educ_mod.secoes(PRESIDENTES, SOMBRAS_LULA)
    sec_bli = bli.secoes(PRESIDENTES, SOMBRAS_LULA)
    hoje = datetime.date.today()
    doc = dict(assunto="12 anos de Lula", grupo="Análises Variadas",
               fonte="Datafolha, Quaest, AtlasIntel, PNUD (Relatório de Desenvolvimento Humano 2026), "
                     "Ministério da Saúde (SIM), UNODC, FBSP (Anuário Brasileiro de Segurança Pública 2026), "
                     "Sinesp/MJSP, Sinase, IBGE (PNAD, PME, PNAD Contínua, IPCA, INPC e Demografia das Empresas), "
                     "MTE, FGV Ibre, CVM, Tax Foundation, Banco Mundial, Ministério da Saúde (SI-PNI, Sinan e CNES), "
                     "Tesouro Nacional, FMI, Banco Central, Dieese, IBGE (Contas Nacionais, POF e Síntese de Indicadores Sociais), "
                     "Ministério da Saúde (Vigitel), OMS, Unicef, ANS, OCDE (PISA), Inep (Ideb), Ação Educativa e Instituto Itaú (Inaf) e OCDE (Better Life Index)",
               referencia="2026-11", atualizado=hoje.isoformat(), formato="artigo",
               secoes=[dict(titulo="Principal problema do país", texto="", graficos=[g_df, areas_datafolha(linhas), tabela_problemas_2026(linhas),
                                                                                         tabela_institutos()])] + sec_bli + [
                       dict(titulo="IDH", texto="", graficos=[g_pares, g_comp]),
                       dict(titulo="Componentes do IDH: Brasil e pares", texto="", graficos=g_cp),
                       dict(titulo="Ranking do IDH e dos componentes", texto="", graficos=g_rank)] + sec_seg + sec_eco + sec_trab + sec_sau + sec_edu)

    print("Datafolha: %d pesquisas, %s a %s" % (len(linhas), linhas[0]["campo"], linhas[-1]["campo"]))
    for l in linhas[-3:]:
        print("  %s %-16s %s" % (l["chave"], l["campo"], l["v"]))
    print("IDH 2025:", ", ".join("%s %.3f" % kv for kv in ult.items()))
    for ano in (2002, 2010, 2022, 2025):
        b = brutos[ano]
        print("  Brasil %d: vida %.1f anos, esperados %.1f, médios %.1f, RNB pc %.0f US$ PPC 2021" %
              (ano, b["le"], b["eys"], b["mys"], b["gni"]))
    print("  componentes 2025: " + ", ".join("%s %.3f" % (k, v[-1][1]) for k, v in comp.items()))
    print("Posição do Brasil (todos os países com dado / painel fixo dos cinco anos):")
    for med in MEDIDAS:
        print("  %-5s " % med + "  ".join("%d: %d/%d (%d/%d)" % ((a,) + resumo[(med, a)]) for a, _ in ANOS_RANKING))
    for g in g_cp:
        print("  %s 2025: " % g["id"].split("-")[-1] + ", ".join("%s %s" % (s["nome"], s["dados"][-1][1]) for s in g["series"]))
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print("gravado %s (%d KB)" % (os.path.relpath(SAIDA, RAIZ), os.path.getsize(SAIDA) // 1024))


if __name__ == "__main__":
    main()
