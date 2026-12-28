# -*- coding: utf-8 -*-
"""Seção "Micron" de "Lucro no exterior e imposto das empresas dos EUA": receita de memória NAND.

Lê insumos/micron/micron-nand-receita.xlsx, extraída por script dos relatórios 10-K e 10-Q da Micron (SEC);
o link do relatório de cada trimestre está na planilha. Não se atualiza sozinha.
Critério antigo: chips combinados (NAND + DRAM) contam como NAND; até o ano fiscal de 2017 soma as vendas à
Intel (Non-Trade). Critério atual: desde o ano fiscal de 2020, com o de 2019 refeito pela empresa.
Anos fiscais de 2006 a 2009: só há percentual arredondado, sem valor em US$.

impostos_empresas_eua.py importa secao(). Rodado sozinho, troca só esta seção no JSON.
"""
import datetime
import json
import os
import sys

from cingapura import BRANCO, CINZA, RAIZ, SAIDA, abas

PLANILHA = os.path.join(RAIZ, "insumos", "micron", "micron-nand-receita.xlsx")
TITULO, DEPOIS_DE = "Micron", "Contas públicas da Irlanda e de Cingapura"
FIM = {1: 11, 2: 2, 3: 5, 4: 8}   # último mês cheio de cada trimestre fiscal
CRITERIOS = [("antigo", "Critério antigo", CINZA),
             ("atual", "Critério atual", BRANCO)]


def conferir(ok, msg):
    if not ok:
        sys.exit("ERRO micron: " + msg)


def registros(linhas):
    cab = linhas[0]
    return [{n: l.get(i) for i, n in cab.items()} for l in linhas[1:]]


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
    return dict(titulo=TITULO, graficos=[g])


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
    for v in nova["graficos"][0]["variantes"]:
        print(v["rot"], [(s["nome"], s["dados"][0], s["dados"][-1]) for s in v["series"]])


if __name__ == "__main__":
    sys.exit(main())
