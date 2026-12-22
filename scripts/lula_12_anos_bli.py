#!/usr/bin/env python3
"""12 anos de Lula, parte 7: prioridades no Better Life Index da OCDE (chamado por
lula_12_anos.py).

Pedido de 22/12/2026: tabela com o peso que os usuários do Brasil deram a cada
um dos 11 temas do Better Life Index, ao lado da média mundial e do desvio
entre os dois, e a série no tempo das prioridades do Brasil.

Fonte. No site antigo do índice (oecdbetterlifeindex.org), cada usuário dava uma
nota de 0 a 5 a cada tema e podia enviar o resultado. A OCDE publicava a média
por país do peso de cada tema (nota do tema dividida pela soma das notas) em
/bli/rest/indexes/stats/country, uma tabela separada por tabulação com o
número de respostas. O site foi desativado em 2025 e redireciona para o Well-being
Data Monitor, que só traz os 38 membros e não mostra as respostas dos usuários.
As versões dessa tabela vêm do Internet Archive (Wayback Machine): o script lista
as capturas na API CDX e baixa cada uma em formato bruto (id_). A última captura
é de fev/2024.

Leitura dos dados. Cada captura é o acumulado desde 2011, não as respostas do
período. A amostra é de quem entrou no site e quis enviar, não representa a
população. Desde fev/2023 a linha TOTAL fica travada em 200 mil respostas (só
as mais recentes) e o número de respostas do Brasil passa a cair. Nos dados da
OCDE os pesos de uma linha somam um pouco menos que 100% (99,4% no Brasil e 98,6%
no TOTAL na última captura): o script mostra os valores como publicados e a soma
numa linha da tabela.

Conferências: cabeçalho com os 11 temas, nomes dos temas contra o arquivo de
tradução do próprio site, soma das linhas do Brasil e do TOTAL entre 98% e 100% (em países com poucas
respostas a soma foge disso, até 50% em Dominica), TOTAL igual à
média dos países ponderada pelo número de respostas (até 0,01 ponto) e número
de respostas do TOTAL igual à soma dos países (até 0,5%).
"""
import json
import time

from lula_12_anos_seguranca import baixar

AZUL, VERMELHO, VERDE, AZUL_ESCURO, AZUL_CLARO, VINHO = (
    "#4F81BD", "#C0504D", "#9BBB59", "#1F497D", "#8EB4E3", "#632523")
BRANCO, CINZA = "#FFFFFF", "#8a8a86"
SUB = "; sombra: governos Lula"

URL_TABELA = "oecdbetterlifeindex.org/bli/rest/indexes/stats/country"
CDX = ("https://web.archive.org/cdx/search/cdx?url=" + URL_TABELA +
       "&output=json&fl=timestamp,original,statuscode&filter=statuscode:200")
BRUTO = "https://web.archive.org/web/%sid_/%s"
TRADUCAO = ("https://web.archive.org/web/20250422084825id_/https://www.oecdbetterlifeindex.org"
            "/media/bli/data/locales/translation.json")

# código do site: (nome em inglês no próprio site, nome no gráfico)
TEMAS = {"HO": ("Housing", "Moradia"), "IW": ("Income", "Renda"), "JE": ("Jobs", "Emprego"),
         "SC": ("Community", "Relações sociais"), "ES": ("Education", "Educação"),
         "EQ": ("Environment", "Meio ambiente"), "CG": ("Civic engagement", "Engajamento cívico"),
         "HS": ("Health", "Saúde"), "SW": ("Life Satisfaction", "Satisfação com a vida"),
         "PS": ("Safety", "Segurança"), "WL": ("Work-Life Balance", "Equilíbrio entre vida e trabalho")}
CORES = [BRANCO, AZUL, VERMELHO, VERDE, AZUL_ESCURO, AZUL_CLARO, VINHO]  # pela ordem do Brasil; máximo 7 coloridas
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()


def confere_nomes():
    d = json.loads(baixar(TRADUCAO).decode("utf-8-sig"))["vis"]["dimensions"]
    for cod, (ing, _) in TEMAS.items():
        if d.get(cod) != ing:
            raise RuntimeError("BLI: tema %s é %r no site, esperava %r" % (cod, d.get(cod), ing))


def le_tabela(bruto):
    """{país: (pesos por tema, respostas)} ou None se a captura não for a tabela."""
    txt = bruto.decode("utf-8", "replace")
    linhas = [l.rstrip("\r").split("\t") for l in txt.split("\n") if l.strip()]
    if not linhas or linhas[0][0] != "country":
        return None
    cab = linhas[0]
    if sorted(cab[1:]) != sorted(list(TEMAS) + ["numResponses"]):
        raise RuntimeError("BLI: cabeçalho inesperado %s" % cab)
    col = {c: i for i, c in enumerate(cab)}
    out = {}
    for l in linhas[1:]:
        if len(l) != len(cab):
            raise RuntimeError("BLI: linha com %d campos: %s" % (len(l), l[:2]))
        out[l[0]] = ({t: float(l[col[t]]) * 100 for t in TEMAS}, int(l[col["numResponses"]]))
    return out


def confere(tab, quando):
    # Brasil e TOTAL somam 98% a 100%; países com poucas respostas fogem disso
    for pais in ("BRA", "TOTAL"):
        s = sum(tab[pais][0].values())
        if not 98 <= s <= 100.001:
            raise RuntimeError("BLI %s: pesos de %s somam %.2f%%" % (quando, pais, s))
    paises = [v for k, v in tab.items() if k != "TOTAL"]
    n = sum(x for _, x in paises)
    tot, n_tot = tab["TOTAL"]
    if abs(n - n_tot) > 0.005 * n_tot:
        raise RuntimeError("BLI %s: respostas dos países somam %d, TOTAL %d" % (quando, n, n_tot))
    for t in TEMAS:
        media = sum(p[t] * x for p, x in paises) / n
        if abs(media - tot[t]) > 0.01:
            raise RuntimeError("BLI %s: %s no TOTAL %.3f, média ponderada dos países %.3f"
                               % (quando, t, tot[t], media))


def capturas():
    """{AAAA-MM: tabela}, a última captura válida de cada mês."""
    lista = json.loads(baixar(CDX))[1:]
    if len(lista) < 25:
        raise RuntimeError("BLI: só %d capturas no Internet Archive" % len(lista))
    out, puladas = {}, 0
    for ts, original, _ in sorted(lista):
        tab = le_tabela(baixar(BRUTO % (ts, original)))
        time.sleep(1)
        if tab is None:
            puladas += 1
            continue
        confere(tab, ts[:8])
        out["%s-%s" % (ts[:4], ts[4:6])] = tab
    if puladas > 3:
        raise RuntimeError("BLI: %d capturas sem a tabela" % puladas)
    return out


def pct(v):
    return ("%.1f%%" % v).replace(".", ",")


def mil(n):
    return "{:,}".format(n).replace(",", ".")


def secoes(PRESIDENTES, SOMBRAS):
    print("Better Life Index")
    confere_nomes()
    cap = capturas()
    meses = sorted(cap)
    ult = cap[meses[-1]]
    br, n_br = ult["BRA"]
    mundo, n_mundo = ult["TOTAL"]
    ordem = sorted(TEMAS, key=lambda t: -br[t])
    a, m = meses[-1].split("-")
    quando = "%s/%s" % (MESES[int(m) - 1], a)
    print("  %d capturas, %s a %s; última: Brasil %d respostas, todos %d" % (len(cap), meses[0], meses[-1], n_br, n_mundo))
    for i, t in enumerate(ordem, 1):
        print("  %2d %-34s %5.2f  mundo %5.2f  desvio %+.2f" % (i, TEMAS[t][1], br[t], mundo[t], br[t] - mundo[t]))

    linhas = []
    for i, t in enumerate(ordem, 1):
        d = br[t] - mundo[t]
        linhas.append([{"t": "%dº %s" % (i, TEMAS[t][1]), "forte": True}, {"t": pct(br[t])}, {"t": pct(mundo[t])},
                       {"t": ("%+.1f" % d).replace(".", ",") if round(d, 1) else "0,0"}])
    linhas.append([{"t": "Soma", "forte": True}, {"t": pct(sum(br.values())), "forte": True},
                   {"t": pct(sum(mundo.values())), "forte": True}, {"t": ""}])
    linhas.append([{"t": "Respostas", "forte": True}, {"t": mil(n_br)}, {"t": mil(n_mundo)}, {"t": ""}])
    tabela = dict(id="lula12-bli-prioridades", tipo="tabela",
                  titulo="Peso de cada tema do Better Life Index para os usuários do Brasil e de todos os países, até %s" % quando,
                  subtitulo="% do peso total dado aos 11 temas; média mundial: todas as respostas",
                  fonte="OCDE (Better Life Index, cópia no Internet Archive) e FtM",
                  colunas=[{"rot": "Tema"}, {"rot": "Brasil", "num": True}, {"rot": "Média mundial", "num": True},
                           {"rot": "Desvio (p.p.)", "num": True}],
                  linhas=linhas)

    series = []
    for i, t in enumerate(ordem):
        d = {mes: round(cap[mes]["BRA"][0][t], 2) for mes in meses}
        series.append(dict(nome=TEMAS[t][1], cor=CORES[i] if i < len(CORES) else CINZA, rotulo=True,
                           dados=[[mes, v] for mes, v in sorted(d.items())]))
    grafico = dict(id="lula12-bli-serie", unidade="pct1", buracoMax=24, eixo=dict(min=6), presidentes=PRESIDENTES, sombras=SOMBRAS,
                   titulo="Peso de cada tema do Better Life Index para os usuários do Brasil, %s a %s" % (meses[0][:4], a),
                   subtitulo="% do peso total, respostas acumuladas desde 2011" + SUB,
                   fonte="OCDE (Better Life Index, cópia no Internet Archive)",
                   series=series)
    return [dict(titulo="Prioridades no Better Life Index (OCDE)", texto="", graficos=[tabela, grafico])]
