# -*- coding: utf-8 -*-
"""Seção "Contas públicas da Irlanda e de Cingapura" de "Lucro no exterior e imposto das empresas dos EUA".

Lê insumos/fiscal-irlanda-cingapura/irlanda-singapura-fiscal.xlsx, montada com: Conselho Fiscal da Irlanda
(planilha do relatório de dezembro de 2026, figuras 12, 16 e 21), Revenue (Corporation Tax 2025, tabela 5),
CSO (NA001 e GFA13), Eurostat, SingStat (M130501, M130181, M130661 e M014871) e Ministério das Finanças de
Cingapura (Government Financial Statements, ativos em 31 de março). Não se atualiza sozinha.
Irlanda em % da renda nacional ajustada (GNI*); Cingapura em % do PIB.

impostos_empresas_eua.py importa secao(). Rodado sozinho, troca só esta seção no JSON.
"""
import datetime
import json
import os
import sys

from cingapura import AZUL, AZUL_CLA, BRANCO, CINZA, MES, RAIZ, SAIDA, VERMELHO, abas

PLANILHA = os.path.join(RAIZ, "insumos", "fiscal-irlanda-cingapura", "irlanda-singapura-fiscal.xlsx")
TITULO = "Contas públicas da Irlanda e de Cingapura"
CF, MOF = "Irish Fiscal Advisory Council (Fiscal Assessment Report)", "Ministério das Finanças de Cingapura (Government Financial Statements)"


def conferir(ok, msg):
    if not ok:
        sys.exit("ERRO fiscal_irlanda_cingapura: " + msg)


def tab(linhas):
    """{coluna: {chave da 1ª coluna: valor}}; célula vazia fica de fora."""
    chave = lambda v: int(v) if isinstance(v, float) else v
    return {n: {chave(l[0]): l[i] for l in linhas[1:] if isinstance(l.get(i), float)} for i, n in linhas[0].items() if i}


def linha(nome, cor, d, mes="%d-01", casas=1, **extra):
    return dict(nome=nome, cor=cor, dados=[[mes % k if isinstance(k, int) else k, round(v, casas) or 0.0] for k, v in sorted(d.items())], **extra)


def barra(nome, cor, chaves, d, **extra):
    return dict(nome=nome, cor=cor, tipo="barra", dados=[[str(i), round(d[k], 1) or 0.0] for i, k in enumerate(chaves) if k in d], **extra)


def secao():
    ab = {n: tab(l) for n, l in abas(PLANILHA).items() if n != "Leia-me"}
    con, ori, imp = ab["IE concentração"], ab["IE origem 2025"], ab["IE imposto e excedente"]
    rec, gas, ied = ab["IE receita"], ab["IE gasto"], ab["IE dívida e resultado"]
    men, sgi, sgb, sgl, sgr = (ab["SG " + n] for n in ("imposto mensal", "imposto % PIB", "dívida bruta", "dívida líquida", "resultado"))
    tres, demais, parte = con["Três maiores grupos, € bi"], con["Demais, € bi"], con["Três maiores, %"]
    ct, exc, apple, gni = (imp[n] for n in ("Imposto sobre lucro, € mi", "Excedente, € mi", "Caso Apple, € mi", "GNI*, € mi"))

    # conferências: identidades e fontes cruzadas
    for a in tres:
        conferir(abs(tres[a] + demais[a] - ct[a] / 1000) < 1, "Conselho e Eurostat divergem no imposto de %d" % a)
        conferir(abs(tres[a] / (tres[a] + demais[a]) * 100 - parte[a]) < 1e-6, "participação dos três maiores em %d" % a)
    conferir(abs(sum(ori["€ bi"].values()) - tres[2025] - demais[2025]) < 0.02, "origem (Revenue) não soma o total do Conselho em 2025")
    for a in ct:
        conferir(abs(ct[a] / gni[a] * 100 - imp["Imposto, % GNI*"][a]) < 1e-6, "imposto em %% da GNI* em %d" % a)
        sem = ied["Resultado, % GNI*"][a] - (exc[a] + apple.get(a, 0)) / gni[a] * 100
        conferir(a < 2014 or abs(sem - ied["Resultado sem excedente, % GNI*"][a]) < 1e-6, "resultado sem o excedente em %d" % a)
    tot, sexc = rec["Total, % GNI*"], rec["Sem o excedente, % GNI*"]
    conferir(sorted(tot) == list(range(1970, 2028)) == sorted(sexc), "receita: falta um ano")
    mes, d12 = men["No mês, S$ mi"], men["12 meses, S$ bi"]
    ks = sorted(mes)
    for i in range(11, len(ks)):
        conferir(abs(sum(mes[k] for k in ks[i - 11:i + 1]) / 1000 - d12[ks[i]]) < 1e-6, "12 meses não fecha em " + ks[i])
    for a, v in sgl["Líquida, S$ mi"].items():
        conferir(abs(sgl["Dívida, S$ mi"][a] - sgl["Ativos a custo, S$ mi"][a] - v) < 0.01, "dívida líquida de Cingapura em %d" % a)
    for a, v in sgr["Sem o rendimento, % PIB"].items():
        conferir(abs(sgr["Resultado, % PIB"][a] - sgr["Rendimento das reservas, % PIB"][a] - v) < 1e-6, "resultado de Cingapura em %d" % a)

    anos = sorted(tres)
    cat = [str(a) for a in anos]
    orig = list(ori["€ bi"])
    g1 = dict(id="irlanda-imposto-concentracao", titulo="Irlanda: imposto sobre lucro das empresas por grupo pagador e por origem",
              subtitulo="Arrecadação por ano, sem a cobrança única do caso Apple", fonte=CF + ", Revenue (Corporation Tax) e FtM",
              nota="Os três maiores grupos são estimativa do Conselho Fiscal.", barra=0.7,
              variantes=[dict(rot="Por tamanho, € bilhões", unidade="eur-bi", categorias=cat,
                              series=[barra("Três maiores grupos", AZUL, anos, tres), barra("Demais", CINZA, anos, demais)]),
                         dict(rot="Três maiores, % do total", unidade="pct1", categorias=cat, valores=True, agrupadas=True,
                              series=[barra("Três maiores grupos", AZUL, anos, parte)]),
                         dict(rot="Por origem, 2025", unidade="eur-bi", categorias=orig, valores=True, agrupadas=True,
                              series=[barra("Imposto pago", AZUL, orig, ori["€ bi"])])])
    an = [a for a in sorted(ct) if a >= 2000]
    bi = lambda d: {a: v / 1000 for a, v in d.items()}
    g2 = dict(id="irlanda-imposto-excedente", titulo="Irlanda: imposto sobre lucro das empresas e parte excedente",
              subtitulo="€ bilhões por ano, %d a %d" % (an[0], an[-1]), unidade="eur-bi", barra=0.75,
              categorias=[str(a) if a % 5 == 0 else "" for a in an], categoriasLongas=[str(a) for a in an],
              fonte="Eurostat, CSO, " + CF + " e FtM",
              nota="Excedente: parte que o governo considera possivelmente passageira; calculado pela diferença entre a receita com e sem o excedente (figura 16 do relatório). "
                   "A cobrança do caso Apple foi separada pela diferença entre a GNI* e a base usada pelo Conselho.",
              series=[barra("Restante do imposto", CINZA, an, bi({a: ct[a] - exc[a] for a in an})),
                      barra("Excedente", AZUL, an, bi({a: v for a, v in exc.items() if v})),
                      barra("Cobrança única do caso Apple", VERMELHO, an, bi(apple))])
    ult = 2025   # último ano fechado; depois é projeção do Conselho
    ate, dep = (lambda d: {a: v for a, v in d.items() if a <= ult}), (lambda d: {a: v for a, v in d.items() if a >= ult})
    g3 = dict(id="irlanda-receita-sem-excedente", titulo="Irlanda: receita do governo com e sem o imposto excedente",
              subtitulo="% da renda nacional ajustada (GNI*); pontilhado: projeção para 2026 e 2027", unidade="pct1", buracoMax=12, fonte=CF,
              nota="A GNI* deste gráfico exclui o excedente. O total de 2024 inclui a cobrança única do caso Apple.", eixo=dict(zero=False),
              series=[linha("Total", BRANCO, ate(tot)), linha("Sem o excedente", VERMELHO, {a: v for a, v in ate(sexc).items() if a >= 2014}, largura=4),
                      linha("Total, projeção", BRANCO, dep(tot), rotulo=True, traco="pontilhado", legenda=False),
                      linha("Sem o excedente, projeção", VERMELHO, dep(sexc), rotulo=True, largura=4, traco="pontilhado", legenda=False)])
    conferir(all(abs(tot[a] - sexc[a]) < 1e-9 for a in range(1970, 2015)), "receita: excedente antes de 2015")
    ga = sorted(gas["Conselho, %"])
    v = gas["Conselho, %"]
    g4 = dict(id="irlanda-gasto-crescimento", titulo="Irlanda: crescimento anual do gasto público",
              subtitulo="% ante o ano anterior, líquido de medidas de impostos; 2026 e 2027: projeção", unidade="pct1", barra=0.65, fonte=CF,
              categorias=[str(a) for a in ga], valores=True,
              nota="Exclui itens temporários e gastos pagos pela União Europeia; aumentos de impostos são descontados do gasto. Ritmo sustentável: referência de 5% do Conselho.",
              series=[barra("Observado", AZUL, ga, ate(v), valores=True), barra("Projeção", AZUL_CLA, ga, {a: x for a, x in v.items() if a > ult}, valores=True),
                      dict(nome="Ritmo sustentável (%d%%)" % round(gas["Referência, %"][ult]), cor=VERMELHO, dados=[[str(i), round(gas["Referência, %"][a], 1)] for i, a in enumerate(ga)], largura=3)])
    u = ks[-1]
    g5 = dict(id="cingapura-imposto-lucro-12m", titulo="Cingapura: arrecadação do imposto sobre lucro das empresas",
              subtitulo="S$ bilhões, soma em 12 meses, até %s/%s" % (list(MES.values())[int(u[5:]) - 1], u[:4]), unidade="pts",
              fonte="SingStat (Government Operating Revenue) e FtM",
              series=[linha("Em 12 meses", BRANCO, d12, rotulo=True, legenda=False)])
    civil = {k: x for k, x in sgi["% do PIB"].items() if isinstance(k, int)}
    g6 = dict(id="irlanda-cingapura-imposto-economia", titulo="Imposto sobre lucro das empresas em % da economia: Irlanda e Cingapura",
              subtitulo="% da GNI* ou do PIB, por ano; Irlanda sem a cobrança única do caso Apple", unidade="pct1", buracoMax=12, fonte="Eurostat, CSO, SingStat e FtM",
              nota="GNI*: renda nacional ajustada, que tira do PIB irlandês distorções das multinacionais. Cingapura: valores em caixa, ano civil.",
              series=[linha("Irlanda, % da GNI*", AZUL, imp["Imposto, % GNI*"], rotulo=True),
                      linha("Irlanda, % do PIB", AZUL_CLA, imp["Imposto, % PIB"], rotulo=True, largura=4),
                      linha("Cingapura, % do PIB", VERMELHO, civil, rotulo=True)])
    bruta = {"%s-%02d" % (k[:4], 3 * int(k[5])): x for k, x in sgb["Total, % PIB"].items()}
    g7 = dict(id="irlanda-cingapura-divida", titulo="Dívida pública líquida e bruta: Irlanda e Cingapura",
              subtitulo="Irlanda em % da GNI*, Cingapura em % do PIB; líquida negativa: ativos maiores que a dívida", unidade="pct1", buracoMax=12,
              fonte="Eurostat, CSO, SingStat, " + MOF + " e FtM",
              nota="Líquida da Irlanda: série do CSO, fim do ano. Líquida de Cingapura: dívida menos caixa e investimentos do governo a preço de custo, em 31 de março, desde 2019. "
                   "As duas medidas líquidas não têm a mesma cobertura.",
              variantes=[dict(rot="Líquida", series=[linha("Irlanda", AZUL, ied["Líquida, % GNI*"], "%d-12", rotulo=True),
                                                     linha("Cingapura", VERMELHO, sgl["Líquida, % PIB"], "%d-03", rotulo=True)]),
                         dict(rot="Bruta", series=[linha("Irlanda", AZUL, ied["Bruta, % GNI*"], "%d-12", rotulo=True),
                                                   linha("Cingapura", VERMELHO, bruta, rotulo=True)])])
    g8 = dict(id="irlanda-cingapura-resultado", titulo="Resultado fiscal com e sem receitas especiais: Irlanda e Cingapura",
              subtitulo="Irlanda em % da GNI*, Cingapura em % do PIB; positivo: superávit", unidade="pct1", buracoMax=12,
              fonte="Eurostat, CSO, " + CF + ", SingStat e FtM",
              nota="Irlanda: o resultado de 2024 inclui o caso Apple e o de 2010, o socorro aos bancos. Cingapura: ano fiscal iniciado em abril; 2025 é estimativa revisada e 2026 é orçamento.",
              variantes=[dict(rot="Irlanda", series=[linha("Resultado", BRANCO, ied["Resultado, % GNI*"], rotulo=True),
                                                     linha("Sem o imposto excedente", VERMELHO, ied["Resultado sem excedente, % GNI*"], rotulo=True, largura=4)]),
                         dict(rot="Cingapura", series=[linha("Resultado", BRANCO, sgr["Resultado, % PIB"], rotulo=True),
                                                       linha("Sem o rendimento das reservas", VERMELHO, sgr["Sem o rendimento, % PIB"], rotulo=True, largura=4)])])
    return dict(titulo=TITULO, graficos=[g6, g7, g8, g1, g2, g3, g4, g5])


def main():
    with open(SAIDA, encoding="utf-8") as f:
        doc = json.load(f)
    nova = secao()
    resto = [s for s in doc["secoes"] if s["titulo"] != TITULO]
    i = [s["titulo"] for s in resto].index("Cingapura") + 1
    doc["secoes"] = resto[:i] + [nova] + resto[i:]
    from impostos_empresas_eua import FONTE, conferir_linhas
    doc["fonte"], doc["atualizado"] = FONTE, datetime.date.today().isoformat()
    conferir_linhas(doc)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, allow_nan=False, indent=1)
    for g in nova["graficos"]:
        for v in g.get("variantes") or [g]:
            print(g["id"], v.get("rot"), [(s["nome"], s["dados"][0], s["dados"][-1]) for s in v["series"]])


if __name__ == "__main__":
    sys.exit(main())
