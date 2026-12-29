# -*- coding: utf-8 -*-
"""Seção "Paraísos fiscais" de "Lucro no exterior e imposto das empresas dos EUA": tabela da FACT Coalition.

Lê insumos/fact-coalition/reducao-imposto-paraisos.csv, a tabela "Net Haven Tax Expense Reduction, By Jurisdiction"
em US$ milhões e com o sinal original (negativo: reduz o imposto), na versão de 17/12/2026 de
https://thefactcoalition.org/major-american-corporations-saved-billions-through-tax-havens/
Licença da fonte: CC BY-NC-SA 4.0 (uso não comercial, com crédito). Não se atualiza sozinha: a FACT revisa a tabela
quando saem balanços novos; para atualizar, troque o CSV e a data em VERSAO.
Nos gráficos o sinal é invertido: positivo é redução de imposto.

impostos_empresas_eua.py importa secao(). Rodado sozinho, troca só esta seção no JSON.
"""
import csv
import datetime
import json
import os
import sys

from cingapura import AZUL, RAIZ, SAIDA

CSV = os.path.join(RAIZ, "insumos", "fact-coalition", "reducao-imposto-paraisos.csv")
TITULO, DEPOIS_DE = "Paraísos fiscais", "Nvidia"
VERSAO = "17/12/2026"
FONTE = "FACT Coalition (balanços das empresas) e FtM"
VERMELHO, CINZA = "#C0504D", "#8a8a86"
PAISES = {"Bermuda": "Bermudas", "Cayman Islands": "Ilhas Cayman", "Cyprus": "Chipre", "Hong Kong": "Hong Kong", "Ireland": "Irlanda",
          "Jersey": "Jersey", "Luxembourg": "Luxemburgo", "Malta": "Malta", "Netherlands": "Países Baixos", "Puerto Rico": "Porto Rico",
          "Singapore": "Cingapura", "Switzerland": "Suíça", "UAE": "Emirados Árabes"}
NOMES = {"CocaCola": "Coca-Cola", "Ebay": "eBay", "Paypal": "PayPal", "Johnson and Johnson": "Johnson & Johnson", "Accenture PLC": "Accenture",
         "Arista Network": "Arista Networks", "AppLovin Corporation": "AppLovin", "Merck & Co": "Merck", "Micron Technology": "Micron",
         "Hewlett-Packard": "Hewlett Packard Enterprise", "Stryker Corp": "Stryker", "Tapestry Inc": "Tapestry", "PTC Inc": "PTC",
         "KLA Corp": "KLA", "Apollo Global Management": "Apollo", "Keurig Dr. Pepper": "Keurig Dr Pepper"}
# conferidos nos 10-K de 2026 (conciliação do imposto, US$ milhões)
BALANCOS = {("Micron", "Cingapura"): 5968 - 17, ("Apple", "Irlanda"): 3464 - 897, ("Apple", "Cingapura"): 5492 - 2510 - 311,
            ("Microsoft", "Irlanda"): 4301 - 809, ("Broadcom", "Cingapura"): 1710 + 4419 - 3351 + 59}


def conferir(ok, msg):
    if not ok:
        sys.exit("ERRO fact: " + msg)


def ler():
    """({empresa: {país: redução}}, {país: redução total publicada}, total publicado), em US$ milhões."""
    with open(CSV, encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    tot = "Total Tax Haven Effect"
    emp, pub = {}, None
    for r in linhas:
        v = {PAISES[c]: -int(r[c]) for c in PAISES}
        if r["Company"] == "Total":
            pub = (v, -int(r[tot]))
            continue
        conferir(sum(v.values()) == -int(r[tot]), "a linha de %s não soma o total" % r["Company"])
        emp[NOMES.get(r["Company"], r["Company"])] = v
    conferir(pub and len(emp) == len(linhas) - 1, "falta a linha de total ou há empresa repetida")
    for p in PAISES.values():   # os totais da FACT são de valores antes de arredondar
        conferir(abs(sum(v[p] for v in emp.values()) - pub[0][p]) <= 1, "a coluna de %s não soma o total" % p)
    conferir(abs(sum(sum(v.values()) for v in emp.values()) - pub[1]) <= 1, "o total geral não fecha")
    for (e, p), x in BALANCOS.items():
        conferir(emp[e][p] == x, "%s em %s difere do 10-K" % (e, p))
    return emp, pub[0], pub[1]


def mil(v):
    return "–" if v == 0 else "{:,}".format(v).replace(",", ".").replace("-", "−")


def secao():
    emp, por_pais, total = ler()
    n = len(emp)
    ordem = sorted(por_pais, key=lambda p: -por_pais[p])
    cor = lambda p: {"Irlanda": AZUL, "Cingapura": VERMELHO}.get(p, CINZA)
    itens = lambda f: [[p, f(por_pais[p]), cor(p)] + ([True] if cor(p) != CINZA else []) for p in ordem]
    nota = ("Efeito líquido em cada lugar, ante a alíquota de 21% dos EUA. Entram só empresas com lucro global de US$ 1 bi ou mais e redução líquida em paraísos fiscais; "
            "efeitos pequenos não são abertos por país. ")
    lista = "Lista de paraísos fiscais da FACT: a da autoridade fiscal da Austrália, mais Malta, Porto Rico e Emirados Árabes. Dados de %s." % VERSAO
    g1 = dict(id="fact-reducao-por-paraiso", tipo="ranking", titulo="Redução de imposto das empresas dos EUA por paraíso fiscal, 2025",
              subtitulo="%d empresas; anos fiscais iniciados em 2025" % n, fonte=FONTE, nota=nota + lista,
              variantes=[dict(rot="US$ bilhões", unidade="usd-bi2", itens=itens(lambda v: round(v / 1000, 3))),
                         dict(rot="% do total", unidade="pct1", itens=itens(lambda v: round(100 * v / total, 1)))])

    def maiores(f, k=15):
        r = sorted(((f(v), e) for e, v in emp.items() if f(v) > 0), key=lambda x: (-x[0], x[1]))[:k]
        return [[e, round(x / 1000, 3), AZUL] for x, e in r]
    soma = lambda v: sum(v.values())
    g2 = dict(id="fact-reducao-por-empresa", tipo="ranking", unidade="usd-bi2", titulo="Redução de imposto em paraísos fiscais por empresa, 2025",
              subtitulo="US$ bilhões, 15 maiores; anos fiscais iniciados em 2025", fonte=FONTE, nota=nota + "Dados de %s." % VERSAO,
              variantes=[dict(rot="Total", itens=maiores(soma))] +
                        [dict(rot=p, itens=maiores(lambda v, p=p: v[p])) for p in ordem[:3]])
    cols = ordem[:4]
    linhas = [[dict(t=e, forte=True), dict(t=mil(soma(v)), forte=True)] + [mil(v[p]) for p in cols] + [mil(soma(v) - sum(v[p] for p in cols))]
              for e, v in sorted(emp.items(), key=lambda x: (-soma(x[1]), x[0]))]
    colunas = [dict(rot="Empresa")] + [dict(rot=r, num=True) for r in ["Total"] + cols + ["Outros"]]
    g3 = dict(id="fact-reducao-tabela", tipo="tabela", titulo="Redução de imposto em paraísos fiscais por empresa e lugar, 2025",
              subtitulo="US$ milhões; negativo: aumento de imposto", fonte=FONTE,
              nota="Outros: %s. Dados de %s." % (", ".join(ordem[4:-1]) + " e " + ordem[-1], VERSAO),
              variantes=[dict(rot="20 maiores", colunas=colunas, linhas=linhas[:20]), dict(rot="Todas (%d)" % n, colunas=colunas, linhas=linhas)])
    return dict(titulo=TITULO, graficos=[g1, g2, g3])


def main():
    with open(SAIDA, encoding="utf-8") as f:
        doc = json.load(f)
    nova = secao()
    resto = [s for s in doc["secoes"] if s["titulo"] != TITULO]
    i = [s["titulo"] for s in resto].index(DEPOIS_DE) + 1
    doc["secoes"] = resto[:i] + [nova] + resto[i:]
    from impostos_empresas_eua import FONTE as FONTE_DOC, conferir_linhas
    doc["fonte"], doc["atualizado"] = FONTE_DOC, datetime.date.today().isoformat()
    conferir_linhas(doc)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, allow_nan=False, indent=1)
    for g in nova["graficos"][:2]:
        for v in g["variantes"]:
            print(v["rot"], [(i[0], i[1]) for i in v["itens"]])


if __name__ == "__main__":
    sys.exit(main())
