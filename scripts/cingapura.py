# -*- coding: utf-8 -*-
"""Seção "Cingapura" de "Lucro no exterior e imposto das empresas dos EUA".

Lê insumos/cingapura/balanco-de-pagamentos-cingapura.xlsx, montada com o SingStat (Table Builder):
balanço de pagamentos M060171, posição de investimento M060231 (anual) e M060241 (trimestral),
PIB nominal M014871, câmbio médio mensal M700051 e comércio por produto T010001 (SH de 4 dígitos).
Sinal do BP: positivo = entrada de recursos (o SingStat publica a conta financeira e as reservas
com o sinal contrário). US$ pelo câmbio médio do período; % do PIB em S$ sobre o PIB de 4 trimestres.

Também monta os dois gráficos de fluxo de investimento direto por país (dos EUA para o exterior e em
Cingapura), de insumos/investimento-direto/fluxo-id-eua-e-singapura.xlsx: BEA (financial transactions,
sem ajuste de custo corrente) e SingStat M085761, em US$ pelo câmbio médio do ano.

impostos_empresas_eua.py importa secao() e fluxo_eua(). Rodado sozinho, troca só a seção de Cingapura e o
gráfico do fluxo dos EUA no JSON, sem mexer nos outros:  python3 scripts/cingapura.py
"""
import datetime
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLANILHA = os.path.join(RAIZ, "insumos", "cingapura", "balanco-de-pagamentos-cingapura.xlsx")
FLUXOS = os.path.join(RAIZ, "insumos", "investimento-direto", "fluxo-id-eua-e-singapura.xlsx")
SAIDA = os.path.join(RAIZ, "dados", "impostos-empresas-eua.json")
AZUL, VERMELHO, VERDE, AZUL_ESC, AZUL_CLA = "#4F81BD", "#C0504D", "#9BBB59", "#1F497D", "#8EB4E3"
ROXO, CINZA, LARANJA, BRANCO = "#8064A2", "#8a8a86", "#F79646", "#FFFFFF"
VINHO, AMARELO = "#632523", "#FFFF00"
MES = dict(zip("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
               "jan fev mar abr mai jun jul ago set out nov dez".split()))
FONTE_BP, FONTE_COM = "SingStat (Balance of Payments) e FtM", "SingStat e Enterprise Singapore (Merchandise Trade) e FtM"


def conferir(ok, msg):
    if not ok:
        sys.exit("ERRO cingapura: " + msg)


def abas(planilha=PLANILHA):
    """{nome da aba: lista de linhas}, só com a biblioteca padrão."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    z = zipfile.ZipFile(planilha)
    textos = []
    if "xl/sharedStrings.xml" in z.namelist():
        textos = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(ns + "si")]
    alvo = {r.get("Id"): r.get("Target").lstrip("/") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}

    def coluna(ref):
        n = 0
        for ch in re.match(r"[A-Z]+", ref).group():
            n = n * 26 + ord(ch) - 64
        return n - 1
    out = {}
    for sh in ET.fromstring(z.read("xl/workbook.xml")).iter(ns + "sheet"):
        arq, linhas = alvo[sh.get(rid)], []
        for row in ET.fromstring(z.read(arq if arq.startswith("xl/") else "xl/" + arq)).iter(ns + "row"):
            r = {}
            for c in row.iter(ns + "c"):
                v, t = c.find(ns + "v"), c.get("t")
                if t == "inlineStr":
                    r[coluna(c.get("r"))] = "".join(x.text or "" for x in c.iter(ns + "t"))
                elif v is not None:
                    r[coluna(c.get("r"))] = textos[int(v.text)] if t == "s" else v.text if t == "str" else float(v.text)
            linhas.append(r)
        out[sh.get("name")] = linhas
    return out


def tabela(linhas):
    """{coluna: {(ano, trimestre): valor}} de uma aba trimestral ("4T2013" na 1ª coluna)."""
    cab = linhas[0]
    return {n: {(int(l[0][2:]), int(l[0][0])): l[i] for l in linhas[1:] if i in l} for i, n in cab.items() if i}


def soma_zero(d, soma, total, nome):
    """soma das partes = total em todos os períodos (total None = zero)"""
    for q in d[soma[0]]:
        dif = sum(d[n].get(q, 0) for n in soma) - (d[total][q] if total else 0)
        conferir(abs(dif) < 1e-6 * max(1, max(abs(d[n].get(q, 0)) for n in soma)), "%s não fecha em %s: %g" % (nome, q, dif))


def serie(nome, cor, d, ini=None, **extra):
    dados = [["%d-%02d" % (a, 3 * t), round(v, 1) or 0.0] for (a, t), v in sorted(d.items()) if ini is None or (a, t) >= ini]
    return dict(nome=nome, cor=cor, dados=dados, **extra)


def trimestral(gid, titulo, contas, linha, pib, usd, ini=None, nota=None):
    vs = []
    for rot, un, d in (("em % do PIB", "pct1", pib), ("em US$ bilhões", "usd-bi", usd)):
        ss = []
        for n, cor in contas:
            x = d[n]
            if n == "Derivativos":   # publicados desde 2006; antes a planilha traz zero
                prim = min(q for q, v in x.items() if v)
                x = {q: v for q, v in x.items() if q >= prim}
            ss.append(serie("Reservas internacionais" if n == "Reservas" else n, cor, x, ini, tipo="barra", contorno=n == "Reservas"))
        if linha:
            ss.append(serie(linha, BRANCO, d[linha], ini, largura=5, rotulo=True))
        vs.append(dict(rot=rot, unidade=un, series=ss))
    a, t = max(pib[contas[0][0]])
    g = dict(id=gid, titulo=titulo, subtitulo="Acumulado em 4 trimestres, até o %dº tri/%d" % (t, a), barra=3, buracoMax=3,
             fonte=FONTE_BP, variantes=vs, eixo=dict(folga=True))
    if nota:
        g["nota"] = nota
    return g


def posicao(pib, usd):
    """Fim de ano desde 2001 e o último trimestre publicado, em categorias (a frequência muda no fim)."""
    partes = [("Investimento direto no exterior", 1, ["Investimento direto no exterior"], AZUL),
              ("Carteira no exterior", 1, ["Carteira no exterior"], AZUL_ESC),
              ("Outros e derivativos no exterior", 1, ["Outros investimentos (ativos)", "Derivativos (ativos)"], AZUL_CLA),
              ("Reservas internacionais", 1, ["Reservas"], LARANJA),
              ("Investimento direto no país", -1, ["Investimento direto no país"], VERMELHO),
              ("Carteira no país", -1, ["Carteira no país"], VERDE),
              ("Outros e derivativos no país", -1, ["Outros investimentos (passivos)", "Derivativos (passivos)"], ROXO)]
    qs = sorted(pib["Posição líquida"])
    qs = [q for q in qs if q[1] == 4 or q == qs[-1]]
    conferir([q[0] for q in qs] == list(range(2001, qs[-1][0] + 1)), "posição de investimento: falta um fim de ano")
    vs = []
    for rot, un, d in (("em % do PIB", "pct1", pib), ("em US$ bilhões", "usd-bi", usd)):
        ss, tot = [], [0.0] * len(qs)
        for nome, sinal, cols, cor in partes:
            v = [sinal * sum(d[c].get(q, 0) for c in cols) for q in qs]
            tot = [a + b for a, b in zip(tot, v)]
            ss.append(dict(nome=nome, cor=cor, dados=[[str(i), round(x, 1) or 0.0] for i, x in enumerate(v)], tipo="barra", contorno=cor == LARANJA))
        for q, x in zip(qs, tot):
            liq = d["Posição líquida"][q]
            conferir(abs(liq - d["Ativos"][q] + d["Passivos"][q]) < 1e-6 * d["Ativos"][q], "líquida diferente de ativos menos passivos em %s" % (q,))
            conferir(abs(x - liq) < 1e-4 * d["Ativos"][q], "partes da posição não somam a líquida em %s: %g" % (q, x - liq))
        ss.append(dict(nome="Posição líquida", cor=BRANCO, dados=[[str(i), round(d["Posição líquida"][q], 1)] for i, q in enumerate(qs)],
                       largura=5, rotulo=True))
        vs.append(dict(rot=rot, unidade=un, series=ss))
    a, t = qs[-1]
    return dict(id="cingapura-pii", titulo="Posição internacional de investimento de Cingapura",
                subtitulo="Estoque no fim do ano, até o %dº tri/%d; passivos com sinal negativo" % (t, a),
                categorias=[str(q[0]) if q[1] == 4 else "%dT%02d" % (q[1], q[0] % 100) for q in qs], barra=0.8,
                fonte="SingStat (International Investment Position) e FtM", variantes=vs, eixo=dict(folga=True))


def fluxo_direto(aba, gid, titulo, fonte, paises, nota):
    """Fluxo anual por país em colunas empilhadas, com o total em linha. paises: [(coluna, nome no site, cor)]."""
    linhas = abas(FLUXOS)[aba]
    cab = {v: k for k, v in linhas[0].items()}
    anos = [int(l[0]) for l in linhas[1:]]
    conferir(anos == list(range(anos[0], anos[-1] + 1)), gid + ": falta um ano")
    paises = paises + [("Demais países (gráfico)", "Demais países", CINZA)]
    ss = []
    for col, nome, cor in paises:   # célula vazia = não divulgado: fica sem coluna
        ss.append(dict(nome=nome, cor=cor, tipo="barra",
                       dados=[[str(i), round(l[cab[col]], 1) or 0.0] for i, l in enumerate(linhas[1:]) if cab[col] in l]))
    for l in linhas[1:]:
        dif = sum(l.get(cab[c], 0) for c, _, _ in paises) - l[cab["Total"]]
        conferir(abs(dif) < 1e-6, "%s: países não somam o total em %d: %g" % (gid, l[0], dif))
    ss.append(dict(nome="Total", cor=BRANCO, dados=[[str(i), round(l[cab["Total"]], 1)] for i, l in enumerate(linhas[1:])],
                   largura=5, rotulo=True))
    # janela longa: rótulo de 5 em 5 anos no eixo (o ano fica na caixa do mouse)
    return dict(id=gid, titulo=titulo, subtitulo="US$ bilhões por ano, %d a %d" % (anos[0], anos[-1]), unidade="usd-bi",
                categorias=[str(a) if len(anos) <= 20 or a % 5 == 0 else "" for a in anos], categoriasLongas=[str(a) for a in anos], barra=0.8, fonte=fonte, nota=nota, series=ss, eixo=dict(folga=True))


def fluxo_eua():
    return fluxo_direto("EUA, US$ bi", "eua-fluxo-investimento-direto", "Fluxo de investimento direto dos EUA no exterior por país de destino",
                        "BEA (U.S. Direct Investment Abroad) e FtM",
                        [("Reino Unido", "Reino Unido", AZUL_ESC), ("Canadá", "Canadá", AZUL_CLA), ("Países Baixos", "Países Baixos", VERDE),
                         ("Irlanda", "Irlanda", VINHO), ("Luxemburgo", "Luxemburgo", AMARELO), ("Bermudas", "Bermudas", VERMELHO),
                         ("Singapura", "Cingapura", AZUL)],
                        "Fluxo líquido, por país da filial imediata; valor negativo é retorno líquido aos EUA. Os sete países com maior soma "
                        "de fluxos em valor absoluto no período. Cingapura não foi divulgada em 2004 e está em Demais países.")


def fluxo_cingapura():
    return fluxo_direto("Singapura, US$ bi", "cingapura-fluxo-investimento-direto", "Fluxo de investimento estrangeiro direto em Cingapura por país de origem",
                        "SingStat (Foreign Direct Investment) e FtM",
                        [("Estados Unidos", "Estados Unidos", AZUL), ("Japão", "Japão", VERMELHO),
                         ("Américas Central, do Sul e Caribe", "Américas Central, do Sul e Caribe", AZUL_CLA), ("Irlanda", "Irlanda", VINHO),
                         ("China", "China", AMARELO), ("Reino Unido", "Reino Unido", AZUL_ESC), ("Países Baixos", "Países Baixos", VERDE)],
                        "Fluxo líquido; valor negativo é retirada líquida. Câmbio médio do ano. A fonte não abre por país as Américas Central, "
                        "do Sul e Caribe.")


def produtos(linhas, gid, titulo, exporta):
    cab = {v: k for k, v in linhas[0].items()}
    val = next(k for k in cab if re.match(r"US\$ bi, \d{4} \w{3} a ", k))
    fim = re.search(r"a (\d{4}) (\w{3})$", val)
    c = {"nome": cab["Produto"], "v": cab[val], "pct": cab["% do total"]}
    itens = linhas[1:]
    conferir(abs(sum(l[c["pct"]] for l in itens) - 100) < 0.1, gid + ": as participações não somam 100%")
    conferir(all(a[c["v"]] >= b[c["v"]] for a, b in zip(itens, itens[1:])), gid + ": fora de ordem")
    top, total = itens[:20], sum(l[c["v"]] for l in itens)
    g = dict(id=gid, tipo="ranking", unidade="usd-bi", titulo=titulo,
             subtitulo="12 meses até %s/%s, código SH de 4 dígitos" % (MES[fim.group(2)], fim.group(1)), fonte=FONTE_COM)
    if exporta:
        d, r = cab["Exportação doméstica, US$ bi"], cab["Reexportação, US$ bi"]
        for l in top:
            conferir(abs(l[d] + l[r] - l[c["v"]]) < 0.001, "%s: partes de %s não somam" % (gid, l[c["nome"]]))
        g["partes"] = [dict(nome="Exportação doméstica", cor=AZUL), dict(nome="Reexportação", cor=AZUL_CLA)]

        def item(l, k):
            return [l[c["nome"]], round(l[c["v"]] * k, 1), None, False, None, [round(l[d] * k, 4), round(l[r] * k, 4)]]
    else:
        def item(l, k):
            return [l[c["nome"]], round(l[c["v"]] * k, 1), VERMELHO]
    g["variantes"] = [dict(rot="em US$ bilhões", unidade="usd-bi", itens=[item(l, 1) for l in top]),
                      dict(rot="em % do total", unidade="pct1", itens=[item(l, 100 / total) for l in top])]
    return g


def secao():
    ab = abas()
    pib, usd = tabela(ab["% do PIB, 4 trimestres"]), tabela(ab["US$ bi, 4 trimestres"])
    for d in (pib, usd):
        soma_zero(d, ["Conta corrente", "Conta financeira", "Reservas", "Erros e omissões"], None, "BP")
        soma_zero(d, ["Bens", "Serviços", "Renda primária", "Renda secundária"], "Conta corrente", "conta corrente")
        soma_zero(d, ["Investimento direto", "Carteira", "Derivativos", "Outros investimentos"], "Conta financeira", "conta financeira")
        for n in ("Investimento direto", "Carteira"):
            for q in d[n + " no exterior"]:
                conferir(abs(d[n + " no exterior"][q] + d[n + " no país"][q] - d[n][q]) < 1e-6 * max(1, abs(d[n + " no exterior"][q])),
                         "%s: exterior e país não somam em %s" % (n, q))
    nota = "Valor positivo é entrada de recursos em Cingapura."
    return dict(titulo="Cingapura", graficos=[
        trimestral("cingapura-bp", "Balanço de pagamentos de Cingapura",
                   [("Conta corrente", AZUL), ("Conta financeira", VERDE), ("Reservas", LARANJA), ("Erros e omissões", VERMELHO)],
                   None, pib, usd, nota=nota + " Reservas negativas são acumulação. O SingStat não publica a conta capital em separado."),
        trimestral("cingapura-cc", "Conta corrente de Cingapura por componente",
                   [("Bens", AZUL), ("Serviços", VERMELHO), ("Renda primária", VERDE), ("Renda secundária", AZUL_CLA)],
                   "Conta corrente", pib, usd),
        trimestral("cingapura-conta-financeira", "Conta financeira de Cingapura por componente",
                   [("Investimento direto no exterior", AZUL), ("Investimento direto no país", VERMELHO), ("Carteira no exterior", AZUL_ESC),
                    ("Carteira no país", VERDE), ("Outros investimentos", AZUL_CLA), ("Derivativos", CINZA)],
                   "Conta financeira", pib, usd, ini=min(pib["Investimento direto no exterior"]), nota=nota),
        fluxo_cingapura(),
        posicao(tabela(ab["Posição de invest. % do PIB"]), tabela(ab["Posição de investimento US$ bi"])),
        produtos(ab["Produtos exportados"], "cingapura-exportados", "Os 20 produtos mais exportados por Cingapura", True),
        produtos(ab["Produtos importados"], "cingapura-importados", "Os 20 produtos mais importados por Cingapura", False)])


def main():
    with open(SAIDA, encoding="utf-8") as f:
        doc = json.load(f)
    nova = secao()
    resto = [s for s in doc["secoes"] if s["titulo"] != nova["titulo"]]
    doc["secoes"] = resto[:1] + [nova] + resto[1:]
    lucro, eua = next(s for s in resto if s["titulo"] == "Lucro no exterior"), fluxo_eua()
    lucro["graficos"] = [g for g in lucro["graficos"] if g["id"] != eua["id"]] + [eua]
    if "SingStat" not in doc["fonte"]:
        doc["fonte"] = doc["fonte"].replace(" e FtM", ", SingStat e FtM")
    doc["atualizado"] = datetime.date.today().isoformat()
    from impostos_empresas_eua import conferir_linhas
    conferir_linhas(doc)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, allow_nan=False, indent=1)
    for g in [eua] + nova["graficos"]:
        for v in g.get("variantes") or [g]:
            print(g["id"], v.get("rot"), v["itens"][:2] if "itens" in v else [(s["nome"], s["dados"][0], s["dados"][-1]) for s in v["series"]])


if __name__ == "__main__":
    sys.exit(main())
