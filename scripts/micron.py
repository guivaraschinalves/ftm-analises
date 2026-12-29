# -*- coding: utf-8 -*-
"""Seção "Micron" de "Lucro no exterior e imposto das empresas dos EUA": receita de memória NAND e impostos em Cingapura.

Lê insumos/micron/micron-nand-receita.xlsx, extraída por script dos relatórios 10-K e 10-Q da Micron (SEC);
o link do relatório de cada trimestre está na planilha. Não se atualiza sozinha.
Critério antigo: chips combinados (NAND + DRAM) contam como NAND; até o ano fiscal de 2017 soma as vendas à
Intel (Non-Trade). Critério atual: desde o ano fiscal de 2020, com o de 2019 refeito pela empresa.
Anos fiscais de 2006 a 2009: só há percentual arredondado, sem valor em US$.

Impostos: insumos/micron/incentivos-fiscais.csv (10-K, com o link de cada ano; vazio: a empresa diz que não foi
relevante) e arrecadacao-cingapura-eua.csv (SingStat M130501, receita tributária; câmbio médio do mês, Fed/FRED EXSIUS;
Monthly Treasury Statement, imposto de renda das empresas), nos 12 meses que mais se aproximam do ano fiscal de 2026.
A Micron não publica o imposto provisionado em Cingapura, só o imposto mínimo; o total é estimativa: imposto_cingapura().

impostos_empresas_eua.py importa secao(). Rodado sozinho, troca só esta seção no JSON.
"""
import csv
import datetime
import json
import os
import sys

from cingapura import AZUL, BRANCO, CINZA, RAIZ, SAIDA, VERMELHO, abas

PLANILHA = os.path.join(RAIZ, "insumos", "micron", "micron-nand-receita.xlsx")
TITULO, DEPOIS_DE = "Micron", "Contas públicas da Irlanda e de Cingapura"
FIM = {1: 11, 2: 2, 3: 5, 4: 8}   # último mês cheio de cada trimestre fiscal
CRITERIOS = [("antigo", "Critério antigo", CINZA),
             ("atual", "Critério atual", BRANCO)]
# nota de imposto de renda do 10-K do ano fiscal de 2026 (nota 18), US$ milhões
FY26 = dict(diferenca_21=5968, incentivos=11220, minimo=9030, imposto_exterior=14180 + 95, lucro_exterior=94852)
ALIQ_EUA, ALIQ_SG = 0.21, 0.17


def conferir(ok, msg):
    if not ok:
        sys.exit("ERRO micron: " + msg)


def registros(linhas):
    cab = linhas[0]
    return [{n: l.get(i) for i, n in cab.items()} for l in linhas[1:]]


def ler_csv(nome):
    with open(os.path.join(RAIZ, "insumos", "micron", nome), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def imposto_cingapura():
    """Imposto provisionado em Cingapura no ano fiscal de 2026, US$ milhões (estimativa).

    Imposto = 17% do lucro L - incentivos + imposto mínimo; e 21% de L - imposto = diferença publicada na conciliação.
    """
    f = FY26
    lucro = (f["diferenca_21"] - f["incentivos"] + f["minimo"]) / (ALIQ_EUA - ALIQ_SG)
    imp = ALIQ_SG * lucro - f["incentivos"] + f["minimo"]
    conferir(lucro <= f["lucro_exterior"] and f["minimo"] < imp <= f["imposto_exterior"], "estimativa fora dos totais do exterior")
    conferir(0.14 < imp / lucro < 0.155, "alíquota efetiva de %.3f, longe do mínimo de 15%%" % (imp / lucro))
    return imp


def barras(nome, cor, d, **extra):
    return dict(nome=nome, cor=cor, tipo="barra", dados=[[str(i), v] for i, v in d], **extra)


def incentivos():
    linhas = ler_csv("incentivos-fiscais.csv")
    conferir([int(r["ano_fiscal"]) for r in linhas] == list(range(2017, 2027)), "incentivos: falta ano")
    num = lambda x: float(x) if x else None
    antes, depois = [], []
    for i, r in enumerate(linhas):
        luc, a, d = (num(r[c]) for c in ("lucro_antes_do_imposto_us_mi", "incentivo_antes_do_minimo_us_mi", "incentivo_depois_do_minimo_us_mi"))
        antes += [(i, a, luc)] if a else []
        depois += [(i + 1, d, luc)] if d else []
    # a empresa publica os três números de 2026, arredondados; o líquido inclui um pouco de outros países
    conferir(len(depois) == 1 and abs(antes[-1][1] - FY26["minimo"] - depois[0][1]) <= 30, "incentivos de 2026 não fecham")
    anos = [r["ano_fiscal"] for r in linhas]
    var = lambda rot, unidade, f: dict(
        rot=rot, unidade=unidade, categorias=anos + ["2026"], barra=0.7,
        categoriasLongas=anos[:-1] + ["2026, antes do mínimo de 15%", "2026, depois do mínimo de 15%"],
        series=[barras("Antes do imposto mínimo de 15%", AZUL, [(i, f(v, l)) for i, v, l in antes], valores=True),
                barras("Depois", VERMELHO, [(i, f(v, l)) for i, v, l in depois], valores=True)])
    return dict(id="micron-incentivos-cingapura", titulo="Micron: imposto poupado com incentivos fiscais, sobretudo em Cingapura",
                subtitulo="Por ano fiscal, antes e depois do imposto mínimo de 15%", fonte="Micron (relatórios 10-K) e FtM",
                nota="Lucro: antes do imposto, no mundo todo. O imposto mínimo de Cingapura vale para a Micron desde o ano fiscal de 2026, encerrado em 3/set/2026. "
                     "2023 e 2024: a empresa informa que o valor não foi relevante. A Micron cita incentivos em mais de um país, com Cingapura como o principal.",
                variantes=[var("% do lucro", "pct1", lambda v, l: round(100 * v / l, 1)),
                           var("US$ bilhões", "ind", lambda v, l: round(v / 1000, 3))])


def provisao():
    m = ler_csv("arrecadacao-cingapura-eua.csv")
    conferir([r["mes"] for r in m] == ["2025-%02d" % i for i in range(9, 13)] + ["2026-%02d" % i for i in range(1, 9)], "arrecadação: falta mês")
    sg = sum(float(r["cingapura_arrecadacao_tributaria_s_mi"]) / float(r["cambio_s_por_us"]) for r in m)
    eua = sum(float(r["eua_imposto_empresas_us_mi"]) for r in m)
    minimo, total = FY26["minimo"], imposto_cingapura()
    pct = lambda x: [(i, round(100 * x / t, 1)) for i, t in enumerate((sg, eua))]
    bi = lambda *v: [(i, round(x / 1000, 3)) for i, x in v]
    return dict(id="micron-provisao-cingapura", titulo="Micron: imposto provisionado em Cingapura ante a arrecadação de Cingapura e dos EUA",
                subtitulo="Ano fiscal de 2026; arrecadação em 12 meses até ago/2026", barra=0.6, valores=True, agrupadas=True,
                fonte="Micron (relatório 10-K), SingStat, Tesouro dos EUA, Fed e FtM",
                nota="Provisionado: registrado no balanço, não pago; no mesmo ano fiscal, a Micron pagou US$ 0,48 bi em Cingapura. O imposto mínimo de 15% é informado pela Micron. "
                     "O total é estimativa do FtM, com a alíquota de 17% de Cingapura, os incentivos e a diferença ante os 21% dos EUA; o teto é todo o imposto da empresa fora dos EUA, US$ 14,3 bi. "
                     "Arrecadação de Cingapura convertida pelo câmbio médio de cada mês.",
                variantes=[dict(rot="% da arrecadação", unidade="pct1", categorias=["Arrecadação total de Cingapura", "Imposto das empresas nos EUA"],
                                series=[barras("Só o imposto mínimo de 15%", CINZA, pct(minimo)), barras("Total provisionado (estimativa)", AZUL, pct(total))]),
                           dict(rot="US$ bilhões", unidade="ind", agrupadas=False,
                                categorias=["Micron: mínimo de 15%", "Micron: total (est.)", "Cingapura: arrecadação", "EUA: imposto das empresas"],
                                categoriasLongas=["Micron: imposto mínimo de 15%", "Micron: total provisionado em Cingapura (estimativa)",
                                                  "Cingapura: arrecadação total de impostos", "EUA: arrecadação do imposto das empresas"],
                                series=[barras("Provisão da Micron", AZUL, bi((0, minimo), (1, total)), valores=True),
                                        barras("Arrecadação", CINZA, bi((2, sg), (3, eua)), valores=True)])])


def secao():
    ab = abas(PLANILHA)
    tri, anual = registros(ab["Trimestral"]), registros(ab["Anual"])
    val, pct = {c[0]: {} for c in CRITERIOS}, {c[0]: {} for c in CRITERIOS}
    for r in tri:
        fy, q, c = int(r["ano_fiscal"]), int(r["trimestre"]), r["criterio"]
        k = "%d-%02d" % (fy - (q == 1), FIM[q])
        nand, tot = r["nand_us_mi"], r["total_us_mi"]
        if nand is not None:
            conferir(abs(100 * nand / tot - r["nand_pct"]) < 0.006, "participação em %s" % k)
            val[c][k] = nand / 1000
            pct[c][k] = 100 * nand / tot
        else:
            conferir(fy < 2010, "%s sem valor em US$" % k)
            pct[c][k] = r["nand_pct"]
    # identidade: os quatro trimestres somam o ano que a empresa publica no 10-K
    n = 0
    for r in anual:
        fy, c = int(r["ano_fiscal"]), {"antigo": "antigo", "intermediário": "antigo", "atual": "atual"}[r["criterio"]]
        if (c == "antigo" and r["criterio"] != ("antigo" if fy <= 2017 else "intermediário")):
            continue
        ks = ["%d-%02d" % (fy - (q == 1), FIM[q]) for q in (1, 2, 3, 4)]
        if all(k in val[c] for k in ks):
            conferir(abs(sum(val[c][k] for k in ks) - r["nand_us_mi"] / 1000) < 0.0015, "trimestres não somam o ano fiscal de %d (%s)" % (fy, c))
            n += 1
    conferir(n >= 18, "só %d anos conferidos" % n)

    def series(d, casas):
        return [dict(nome=nome, cor=cor, dados=[[k, round(v, casas)] for k, v in sorted(d[c].items())],
                     **(dict(rotulo=True) if c == "atual" else dict(largura=4))) for c, nome, cor in CRITERIOS]
    g = dict(id="micron-nand-receita", titulo="Micron: receita de memória NAND",
             subtitulo="Por trimestre fiscal, no mundo todo", buracoMax=3, fonte="Micron (relatórios 10-K e 10-Q) e FtM",
             nota="Data: último mês cheio do trimestre fiscal. Valores em US$ desde set-nov/2009; antes, a empresa só publicava o percentual arredondado. "
                  "Critério antigo: chips que combinam NAND e DRAM contam como NAND, com as vendas à Intel até ago/2017. Critério atual: esses chips são divididos entre os dois.",
             variantes=[dict(rot="US$ bilhões", unidade="usd-bi2", series=series(val, 3)),
                        dict(rot="% da receita total", unidade="pct1", series=series(pct, 1))])
    return dict(titulo=TITULO, graficos=[incentivos(), provisao(), g])


def main():
    with open(SAIDA, encoding="utf-8") as f:
        doc = json.load(f)
    nova = secao()
    resto = [s for s in doc["secoes"] if s["titulo"] != TITULO]
    i = [s["titulo"] for s in resto].index(DEPOIS_DE) + 1
    doc["secoes"] = resto[:i] + [nova] + resto[i:]
    from impostos_empresas_eua import conferir_linhas
    doc["atualizado"] = datetime.date.today().isoformat()
    conferir_linhas(doc)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, allow_nan=False, indent=1)
    for g in nova["graficos"]:
        for v in g["variantes"]:
            print(g["id"], v["rot"], [(s["nome"], s["dados"] if len(s["dados"]) < 12 else (s["dados"][0], s["dados"][-1])) for s in v["series"]])


if __name__ == "__main__":
    sys.exit(main())
