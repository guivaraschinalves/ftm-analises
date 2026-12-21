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


def colunas_datafolha(linhas):
    """A mesma série em colunas empilhadas: uma coluna por pesquisa (eixo de categorias,
    espaçamento igual), com o resto até 100% (outras respostas, nenhum e não sabe) em cinza."""
    n = len(linhas)
    idx = [str(i) for i in range(n)]
    # rótulo no primeiro levantamento de cada ano, pulando anos que ficariam a menos de
    # 3 colunas do rótulo anterior (a dica de cada coluna traz o mês e o campo)
    anos, cats, ultimo = set(), [], -99
    for i, l in enumerate(linhas):
        ano = l["chave"][:4]
        rot = ano not in anos and i - ultimo >= 3
        cats.append(ano if rot else "")
        if rot:
            ultimo = i
        anos.add(ano)
    longas = ["%s/%s (campo: %s)" % (MESES_CURTOS[int(l["chave"][5:]) - 1], l["chave"][:4], l["campo"]) for l in linhas]

    def faixa(de, ate):
        dentro = [i for i, l in enumerate(linhas) if de <= l["chave"] <= ate]
        return (str(dentro[0]), str(dentro[-1])) if dentro else None
    pres = []
    for p in PRESIDENTES:
        f = faixa(p["de"], p["ate"])
        if f:
            pres.append(dict(nome=p["nome"], de=f[0], ate=f[1]))
    series = []
    for c in CORES:
        series.append(dict(nome=NOMES[c], cor=CORES[c], tipo="barra",
                           dados=[[idx[i], l["v"][c]] for i, l in enumerate(linhas)]))
    resto = [100 - sum(l["v"].values()) for l in linhas]
    if min(resto) < 0:
        raise RuntimeError("Datafolha: categorias passam de 100% em alguma pesquisa")
    series.append(dict(nome="Outras respostas e não sabe", cor="#8A8A86", tipo="barra",
                       dados=[[idx[i], r] for i, r in enumerate(resto)]))
    return dict(
        id="lula12-principal-problema-colunas",
        titulo="Principal problema do país por pesquisa, 1996 a 2026",
        subtitulo="% dos entrevistados, resposta espontânea e única; economia inclui inflação",
        unidade="pct0", barra=1, eixo=dict(min=0, max=100),
        categorias=cats, categoriasLongas=longas, categoriasInclinadas=True,
        presidentes=pres,
        fonte="Datafolha (Avaliação de governo) e FtM",
        series=series)


MESES_CURTOS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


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
    return g_pares, g_comp, ult, brutos, comp


def main():
    linhas = pesquisas_datafolha()
    g_df = grafico_datafolha(linhas)
    g_pares, g_comp, ult, brutos, comp = idh()
    hoje = datetime.date.today()
    doc = dict(assunto="12 anos de Lula", grupo="Análises Variadas",
               fonte="Datafolha e PNUD (Relatório de Desenvolvimento Humano 2026)",
               referencia="2026-10", atualizado=hoje.isoformat(), formato="artigo",
               secoes=[dict(titulo="Principal problema do país", texto="", graficos=[g_df, colunas_datafolha(linhas)]),
                       dict(titulo="IDH", texto="", graficos=[g_pares, g_comp])])

    print("Datafolha: %d pesquisas, %s a %s" % (len(linhas), linhas[0]["campo"], linhas[-1]["campo"]))
    for l in linhas[-3:]:
        print("  %s %-16s %s" % (l["chave"], l["campo"], l["v"]))
    print("IDH 2025:", ", ".join("%s %.3f" % kv for kv in ult.items()))
    for ano in (2002, 2010, 2022, 2025):
        b = brutos[ano]
        print("  Brasil %d: vida %.1f anos, esperados %.1f, médios %.1f, RNB pc %.0f US$ PPC 2021" %
              (ano, b["le"], b["eys"], b["mys"], b["gni"]))
    print("  componentes 2025: " + ", ".join("%s %.3f" % (k, v[-1][1]) for k, v in comp.items()))
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print("gravado %s (%d KB)" % (os.path.relpath(SAIDA, RAIZ), os.path.getsize(SAIDA) // 1024))


if __name__ == "__main__":
    main()
